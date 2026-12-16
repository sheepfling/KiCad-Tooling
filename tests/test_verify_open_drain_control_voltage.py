"""Carry open-collector control voltage reviews through project gates."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding, DesignLintIgnore
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.design_lint_fixtures.open_drain_control_voltage import (
    open_drain_control_voltage_netlist,
)
from tests.verify_component_peer_gate_support import (
    ProjectGate,
    RuleMode,
    create_component_peer_lint_project,
    run_component_peer_lint_gate,
    set_component_peer_rule_policy,
)

RULE_ID = "power.open_drain_control_input_pullup_voltage_review"
PolicyDecision = Literal["review", "block", "off", "ignore"]

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
    pytest.mark.rule_gate_integrity,
]


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    return create_component_peer_lint_project(tmp_path / "repository")


def _contract_path(project: Path) -> Path:
    return project / "examples/projects/controller/tests/contract.json"


def _set_rule_policy(
    project: Path,
    *,
    mode: RuleMode | None,
    ignores: tuple[DesignLintIgnore, ...] = (),
) -> None:
    set_component_peer_rule_policy(
        project,
        rule_id=RULE_ID,
        mode=mode,
        ignores=ignores,
        reason="Synthetic project records its open-collector control review decision.",
    )


def _run_gate(
    project: Path,
    *,
    gate: ProjectGate,
    observed: NetlistContract,
    output_name: str,
) -> DesignLintReport:
    report = run_component_peer_lint_gate(
        project,
        rule_id=RULE_ID,
        gate=gate,
        observed=observed,
        output_name=output_name,
        require_peer_pin_coverage=False,
        preserve_contract_metadata=True,
    )
    contract_path = _contract_path(project)
    assert report.policy_path == contract_path.relative_to(project).as_posix()
    assert report.policy_sha256 == hashlib.sha256(contract_path.read_bytes()).hexdigest()
    assert report.netlist_sha256
    return report


def _finding(report: DesignLintReport) -> DesignLintFinding:
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    assert len(findings) == 1
    finding = findings[0]
    assert finding.subject == (
        "U1.1 -> U2.1 on RESET_SIGNAL: open-collector pull-up voltage-domain review"
    )
    assert finding.evidence["pullup_rail_label"] == ("+5V: 5 V",)
    return finding


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_open_collector_control_pullup_voltage_fault_reaches_source_bound_project_gates(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=open_drain_control_voltage_netlist(),
        output_name=f"open-drain-control-voltage-fault-{gate}",
    )

    finding = _finding(report)
    assert report.status == "REVIEW"
    assert (finding.mode, finding.disposition) == ("review", "OPEN")
    assert finding.evidence["signal_net"] == ("RESET_SIGNAL",)
    assert finding.evidence["driver_supply_label"] == ("+3V3: 3.3 V",)
    assert finding.evidence["receiver_supply_label"] == ("+3V3: 3.3 V",)
    assert finding.evidence["pullup_label_relations"] == (
        "pullup_higher_than_driver",
        "pullup_higher_than_receiver",
    )


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    ("decision", "mode", "disposition"),
    (
        pytest.param("review", "review", "OPEN", id="project-review"),
        pytest.param("block", "block", "OPEN", id="project-block"),
        pytest.param("off", "off", "RULE_OFF", id="project-off"),
        pytest.param("ignore", "review", "IGNORED", id="exact-ignore"),
    ),
)
def test_project_policy_controls_open_collector_control_voltage_review(
    synthetic_project: Path,
    gate: ProjectGate,
    decision: PolicyDecision,
    mode: RuleMode,
    disposition: Literal["OPEN", "RULE_OFF", "IGNORED"],
) -> None:
    observed = open_drain_control_voltage_netlist()
    ignores: tuple[DesignLintIgnore, ...] = ()
    if decision == "ignore":
        baseline = _run_gate(
            synthetic_project,
            gate="verify",
            observed=observed,
            output_name="open-drain-control-voltage-ignore-baseline",
        )
        ignores = (
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=_finding(baseline).fingerprint,
                reason="Synthetic project reviews this exact pull-up voltage difference.",
            ),
        )

    _set_rule_policy(
        synthetic_project,
        mode=None if decision == "ignore" else mode,
        ignores=ignores,
    )
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=observed,
        output_name=f"open-drain-control-voltage-{decision}-{gate}",
    )

    finding = _finding(report)
    assert (finding.mode, finding.disposition) == (mode, disposition)


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    "observed",
    (
        pytest.param(
            open_drain_control_voltage_netlist(
                pullup_rail="+3V3", driver_rail="+3V3", receiver_rail="+3V3"
            ),
            id="equal-voltage-labels",
        ),
        pytest.param(
            open_drain_control_voltage_netlist(resistor_dnp=True),
            id="dnp-pullup",
        ),
        pytest.param(
            open_drain_control_voltage_netlist(extra_pullup_rail="+1V8"),
            id="ambiguous-pullup-rails",
        ),
        pytest.param(
            open_drain_control_voltage_netlist(driver_type="open_emitter"),
            id="open-emitter",
        ),
        pytest.param(
            open_drain_control_voltage_netlist(receiver_function="GPIO0"),
            id="non-control-input",
        ),
        pytest.param(
            open_drain_control_voltage_netlist(receiver_type="bidirectional"),
            id="bidirectional-receiver",
        ),
        pytest.param(
            open_drain_control_voltage_netlist(missing_pin_type="U2.3"),
            id="incomplete-pin-inventory",
        ),
        pytest.param(
            open_drain_control_voltage_netlist(pullup_rail="PULLUP"),
            id="unparsed-rail-label",
        ),
    ),
)
def test_equal_or_ambiguous_controls_remain_quiet_through_project_gates(
    synthetic_project: Path,
    gate: ProjectGate,
    observed: NetlistContract,
) -> None:
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=observed,
        output_name=f"open-drain-control-voltage-control-{gate}",
    )

    assert not any(item.rule_id == RULE_ID for item in report.findings)
