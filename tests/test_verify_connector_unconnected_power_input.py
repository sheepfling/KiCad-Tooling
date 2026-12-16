"""Carry generic connector power-input reviews through source-bound gates."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.design_lint_fixtures.connectors import generic_connector_power_input_netlist
from tests.verify_connector_peer_gate_support import (
    ProjectGate,
    RuleMode,
    create_connector_peer_lint_project,
    run_connector_peer_lint_gate,
    set_connector_peer_rule_policy,
)

RULE_ID = "connector.unconnected_power_input"
CONTRACT_RELATIVE_PATH = "examples/projects/controller/tests/contract.json"

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    return create_connector_peer_lint_project(tmp_path / "repository")


def _netlist(*, connected: bool = False, function: str | None = "1") -> NetlistContract:
    return generic_connector_power_input_netlist(
        connected=connected,
        function=function,
        references=("J1", "J2"),
    )


def _report(
    project: Path,
    *,
    gate: ProjectGate,
    observed: NetlistContract,
    output_name: str,
) -> DesignLintReport:
    report = run_connector_peer_lint_gate(
        project,
        gate=gate,
        netlist=peer_pin_netlist_xml(observed).encode("utf-8"),
        output_name=output_name,
    )
    contract_path = project / CONTRACT_RELATIVE_PATH
    assert report.policy_path == CONTRACT_RELATIVE_PATH
    assert report.policy_sha256 == hashlib.sha256(contract_path.read_bytes()).hexdigest()
    return report


def _findings(report: DesignLintReport):
    return tuple(item for item in report.findings if item.rule_id == RULE_ID)


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_generic_unconnected_power_input_fault_reaches_project_gates(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    report = _report(
        synthetic_project,
        gate=gate,
        observed=_netlist(),
        output_name=f"generic-connector-power-input-fault-{gate}",
    )

    findings = _findings(report)
    assert {item.subject for item in findings} == {
        "J1.1: generic native power-input pin is unassigned",
        "J2.1: generic native power-input pin is unassigned",
    }
    assert report.netlist_sha256
    assert report.status == "REVIEW"
    for finding in findings:
        pin = finding.subject.split(":", maxsplit=1)[0]
        assert (finding.mode, finding.disposition) == ("review", "OPEN")
        assert finding.evidence["pin_electrical_type"] == ("power_in",)
        assert finding.evidence["native_pin_function"] == ("1",)
        assert finding.evidence[pin] == ()


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_assigned_generic_power_inputs_are_quiet_gate_controls(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    report = _report(
        synthetic_project,
        gate=gate,
        observed=_netlist(connected=True),
        output_name=f"generic-connector-power-input-control-{gate}",
    )

    assert _findings(report) == ()
    assert report.netlist_sha256


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    ("decision", "mode", "disposition"),
    (
        pytest.param("block", "block", "OPEN", id="project-block"),
        pytest.param("off", "off", "RULE_OFF", id="project-off"),
        pytest.param("ignore", None, "IGNORED", id="exact-ignore"),
    ),
)
def test_project_policy_controls_open_power_inputs_at_both_gates(
    synthetic_project: Path,
    gate: ProjectGate,
    decision: str,
    mode: RuleMode | None,
    disposition: str,
) -> None:
    baseline = _report(
        synthetic_project,
        gate="verify",
        observed=_netlist(),
        output_name=f"generic-connector-power-input-baseline-{gate}-{decision}",
    )
    ignores: tuple[DesignLintIgnore, ...] = ()
    if decision == "ignore":
        finding = next(item for item in _findings(baseline) if item.subject.startswith("J1.1:"))
        ignores = (
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=finding.fingerprint,
                reason="Synthetic project reviewed this exact open connector contact",
            ),
        )

    set_connector_peer_rule_policy(
        synthetic_project,
        rule_id=RULE_ID,
        mode=mode,
        ignores=ignores,
        reason=f"Synthetic project selects {decision} for generic power-input contacts",
    )
    report = _report(
        synthetic_project,
        gate=gate,
        observed=_netlist(),
        output_name=f"generic-connector-power-input-{decision}-{gate}",
    )

    findings = {item.subject.split(":", maxsplit=1)[0]: item for item in _findings(report)}
    assert set(findings) == {"J1.1", "J2.1"}
    assert findings["J1.1"].disposition == disposition
    assert findings["J1.1"].mode == ("review" if mode is None else mode)
    if decision == "ignore":
        assert findings["J2.1"].disposition == "OPEN"
