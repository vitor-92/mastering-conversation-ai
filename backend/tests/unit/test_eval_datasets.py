"""Eval datasets are data that code depends on: validate them like content."""

from pathlib import Path
from typing import Any

import pytest

from conversa.adapters.content_fs import FileContentStore
from conversa.evals.runner import load_cases

DATASETS = Path(__file__).resolve().parents[2] / "evals" / "datasets"


@pytest.fixture(scope="module")
def corrector_cases() -> list[dict[str, Any]]:
    return load_cases(DATASETS / "corrector.yaml")


@pytest.fixture(scope="module")
def tutor_cases() -> list[dict[str, Any]]:
    return load_cases(DATASETS / "tutor.yaml")


def test_case_ids_are_unique(
    corrector_cases: list[dict[str, Any]], tutor_cases: list[dict[str, Any]]
) -> None:
    for cases in (corrector_cases, tutor_cases):
        ids = [c["id"] for c in cases]
        assert len(ids) == len(set(ids))


def test_corrector_expectations_are_well_formed(
    corrector_cases: list[dict[str, Any]], content: FileContentStore
) -> None:
    for case in corrector_cases:
        expect = case["expect"]
        if expect["has_error"]:
            assert expect["categories"], case["id"]
            assert set(expect["categories"]) <= set(content.taxonomy.ids), case["id"]
            assert expect["fixed"], case["id"]
        else:
            assert set(expect) == {"has_error"}, case["id"]


def test_corrector_set_keeps_clean_sentences(corrector_cases: list[dict[str, Any]]) -> None:
    clean = sum(not c["expect"]["has_error"] for c in corrector_cases)
    assert clean / len(corrector_cases) >= 0.2, "keep false-positive coverage"


def test_tutor_cases_reference_real_scenarios_and_end_with_user(
    tutor_cases: list[dict[str, Any]], content: FileContentStore
) -> None:
    for case in tutor_cases:
        content.scenario(case["scenario"])
        assert case["history"][-1]["role"] == "user", case["id"]
