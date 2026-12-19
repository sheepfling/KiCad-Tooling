"""Ensure saved PASS reports cannot conceal open findings."""

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding, DesignLintIgnore
from kicad_tooling.hwrepo.design_lint_fingerprint import design_lint_fingerprint
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]


def _finding() -> DesignLintFinding:
    return DesignLintFinding(
        rule_id="connector.repeated_pin_function",
        fingerprint=design_lint_fingerprint(
            "connector.repeated_pin_function", "J1.1", {"pin": ("J1.1",)}
        ),
        subject="J1.1",
        message="Review",
        evidence={"pin": ("J1.1",)},
        mode="review",
        disposition="OPEN",
    )


@pytest.mark.parametrize("mode", ("review", "block"))
def test_pass_rejects_open_findings(mode: str) -> None:
    finding = _finding().model_copy(update={"mode": mode})
    with pytest.raises(ValueError, match="cannot contain open"):
        DesignLintReport(status="PASS", project_id="synthetic", findings=(finding,))


@pytest.mark.parametrize("disposition", ("IGNORED", "RULE_OFF"))
def test_pass_retains_resolved_policy_findings(disposition: str) -> None:
    finding = _finding().model_copy(
        update={
            "mode": "off" if disposition == "RULE_OFF" else "review",
            "disposition": disposition,
            "reason": "Synthetic decision",
        }
    )
    ignores = (
        (
            DesignLintIgnore(
                rule_id=finding.rule_id,
                fingerprint=finding.fingerprint,
                reason="Synthetic decision",
            ),
        )
        if disposition == "IGNORED"
        else ()
    )
    assert DesignLintReport(
        status="PASS", project_id="synthetic", findings=(finding,), policy_ignores=ignores
    ).findings
