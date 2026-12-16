"""Source-bound project-gate helpers for open-drain voltage review tests."""

from __future__ import annotations

import hashlib
from pathlib import Path

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.verify_component_peer_gate_support import (
    ProjectGate,
    RuleMode,
    create_component_peer_lint_project,
    run_component_peer_lint_gate,
    set_component_peer_rule_policy,
)


def create_open_drain_voltage_project(path: Path) -> Path:
    """Create a public-template controller project for synthetic netlist gates."""
    return create_component_peer_lint_project(path)


def open_drain_voltage_contract_path(project: Path) -> Path:
    """Return the project's authored test contract carrying lint policy."""
    return project / "examples/projects/controller/tests/contract.json"


def set_open_drain_voltage_rule_policy(
    project: Path,
    *,
    rule_id: str,
    mode: RuleMode | None,
    ignores: tuple[DesignLintIgnore, ...] = (),
    reason: str,
) -> None:
    """Write the selected rule decision while preserving unrelated policy."""
    set_component_peer_rule_policy(
        project,
        rule_id=rule_id,
        mode=mode,
        ignores=ignores,
        reason=reason,
    )


def run_open_drain_voltage_project_gate(
    project: Path,
    *,
    rule_id: str,
    gate: ProjectGate,
    observed: NetlistContract,
    output_name: str,
) -> DesignLintReport:
    """Run a project gate and bind its policy and netlist evidence to inputs."""
    report = run_component_peer_lint_gate(
        project,
        rule_id=rule_id,
        gate=gate,
        observed=observed,
        output_name=output_name,
        require_peer_pin_coverage=False,
        preserve_contract_metadata=True,
    )
    contract_path = open_drain_voltage_contract_path(project)
    assert report.policy_path == contract_path.relative_to(project).as_posix()
    assert report.policy_sha256 == hashlib.sha256(contract_path.read_bytes()).hexdigest()
    assert report.netlist_sha256
    return report
