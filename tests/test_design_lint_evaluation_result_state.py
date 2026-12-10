"""Exclusive success and early-report states for design-lint preparation."""

from __future__ import annotations

from typing import cast

import pytest

from kicad_tooling.hwrepo.design_lint_evaluation_types import (
    DesignLintEvaluationPreparation,
    DesignLintEvaluationPreparationResult,
)
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport

pytestmark = [pytest.mark.design_lint, pytest.mark.architecture]


def test_preparation_result_accepts_one_prepared_context_or_report() -> None:
    prepared = cast(DesignLintEvaluationPreparation, object())
    report = cast(DesignLintReport, object())

    prepared_result = DesignLintEvaluationPreparationResult(prepared=prepared)
    report_result = DesignLintEvaluationPreparationResult(report=report)

    assert prepared_result.prepared is prepared
    assert prepared_result.report is None
    assert report_result.prepared is None
    assert report_result.report is report


@pytest.mark.parametrize(
    ("prepared", "report"),
    ((None, None), (object(), object())),
    ids=("missing-outcome", "ambiguous-outcome"),
)
def test_preparation_result_rejects_missing_or_ambiguous_outcome(
    prepared: object | None,
    report: object | None,
) -> None:
    with pytest.raises(ValueError, match="exactly one of prepared or report"):
        DesignLintEvaluationPreparationResult(
            prepared=cast(DesignLintEvaluationPreparation | None, prepared),
            report=cast(DesignLintReport | None, report),
        )
