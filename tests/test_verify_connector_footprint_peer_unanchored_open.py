"""Carry unanchored connector peer-open lint through both project gates."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintReport,
    DesignLintRuleOverride,
    ProjectTestContract,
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

RULE_ID = "connector.footprint_peer_pin_unanchored_open_outlier"


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    root = create_connector_lint_project(tmp_path / "repository")
    base_policy = connector_lint_policy()
    policy = DesignLintPolicy(
        rules=(
            *base_policy.rules,
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Synthetic project opts into reviewing unanchored peer contacts.",
            ),
        )
    )
    clear_connectivity_expectations(root, design_lint=policy)
    return root


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    ("scenario", "fault"),
    (
        pytest.param("footprint-alias-unanchored-open-fault", True, id="fault"),
        pytest.param("footprint-alias-unanchored-open-control", False, id="control"),
    ),
)
def test_unanchored_peer_open_is_visible_through_project_gates(
    synthetic_project: Path,
    gate: str,
    scenario: str,
    fault: bool,
) -> None:
    if gate == "verify":
        result = verify_with_synthetic_connector_evidence(synthetic_project, scenario=scenario)
        assert result.status == "FAIL", result.error
        assert result.design_lint is not None
        report = result.design_lint
    else:
        output_name = f"unanchored-open-{scenario}"
        result = check_ci_with_synthetic_connector_evidence(
            synthetic_project,
            output_name,
            scenario=scenario,
        )
        assert result.status == "FAIL"
        summary = read_model(
            synthetic_project / "build" / output_name / "controller/summary.json",
            ValidationSummary,
        )
        assert summary.checks["design_lint"].status == "FAIL"
        report = read_model(
            synthetic_project / "build" / output_name / "controller/design-lint.json",
            DesignLintReport,
        )

    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    if not fault:
        assert findings == ()
        return

    assert report.status == "REVIEW"
    assert len(findings) == 1
    finding = findings[0]
    assert finding.mode == "review"
    assert finding.disposition == "OPEN"
    assert finding.evidence["assignments"] == ("J1.2=DATA", "J2.2=<unassigned>")
    assert finding.evidence["open_pins"] == ("J2.2",)
    assert finding.evidence["common_anchor_pin_numbers"] == ()


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    ("decision", "expected_mode", "expected_disposition"),
    (
        pytest.param("default_off", "off", "RULE_OFF", id="default-off"),
        pytest.param("block", "block", "OPEN", id="project-block"),
        pytest.param("off", "off", "RULE_OFF", id="project-off"),
        pytest.param("ignore", "review", "IGNORED", id="exact-ignore"),
    ),
)
def test_project_policy_controls_unanchored_peer_open_at_both_gates(
    synthetic_project: Path,
    gate: str,
    decision: str,
    expected_mode: str,
    expected_disposition: str,
) -> None:
    contract_path = synthetic_project / "examples/projects/controller/tests/contract.json"
    contract = read_model(contract_path, ProjectTestContract)
    if decision == "ignore":
        initial = verify_with_synthetic_connector_evidence(
            synthetic_project,
            scenario="footprint-alias-unanchored-open-fault",
        )
        assert initial.design_lint is not None
        initial_finding = next(
            item for item in initial.design_lint.findings if item.rule_id == RULE_ID
        )
        ignores = (
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=initial_finding.fingerprint,
                reason="Synthetic project reviewed this exact unanchored contact.",
            ),
        )
    else:
        initial_finding = None
        ignores = ()

    policy = connector_lint_policy(ignores=ignores)
    rules = policy.rules
    if decision in {"block", "off", "ignore"}:
        rules = (
            *rules,
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode=("block" if decision == "block" else "off" if decision == "off" else "review"),
                reason=f"Synthetic project decision: {decision}.",
            ),
        )
    write_model(
        contract_path,
        contract.model_copy(update={"design_lint": policy.model_copy(update={"rules": rules})}),
    )

    scenario = "footprint-alias-unanchored-open-fault"
    if gate == "verify":
        result = verify_with_synthetic_connector_evidence(synthetic_project, scenario=scenario)
        assert result.status == "FAIL", result.error
        assert result.design_lint is not None
        report = result.design_lint
    else:
        output_name = f"unanchored-open-policy-{decision}"
        result = check_ci_with_synthetic_connector_evidence(
            synthetic_project,
            output_name,
            scenario=scenario,
        )
        assert result.status == "FAIL"
        summary = read_model(
            synthetic_project / "build" / output_name / "controller/summary.json",
            ValidationSummary,
        )
        assert summary.checks["design_lint"].status == "FAIL"
        report = read_model(
            synthetic_project / "build" / output_name / "controller/design-lint.json",
            DesignLintReport,
        )

    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "UNDECLARED"
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    assert len(findings) == 1
    finding = findings[0]
    assert finding.mode == expected_mode
    assert finding.disposition == expected_disposition
    assert finding.evidence["assignments"] == ("J1.2=DATA", "J2.2=<unassigned>")
    if initial_finding is not None:
        assert finding.fingerprint == initial_finding.fingerprint
