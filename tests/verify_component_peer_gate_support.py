"""Synthetic project-gate adapters for component peer-pin heuristic tests."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Literal

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintReport,
    DesignLintRuleOverride,
    NetlistContract,
    ProjectTestContract,
    ValidationSummary,
)
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.verify_component_power_pin_gate_support import (
    check_all_component_power_pin_evidence,
    create_component_power_pin_lint_project,
    verify_component_power_pin_evidence,
)

ProjectGate = Literal["verify", "check_all"]
RuleMode = Literal["review", "block", "off"]


def create_component_peer_lint_project(path: Path) -> Path:
    """Create a public-template project with component connectivity expectations cleared."""
    return create_component_power_pin_lint_project(path)


def set_component_peer_rule_policy(
    project: Path,
    *,
    rule_id: str,
    mode: RuleMode | None,
    ignores: tuple[DesignLintIgnore, ...] = (),
    reason: str,
) -> None:
    """Write one rule's reviewed project decision while preserving other policy entries."""
    contract_path = project / "examples/projects/controller/tests/contract.json"
    contract = read_model(contract_path, ProjectTestContract)
    policy = contract.design_lint or DesignLintPolicy()
    rules = tuple(rule for rule in policy.rules if rule.rule_id != rule_id)
    retained_ignores = tuple(item for item in policy.ignores if item.rule_id != rule_id)
    if mode is not None:
        rules = (*rules, DesignLintRuleOverride(rule_id=rule_id, mode=mode, reason=reason))
    write_model(
        contract_path,
        contract.model_copy(
            update={
                "design_lint": policy.model_copy(
                    update={"rules": rules, "ignores": (*retained_ignores, *ignores)}
                )
            },
        ),
    )


def run_component_peer_lint_gate(
    project: Path,
    *,
    rule_id: str,
    gate: ProjectGate,
    observed: NetlistContract,
    output_name: str,
    require_peer_pin_coverage: bool = True,
    preserve_contract_metadata: bool = False,
) -> DesignLintReport:
    """Run verify or check_all using source-bound synthetic native netlist evidence."""
    if gate == "verify":
        result = verify_component_power_pin_evidence(
            project,
            observed,
            preserve_contract_metadata=preserve_contract_metadata,
        )
        assert result.status == "FAIL", result.error
        assert result.design_lint is not None
        report = result.design_lint
    else:
        summary = check_all_component_power_pin_evidence(
            project,
            output_name,
            observed,
            preserve_contract_metadata=preserve_contract_metadata,
        )
        assert summary.status == "FAIL"
        output = project / "build" / output_name / "controller"
        persisted_summary = read_model(output / "summary.json", ValidationSummary)
        assert persisted_summary.checks["design_lint"].status == "FAIL"
        report = read_model(output / "design-lint.json", DesignLintReport)

    expected_netlist_digest = hashlib.sha256(
        peer_pin_netlist_xml(
            observed,
            preserve_contract_metadata=preserve_contract_metadata,
        ).encode("utf-8")
    ).hexdigest()
    assert report.netlist_sha256 == expected_netlist_digest
    if require_peer_pin_coverage:
        assert any(item.rule_id == rule_id for item in report.component_peer_pin_coverage)
    return report
