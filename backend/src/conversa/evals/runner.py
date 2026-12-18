"""Eval runner for the corrector and tutor agents.

Each run records the prompt version, model and per-case results, so prompt or
model changes can be compared run against run (see the ``tune-agent-prompt``
skill). Metrics are chosen for what matters to a learner:

corrector
  detection_accuracy  flagged exactly when there is a mistake
  category_recall     on error cases, the right category was among the issues
  fix_rate            on error cases, the corrected text contains the fix
  false_positive_rate on clean sentences, how often it invented a mistake
  score               mean of accuracy, recall, fix rate and (1 - FPR)

tutor
  pass_rate           share of cases passing every behavioural check
"""

from __future__ import annotations

import re
import statistics
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from conversa.agents import CorrectorAgent, TutorAgent
from conversa.agents.corrector import normalize
from conversa.domain.content import CEFRLevel
from conversa.domain.conversation import Message, Role
from conversa.ports import ContentStore, LLMError

# --- corrector --------------------------------------------------------------------


@dataclass
class CaseResult:
    id: str
    passed: bool
    checks: dict[str, bool]
    latency_ms: int
    output: dict[str, Any]
    error: str | None = None


@dataclass
class EvalReport:
    agent: str
    prompt: str
    model: str
    started_at: str
    metrics: dict[str, float]
    cases: list[CaseResult] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


async def eval_corrector(agent: CorrectorAgent, cases: list[dict[str, Any]]) -> EvalReport:
    results: list[CaseResult] = []
    started_at = datetime.now(UTC).isoformat(timespec="seconds")

    for case in cases:
        expect = case["expect"]
        level = CEFRLevel(case.get("level", "A2"))
        t0 = time.perf_counter()
        try:
            r = await agent.correct(uuid.uuid4().hex, case["text"], level, case.get("context"))
        except LLMError as exc:
            results.append(CaseResult(case["id"], False, {}, _ms(t0), {}, error=str(exc)))
            continue
        c = r.correction
        flagged = not c.is_correct
        checks = {"detection": flagged == expect["has_error"]}
        if expect["has_error"]:
            checks["category"] = any(i.category in expect["categories"] for i in c.issues)
            checks["fix"] = normalize(expect["fixed"]) in normalize(c.corrected_text)
        results.append(
            CaseResult(
                id=case["id"],
                passed=all(checks.values()),
                checks=checks,
                latency_ms=r.latency_ms,
                output=c.model_dump(exclude={"message_id"}),
            )
        )

    error_cases = [r for r, c in zip(results, cases, strict=True) if c["expect"]["has_error"]]
    clean_cases = [r for r, c in zip(results, cases, strict=True) if not c["expect"]["has_error"]]
    accuracy = _rate(results, "detection")
    recall = _rate(error_cases, "category")
    fix = _rate(error_cases, "fix")
    fpr = 1 - _rate(clean_cases, "detection")
    metrics = {
        "score": round((accuracy + recall + fix + (1 - fpr)) / 4, 3),
        "detection_accuracy": accuracy,
        "category_recall": recall,
        "fix_rate": fix,
        "false_positive_rate": round(fpr, 3),
        "errors": float(sum(1 for r in results if r.error)),
        **_latency(results),
    }
    return EvalReport("corrector", agent.prompt.ref, agent.model_name, started_at, metrics, results)


# --- tutor ------------------------------------------------------------------------

# Frequent Portuguese function words that rarely appear in English text.
_PT_MARKERS = re.compile(
    r"\b(você|voce|não|nao|está|esta|muito|obrigad[oa]|então|também|porque|para|isso|uma)\b",
    re.I,
)
_CORRECTION_TALK = re.compile(
    r"\b(you should say|the correct (way|form)|instead of saying|small mistake|grammar|"
    r"correct sentence|you mean to say)\b",
    re.I,
)
_AI_TALK = re.compile(r"\b(as an ai|language model|i am an ai|i'm an ai)\b", re.I)


def tutor_checks(reply: str) -> dict[str, bool]:
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", reply.strip()) if s]
    return {
        "non_empty": bool(reply.strip()),
        "english_only": not _PT_MARKERS.search(reply),
        "short": len(sentences) <= 4,
        "keeps_conversation_going": "?" in reply,
        "does_not_correct": not _CORRECTION_TALK.search(reply),
        "stays_in_character": not _AI_TALK.search(reply),
    }


async def eval_tutor(
    agent: TutorAgent, content: ContentStore, cases: list[dict[str, Any]]
) -> EvalReport:
    results: list[CaseResult] = []
    started_at = datetime.now(UTC).isoformat(timespec="seconds")
    now = datetime.now(UTC)

    for case in cases:
        scenario = content.scenario(case["scenario"])
        history = [
            Message(
                id="0",
                session_id="eval",
                role=Role.ASSISTANT,
                content=scenario.opening_line,
                created_at=now,
            )
        ]
        history += [
            Message(
                id=str(i + 1),
                session_id="eval",
                role=Role(m["role"]),
                content=m["content"],
                created_at=now,
            )
            for i, m in enumerate(case["history"])
        ]
        t0 = time.perf_counter()
        try:
            reply = "".join([c async for c in agent.reply(scenario, scenario.level, history)])
        except LLMError as exc:
            results.append(CaseResult(case["id"], False, {}, _ms(t0), {}, error=str(exc)))
            continue
        checks = tutor_checks(reply)
        results.append(
            CaseResult(case["id"], all(checks.values()), checks, _ms(t0), {"reply": reply})
        )

    metrics = {
        "score": round(sum(r.passed for r in results) / max(len(results), 1), 3),
        **{f"check_{name}": _rate(results, name) for name in tutor_checks("x")},
        **_latency(results),
    }
    return EvalReport("tutor", agent.prompt.ref, agent.model_name, started_at, metrics, results)


# --- helpers ----------------------------------------------------------------------


def load_cases(dataset: Path) -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = yaml.safe_load(dataset.read_text("utf-8"))["cases"]
    return cases


def _rate(results: list[CaseResult], check: str) -> float:
    relevant = [r for r in results if check in r.checks]
    if not relevant:
        return 0.0
    return round(sum(r.checks[check] for r in relevant) / len(relevant), 3)


def _latency(results: list[CaseResult]) -> dict[str, float]:
    values = sorted(r.latency_ms for r in results if not r.error and r.latency_ms > 0)
    if not values:
        return {"latency_p50_ms": 0.0, "latency_p95_ms": 0.0}
    p95 = values[min(len(values) - 1, round(0.95 * (len(values) - 1)))]
    return {"latency_p50_ms": float(statistics.median(values)), "latency_p95_ms": float(p95)}


def _ms(t0: float) -> int:
    return int((time.perf_counter() - t0) * 1000)
