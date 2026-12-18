"""Candidate-only prompts require independent dispositions for a rate."""

import pytest

from kicad_tooling.hwrepo.cohort_incremental_metrics import incremental_prompt_metrics
from kicad_tooling.hwrepo.cohort_measurement_models import CohortUnit

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]


def test_incremental_metrics_exclude_duplicates_and_unresolved_rates() -> None:
    units = (
        CohortUnit(
            id="a",
            applicability="supported",
            baseline="quiet",
            candidate="prompt",
            disposition="actionable_policy_gap",
        ),
        CohortUnit(
            id="b",
            applicability="supported",
            baseline="quiet",
            candidate="prompt",
            disposition="documented_no_action",
        ),
        CohortUnit(id="c", applicability="supported", baseline="quiet", candidate="prompt"),
        CohortUnit(
            id="d",
            applicability="supported",
            baseline="prompt",
            candidate="prompt",
            disposition="baseline_duplicate",
        ),
    )
    result = incremental_prompt_metrics(units)
    assert result == {
        "candidate_only_prompts": 3,
        "actionable": 1,
        "documented_no_action": 1,
        "unresolved": 1,
        "actionable_fraction": None,
    }
    assert incremental_prompt_metrics(units[:2])["actionable_fraction"] == 0.5
    assert incremental_prompt_metrics(())["actionable_fraction"] is None
