"""Shared project-gate helpers for connector peer power-pin lint tests."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintReport,
    DesignLintRuleOverride,
    ProjectTestContract,
    ValidationSummary,
)
from tests.verify_design_lint_support import connector_lint_policy
from tests.verify_peer_power_pin_support import (
    PeerPowerPinScenario,
    check_ci_with_peer_power_pin_evidence,
    verify_peer_power_pin_evidence,
)

PeerPowerGate = Literal["verify", "check_all"]
PeerPowerRuleMode = Literal["review", "block", "off"]


def write_peer_power_pin_policy(
    project: Path,
    *,
    rule_id: str,
    mode: PeerPowerRuleMode | None,
    ignores: tuple[DesignLintIgnore, ...] = (),
) -> None:
    """Set one peer-power rule's reviewed policy in a disposable template."""
    contract_path = project / "examples/projects/controller/tests/contract.json"
    contract = read_model(contract_path, ProjectTestContract)
    policy = connector_lint_policy(ignores=ignores)
    rules = policy.rules
    if mode is not None:
        rules = (
            *rules,
            DesignLintRuleOverride(
                rule_id=rule_id,
                mode=mode,
                reason=f"Synthetic project gate policy selects {mode}.",
            ),
        )
    write_model(
        contract_path,
        contract.model_copy(update={"design_lint": policy.model_copy(update={"rules": rules})}),
    )


def run_peer_power_pin_project_gate(
    project: Path,
    *,
    gate: PeerPowerGate,
    scenario: PeerPowerPinScenario,
    fault: bool,
    output_name: str,
) -> DesignLintReport:
    """Return design-lint evidence from verify or check_all on a synthetic project."""
    if gate == "verify":
        result = verify_peer_power_pin_evidence(project, scenario=scenario, fault=fault)
        assert result.status == "FAIL", result.error
        assert result.design_lint is not None
        return result.design_lint

    result = check_ci_with_peer_power_pin_evidence(
        project, output_name, scenario=scenario, fault=fault
    )
    assert result.status == "FAIL"
    output = project / "build" / output_name / "controller"
    summary = read_model(output / "summary.json", ValidationSummary)
    assert summary.checks["design_lint"].status == "FAIL"
    return read_model(output / "design-lint.json", DesignLintReport)


def assert_peer_power_pin_coverage_undeclared(report: DesignLintReport) -> None:
    """Keep missing contract coverage visible while retaining heuristic findings."""
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "UNDECLARED"
