"""Verify cross-interface return-domain review reaches both project gates."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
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
    pytest.mark.return_path_lint,
    pytest.mark.rule_gate_integrity,
]

RULE_ID = "connector.return_domains_across_interfaces"
ProjectGate = Literal["verify", "check_all"]
RuleMode = Literal["review", "block", "off"]


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    root = create_connector_lint_project(tmp_path / "repository")
    clear_connectivity_expectations(
        root,
        design_lint=connector_lint_policy(),
    )
    return root


def _set_rule_policy(
    project: Path,
    *,
    mode: RuleMode | None,
    ignores: tuple[DesignLintIgnore, ...] = (),
) -> None:
    contract_path = project / "examples/projects/controller/tests/contract.json"
    contract = read_model(contract_path, ProjectTestContract)
    policy = connector_lint_policy(ignores=ignores)
    rules = policy.rules
    if mode is not None:
        rules = (
            *rules,
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode=mode,
                reason=f"Synthetic project selects {mode} for cross-interface returns.",
            ),
        )
    write_model(
        contract_path,
        contract.model_copy(update={"design_lint": policy.model_copy(update={"rules": rules})}),
    )


def _run_gate(
    project: Path,
    *,
    gate: ProjectGate,
    scenario: str,
    output_name: str,
) -> DesignLintReport:
    if gate == "verify":
        result = verify_with_synthetic_connector_evidence(project, scenario=scenario)
        assert result.design_lint is not None, result.error
        return result.design_lint

    result = check_ci_with_synthetic_connector_evidence(
        project,
        output_name,
        scenario=scenario,
    )
    assert result.status == "FAIL"
    summary = read_model(
        project / f"build/{output_name}/controller/summary.json",
        ValidationSummary,
    )
    assert summary.checks["design_lint"].status == "FAIL"
    return read_model(
        project / f"build/{output_name}/controller/design-lint.json",
        DesignLintReport,
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_split_cross_interface_returns_are_reviewed_by_default_at_both_gates(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    report = _run_gate(
        synthetic_project,
        gate=gate,
        scenario="three-interface-return-split-fault",
        output_name=f"cross-interface-return-domain-fault-{gate}",
    )

    assert report.status == "REVIEW"
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "UNDECLARED"
    finding = next(item for item in report.findings if item.rule_id == RULE_ID)
    assert finding.subject == "connector return domains across different interface identities"
    assert finding.evidence == {
        "RS485_RETURN": ("J3.2",),
        "UART_0V": ("J2.2",),
        "USB_GND": ("J1.2",),
    }
    assert finding.mode == "review"
    assert finding.disposition == "OPEN"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_common_cross_interface_return_control_is_quiet_at_both_gates(
    synthetic_project: Path, gate: ProjectGate
) -> None:
    report = _run_gate(
        synthetic_project,
        gate=gate,
        scenario="three-interface-return-common-control",
        output_name=f"cross-interface-return-domain-control-{gate}",
    )

    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "UNDECLARED"
    assert RULE_ID not in {item.rule_id for item in report.findings}


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    ("decision", "mode", "disposition"),
    (
        pytest.param("project-block", "block", "OPEN", id="project-block"),
        pytest.param("project-off", "off", "RULE_OFF", id="project-off"),
        pytest.param("exact-ignore", "review", "IGNORED", id="exact-ignore"),
    ),
)
def test_cross_interface_return_policy_is_respected_at_both_gates(
    synthetic_project: Path,
    gate: ProjectGate,
    decision: str,
    mode: RuleMode,
    disposition: Literal["OPEN", "RULE_OFF", "IGNORED"],
) -> None:
    ignores: tuple[DesignLintIgnore, ...] = ()
    if decision == "exact-ignore":
        baseline = _run_gate(
            synthetic_project,
            gate="verify",
            scenario="three-interface-return-split-fault",
            output_name="cross-interface-return-ignore-baseline",
        )
        baseline_findings = tuple(item for item in baseline.findings if item.rule_id == RULE_ID)
        assert len(baseline_findings) == 1
        ignores = (
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=baseline_findings[0].fingerprint,
                reason="Synthetic project reviewed these returns as intentionally isolated.",
            ),
        )

    _set_rule_policy(synthetic_project, mode=mode, ignores=ignores)
    report = _run_gate(
        synthetic_project,
        gate=gate,
        scenario="three-interface-return-split-fault",
        output_name=f"cross-interface-return-policy-{decision}-{gate}",
    )
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)

    assert len(findings) == 1
    assert findings[0].mode == mode
    assert findings[0].disposition == disposition
