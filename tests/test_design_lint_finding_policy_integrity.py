"""Validate policy disposition consistency in saved findings."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]


def _data() -> dict[str, object]:
    return {
        "rule_id": "connector.repeated_pin_function",
        "fingerprint": "a" * 64,
        "subject": "J1.1",
        "message": "Review connection",
        "evidence": {"pin": ("J1.1",)},
        "mode": "review",
        "disposition": "OPEN",
    }


@pytest.mark.parametrize(
    "mode,disposition,reason",
    (("off", "OPEN", None), ("review", "RULE_OFF", None), ("block", "IGNORED", None)),
)
def test_impossible_saved_policy_dispositions_are_rejected(
    mode: str, disposition: str, reason: str | None
) -> None:
    with pytest.raises(ValidationError):
        DesignLintFinding.model_validate(
            {**_data(), "mode": mode, "disposition": disposition, "reason": reason}
        )


@pytest.mark.parametrize(
    "mode,disposition,reason",
    (("review", "OPEN", None), ("block", "IGNORED", "Reviewed"), ("off", "RULE_OFF", None)),
)
def test_valid_saved_policy_dispositions_are_retained(
    mode: str, disposition: str, reason: str | None
) -> None:
    finding = DesignLintFinding.model_validate(
        {**_data(), "mode": mode, "disposition": disposition, "reason": reason}
    )
    assert finding.disposition == disposition
