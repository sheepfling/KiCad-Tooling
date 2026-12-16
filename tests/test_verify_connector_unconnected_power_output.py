"""Carry generic connector power-output review through project gates."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.design_lint_fixtures import generic_connector_power_output_netlist
from tests.verify_connector_peer_gate_support import (
    ProjectGate,
    RuleMode,
    create_connector_peer_lint_project,
    run_connector_peer_lint_gate,
    set_connector_peer_rule_policy,
)

RULE_ID = "connector.unconnected_power_output"
CONTRACT_RELATIVE_PATH = "examples/projects/controller/tests/contract.json"
PolicyDecision = Literal["review", "block", "off", "ignore"]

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


def _report(
    project: Path, *, gate: ProjectGate, connected: bool = False, output_name: str
) -> DesignLintReport:
    observed = generic_connector_power_output_netlist(connected=connected)
    report = run_connector_peer_lint_gate(
        project,
        gate=gate,
        netlist=peer_pin_netlist_xml(observed).encode("utf-8"),
        output_name=output_name,
    )
    assert report.policy_path == CONTRACT_RELATIVE_PATH
    assert (
        report.policy_sha256
        == hashlib.sha256((project / CONTRACT_RELATIVE_PATH).read_bytes()).hexdigest()
    )
    return report


def _findings(report: DesignLintReport):
    return tuple(item for item in report.findings if item.rule_id == RULE_ID)


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_open_generic_power_outputs_reach_both_project_gates(
    synthetic_project: Path, gate: ProjectGate
) -> None:
    report = _report(synthetic_project, gate=gate, output_name=f"power-output-fault-{gate}")
    findings = _findings(report)
    assert {item.subject for item in findings} == {
        "J1.1: generic native power-output pin is unassigned",
        "J2.1: generic native power-output pin is unassigned",
    }
    for finding in findings:
        pin = finding.subject.split(":", maxsplit=1)[0]
        assert (finding.mode, finding.disposition) == ("review", "OPEN")
        assert finding.evidence["pin_electrical_type"] == ("power_out",)
        assert finding.evidence["native_pin_function"] == ("1",)
        assert finding.evidence[pin] == ()


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_assigned_generic_power_outputs_are_quiet_gate_controls(
    synthetic_project: Path, gate: ProjectGate
) -> None:
    report = _report(
        synthetic_project, gate=gate, connected=True, output_name=f"power-output-control-{gate}"
    )
    assert _findings(report) == ()


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    ("decision", "mode", "disposition"),
    (
        pytest.param("review", "review", "OPEN", id="project-review"),
        pytest.param("block", "block", "OPEN", id="project-block"),
        pytest.param("off", "off", "RULE_OFF", id="project-off"),
        pytest.param("ignore", None, "IGNORED", id="exact-ignore"),
    ),
)
def test_project_policy_controls_open_power_outputs_at_both_gates(
    synthetic_project: Path,
    gate: ProjectGate,
    decision: PolicyDecision,
    mode: RuleMode | None,
    disposition: Literal["OPEN", "RULE_OFF", "IGNORED"],
) -> None:
    ignores: tuple[DesignLintIgnore, ...] = ()
    if decision == "ignore":
        baseline = _report(
            synthetic_project, gate="verify", output_name=f"power-output-base-{gate}"
        )
        finding = next(item for item in _findings(baseline) if item.subject.startswith("J1.1:"))
        ignores = (
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=finding.fingerprint,
                reason="Synthetic project reviewed this exact open power output.",
            ),
        )
    set_connector_peer_rule_policy(
        synthetic_project,
        rule_id=RULE_ID,
        mode=mode,
        ignores=ignores,
        reason=f"Synthetic project selects {decision} for generic power outputs.",
    )
    report = _report(synthetic_project, gate=gate, output_name=f"power-output-{decision}-{gate}")
    findings = {item.subject.split(":", maxsplit=1)[0]: item for item in _findings(report)}
    assert set(findings) == {"J1.1", "J2.1"}
    assert findings["J1.1"].mode == ("review" if mode is None else mode)
    assert findings["J1.1"].disposition == disposition
    if decision == "ignore":
        assert findings["J2.1"].disposition == "OPEN"
    if decision == "block":
        assert report.status == "FAIL"
