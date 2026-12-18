"""``conversa-evals``: run agent evals against the configured model.

uv run conversa-evals corrector
uv run conversa-evals tutor --model qwen3:4b
uv run conversa-evals corrector --min-score 0.7      # exit 1 below threshold (CI gate)
uv run conversa-evals corrector --compare evals/reports/<previous>.json
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any

from conversa.agents import TutorAgent
from conversa.api.container import build_container
from conversa.config import LLMProvider, Settings
from conversa.evals.runner import EvalReport, eval_corrector, eval_tutor, load_cases

EVALS_DIR = Path(__file__).resolve().parents[3] / "evals"


class BackendUnavailableError(RuntimeError):
    pass


async def evaluate(settings: Settings, agent: str, cases: list[dict[str, Any]]) -> EvalReport:
    container = build_container(settings)
    try:
        health = await container.chat_model.health()
        if not health.reachable:
            raise BackendUnavailableError(health.detail)
        if agent == "corrector":
            return await eval_corrector(container.corrector, cases)
        tutor = TutorAgent(container.chat_model, container.content.pair)
        return await eval_tutor(tutor, container.content, cases)
    finally:
        await container.aclose()


def print_report(report: EvalReport, baseline: dict[str, float] | None) -> None:
    print(f"\n{report.agent}  prompt={report.prompt}  model={report.model}")
    print("-" * 64)
    for name, value in report.metrics.items():
        delta = ""
        if baseline and name in baseline:
            diff = value - baseline[name]
            delta = f"   ({'+' if diff >= 0 else ''}{diff:.3f} vs baseline)"
        print(f"  {name:24} {value:>10}{delta}")
    failed = [c for c in report.cases if not c.passed]
    if failed:
        print(f"\n  {len(failed)} failing case(s):")
        for c in failed:
            why = c.error or ", ".join(k for k, ok in c.checks.items() if not ok)
            print(f"   - {c.id}: {why}")
            if c.output and not c.error:
                print(f"       output: {json.dumps(c.output, ensure_ascii=False)[:220]}")


def save_report(report: EvalReport) -> Path:
    reports = EVALS_DIR / "reports"
    reports.mkdir(exist_ok=True)
    safe_model = "".join(ch if ch.isalnum() or ch in ".-" else "-" for ch in report.model)
    stamp = report.started_at.replace(":", "").replace("+0000", "Z")
    out = reports / f"{stamp}-{report.agent}-{safe_model}.json"
    out.write_text(json.dumps(report.to_dict(), ensure_ascii=False, indent=2), "utf-8")
    return out


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="conversa-evals")
    parser.add_argument("agent", choices=["corrector", "tutor"])
    parser.add_argument("--model", help="override CONVERSA_LLM_MODEL")
    parser.add_argument("--demo", action="store_true", help="use the rule-based demo model")
    parser.add_argument("--no-few-shot", action="store_true", help="ablation: disable few-shot")
    parser.add_argument("--min-score", type=float, help="exit 1 if score is below this")
    parser.add_argument("--compare", type=Path, help="previous report JSON to diff against")
    parser.add_argument("--dataset", type=Path, help="override the dataset file")
    args = parser.parse_args(argv)

    overrides: dict[str, Any] = {"database_path": Path(":memory:")}
    if args.model:
        overrides["llm_model"] = args.model
    if args.demo:
        overrides["llm_provider"] = LLMProvider.DEMO
    if args.no_few_shot:
        overrides["corrector_few_shot"] = False
    settings = Settings(**overrides)

    cases = load_cases(args.dataset or EVALS_DIR / "datasets" / f"{args.agent}.yaml")
    baseline = None
    if args.compare:
        baseline = json.loads(args.compare.read_text("utf-8"))["metrics"]

    try:
        report = asyncio.run(evaluate(settings, args.agent, cases))
    except BackendUnavailableError as exc:
        print(f"model backend unreachable: {exc}", file=sys.stderr)
        sys.exit(2)

    print_report(report, baseline)
    print(f"\n  report: {save_report(report)}")
    if args.min_score is not None and report.metrics["score"] < args.min_score:
        print(f"  FAIL: score {report.metrics['score']} < {args.min_score}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
