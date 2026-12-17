"""Validate retained native DRC constraint evidence at the JSON boundary."""

import json

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_drc_models import PcbDrcConstraintCoverage

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]


def covered_record() -> dict[str, object]:
    return {
        "constraint": "track_width",
        "status": "COVERED",
        "expected_min_nm": 200_000,
        "observed_min_nm": 200_000,
        "rule_names": ("synthetic-width",),
    }


@pytest.mark.parametrize("severity", [None, "error", "warning", "exclusion"])
def test_covered_record_accepts_active_or_implicit_severity(severity: str | None) -> None:
    record = covered_record() | {"observed_severity": severity}
    assert PcbDrcConstraintCoverage.model_validate(record).status == "COVERED"


@pytest.mark.parametrize("change", [{"observed_severity": "ignore"}, {"issue": "Unverified rule"}])
def test_covered_record_rejects_ignored_or_unverified_evidence(change: dict[str, str]) -> None:
    record = covered_record() | change
    with pytest.raises(ValidationError, match="cannot be ignored or report an issue"):
        PcbDrcConstraintCoverage.model_validate_json(json.dumps(record))


def test_ignored_record_retains_explanation() -> None:
    record = covered_record() | {
        "status": "IGNORED",
        "observed_severity": "ignore",
        "issue": "Native rule is ignored.",
    }
    assert PcbDrcConstraintCoverage.model_validate(record).status == "IGNORED"
