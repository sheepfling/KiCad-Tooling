"""Carry the opt-in unanchored all-open connector review through project gates."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintReport,
    DesignLintRuleOverride,
    ValidationSummary,
)
from tests.verify_design_lint_support import (
    check_ci_with_synthetic_connector_evidence,
    clear_connectivity_expectations,
    connector_lint_policy,
    create_connector_lint_project,
    verify_with_synthetic_connector_evidence,
)

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
]

RULE_ID = "connector.footprint_peer_pin_all_open_unanchored"
FAULT = "footprint-alias-unanchored-all-open-fault"
CONTROL = "footprint-alias-unanchored-all-open-control"


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    root = create_connector_lint_project(tmp_path / "repository")
    clear_connectivity_expectations(root)
    return root


def _project_policy(
    mode: str | None = None,
    *,
    ignores: tuple[DesignLintIgnore, ...] = (),
) -> DesignLintPolicy:
    base = connector_lint_policy(ignores=ignores)
    rules = base.rules
    if mode is not None:
        rules = (
            *rules,
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode=mode,
                reason=f"Synthetic project decision: {mode}.",
            ),
        )
    return base.model_copy(update={"rules": rules})


def _run_gate(root: Path, gate: str, output_name: str, scenario: str) -> DesignLintReport:
    if gate == "verify":
        result = verify_with_synthetic_connector_evidence(root, scenario=scenario)
        assert result.status == "FAIL", result.error
        assert result.design_lint is not None
        return result.design_lint

    result = check_ci_with_synthetic_connector_evidence(root, output_name, scenario=scenario)
    assert result.status == "FAIL"
    controller = root / "build" / output_name / "controller"
    summary = read_model(controller / "summary.json", ValidationSummary)
    assert summary.checks["design_lint"].status == "FAIL"
    return read_model(controller / "design-lint.json", DesignLintReport)


def _set_project_policy(root: Path, policy: DesignLintPolicy) -> None:
    clear_connectivity_expectations(root, design_lint=policy)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    ("scenario", "fault"),
    (
        pytest.param(FAULT, True, id="fault"),
        pytest.param(CONTROL, False, id="control"),
    ),
)
def test_unanchored_all_open_review_reaches_both_project_gates(
    synthetic_project: Path,
    gate: str,
    scenario: str,
    fault: bool,
) -> None:
    _set_project_policy(synthetic_project, _project_policy("review"))

    report = _run_gate(synthetic_project, gate, f"all-open-{scenario}", scenario)
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)

    if not fault:
        assert findings == ()
        return

    assert report.status == "REVIEW"
    assert len(findings) == 1
    finding = findings[0]
    assert finding.mode == "review"
    assert finding.disposition == "OPEN"
    assert finding.evidence["assignments"] == (
        "J1.2=<unassigned>",
        "J2.2=<unassigned>",
    )
    assert finding.evidence["open_pins"] == ("J1.2", "J2.2")
    assert finding.evidence["common_anchor_pin_numbers"] == ()


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    ("decision", "expected_mode", "expected_disposition"),
    (
        pytest.param("default", "off", "RULE_OFF", id="default-off"),
        pytest.param("block", "block", "OPEN", id="project-block"),
        pytest.param("off", "off", "RULE_OFF", id="project-off"),
        pytest.param("ignore", "review", "IGNORED", id="exact-ignore"),
    ),
)
def test_project_policy_controls_unanchored_all_open_at_both_gates(
    synthetic_project: Path,
    gate: str,
    decision: str,
    expected_mode: str,
    expected_disposition: str,
) -> None:
    if decision == "ignore":
        _set_project_policy(synthetic_project, _project_policy("review"))
        initial = _run_gate(synthetic_project, gate, "all-open-ignore-baseline", FAULT)
        initial_finding = next(item for item in initial.findings if item.rule_id == RULE_ID)
        policy = _project_policy(
            "review",
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=initial_finding.fingerprint,
                    reason="Synthetic project reviewed this exact open peer contact.",
                ),
            ),
        )
    else:
        initial_finding = None
        policy = _project_policy(None if decision == "default" else decision)
    _set_project_policy(synthetic_project, policy)

    report = _run_gate(
        synthetic_project,
        gate,
        f"all-open-policy-{decision}",
        FAULT,
    )
    finding = next(item for item in report.findings if item.rule_id == RULE_ID)

    assert finding.mode == expected_mode
    assert finding.disposition == expected_disposition
    assert finding.evidence["assignments"] == (
        "J1.2=<unassigned>",
        "J2.2=<unassigned>",
    )
    if initial_finding is not None:
        assert finding.fingerprint == initial_finding.fingerprint
