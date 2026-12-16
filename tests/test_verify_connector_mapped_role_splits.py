"""Verify mapped supply and return split reviews through project gates."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_rule_types import DesignLintRuleId
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.verify_component_peer_gate_support import run_component_peer_lint_gate
from tests.verify_connector_mapped_role_split_support import (
    create_role_split_project,
    role_split_netlist,
)
from tests.verify_connector_peer_gate_support import ProjectGate, set_connector_peer_rule_policy

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
]

Role = Literal["supply", "return"]


def _rule(role: Role) -> DesignLintRuleId:
    return (
        "connector.mapped_supply_contacts_split_nets"
        if role == "supply"
        else "connector.mapped_return_contacts_split_nets"
    )


def _report(project: Path, gate: ProjectGate, role: Role, name: str) -> DesignLintReport:
    source = role_split_netlist()
    rule = _rule(role)
    report = run_component_peer_lint_gate(
        project,
        rule_id=rule,
        gate=gate,
        observed=source,
        output_name=name,
        require_peer_pin_coverage=False,
    )
    assert (
        report.netlist_sha256 == hashlib.sha256(peer_pin_netlist_xml(source).encode()).hexdigest()
    )
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "COMPLETE"
    assert (
        report.connector_coverage.interface_catalog_sha256
        == hashlib.sha256((project / "catalog/interfaces.json").read_bytes()).hexdigest()
    )
    return report


@pytest.mark.design_lint_rule(rule_id="connector.mapped_supply_contacts_split_nets")
@pytest.mark.design_lint_rule(rule_id="connector.mapped_return_contacts_split_nets")
@pytest.mark.parametrize("role", ("supply", "return"))
@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("separate", (False, True), ids=("shared-domain", "separate-domains"))
def test_mapped_role_split_project_gates(
    tmp_path: Path, role: Role, gate: ProjectGate, separate: bool
) -> None:
    project = create_role_split_project(tmp_path / "repository", role, separate_domains=separate)
    report = _report(project, gate, role, "role-split")
    findings = tuple(
        item
        for item in report.findings
        if item.rule_id == f"connector.mapped_{role}_contacts_split_nets"
    )
    assert len(findings) == (0 if separate else 1)
    if findings:
        assert findings[0].mode == "review"
        assert findings[0].evidence["assigned_nets"] == ("NODE_A", "NODE_B")


@pytest.mark.design_lint_rule(rule_id="connector.mapped_supply_contacts_split_nets")
@pytest.mark.design_lint_rule(rule_id="connector.mapped_return_contacts_split_nets")
@pytest.mark.parametrize("role", ("supply", "return"))
@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("decision", ("block", "off", "ignore"))
def test_mapped_role_split_project_policy(
    tmp_path: Path, role: Role, gate: ProjectGate, decision: str
) -> None:
    project = create_role_split_project(tmp_path / "repository", role)
    rule = _rule(role)
    baseline = _report(project, "verify", role, "baseline")
    finding = next(item for item in baseline.findings if item.rule_id == rule)
    ignores = (
        (
            DesignLintIgnore(
                rule_id=rule, fingerprint=finding.fingerprint, reason="Intentional split"
            ),
        )
        if decision == "ignore"
        else ()
    )
    set_connector_peer_rule_policy(
        project,
        rule_id=rule,
        mode=None if decision == "ignore" else "block" if decision == "block" else "off",
        ignores=ignores,
        reason="Synthetic reviewed decision",
    )
    report = _report(project, gate, role, "policy")
    current = next(item for item in report.findings if item.rule_id == rule)
    assert (
        current.disposition == {"block": "OPEN", "off": "RULE_OFF", "ignore": "IGNORED"}[decision]
    )
    if decision == "block":
        assert report.status == "FAIL"
