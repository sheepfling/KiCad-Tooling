"""Carry open-drain alert and interrupt voltage reviews through project gates."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding, DesignLintIgnore
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.design_lint_fixtures.open_drain_control_voltage import (
    open_drain_alert_voltage_netlist,
)
from tests.verify_open_drain_voltage_gate_support import (
    ProjectGate,
    RuleMode,
    create_open_drain_voltage_project,
    run_open_drain_voltage_project_gate,
    set_open_drain_voltage_rule_policy,
)

RULE_ID = "power.open_drain_alert_input_pullup_voltage_review"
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
    return create_open_drain_voltage_project(tmp_path / "repository")


def _set_rule_policy(
    project: Path,
    *,
    mode: RuleMode | None,
    ignores: tuple[DesignLintIgnore, ...] = (),
) -> None:
    set_open_drain_voltage_rule_policy(
        project,
        rule_id=RULE_ID,
        mode=mode,
        ignores=ignores,
        reason="Synthetic project records its open-drain alert review decision.",
    )


def _run_gate(
    project: Path,
    *,
    gate: ProjectGate,
    observed: NetlistContract,
    output_name: str,
) -> DesignLintReport:
    return run_open_drain_voltage_project_gate(
        project,
        rule_id=RULE_ID,
        gate=gate,
        observed=observed,
        output_name=output_name,
    )


def _finding(report: DesignLintReport) -> DesignLintFinding:
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    assert len(findings) == 1
    finding = findings[0]
    assert finding.subject == (
        "U1.1 -> U2.1 on ALERT_SIGNAL: open-collector alert/interrupt pull-up voltage review"
    )
    assert finding.evidence["alert_input"] == ("U2.1: ALERT_N (Synthetic:Receiver)",)
    assert finding.evidence["pullup_rail_label"] == ("+5V: 5 V",)
    return finding


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_alert_pullup_voltage_fault_reaches_source_bound_project_gates(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=open_drain_alert_voltage_netlist(),
        output_name=f"open-drain-alert-voltage-fault-{gate}",
    )

    finding = _finding(report)
    assert report.status == "REVIEW"
    assert (finding.mode, finding.disposition) == ("review", "OPEN")
    assert finding.evidence["signal_net"] == ("ALERT_SIGNAL",)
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
def test_project_policy_controls_open_drain_alert_voltage_review(
    synthetic_project: Path,
    gate: ProjectGate,
    decision: PolicyDecision,
    mode: RuleMode,
    disposition: Literal["OPEN", "RULE_OFF", "IGNORED"],
) -> None:
    observed = open_drain_alert_voltage_netlist()
    ignores: tuple[DesignLintIgnore, ...] = ()
    if decision == "ignore":
        baseline = _run_gate(
            synthetic_project,
            gate="verify",
            observed=observed,
            output_name="open-drain-alert-voltage-ignore-baseline",
        )
        ignores = (
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=_finding(baseline).fingerprint,
                reason="Synthetic project reviews this exact alert pull-up difference.",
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
        output_name=f"open-drain-alert-voltage-{decision}-{gate}",
    )

    finding = _finding(report)
    assert (finding.mode, finding.disposition) == (mode, disposition)


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    "observed",
    (
        pytest.param(
            open_drain_alert_voltage_netlist(
                pullup_rail="+3V3", driver_rail="+3V3", receiver_rail="+3V3"
            ),
            id="equal-rail-labels",
        ),
        pytest.param(
            open_drain_alert_voltage_netlist(resistor_dnp=True),
            id="unfitted-pullup",
        ),
        pytest.param(
            open_drain_alert_voltage_netlist(extra_pullup_rail="+1V8"),
            id="ambiguous-pullup-rails",
        ),
        pytest.param(
            open_drain_alert_voltage_netlist(driver_type="open_emitter"),
            id="different-open-output-type",
        ),
        pytest.param(
            open_drain_alert_voltage_netlist(receiver_function="SDA"),
            id="i2c-role-is-separate",
        ),
        pytest.param(
            open_drain_alert_voltage_netlist(receiver_function="RESET_N"),
            id="control-role-is-separate",
        ),
        pytest.param(
            open_drain_alert_voltage_netlist(receiver_type="bidirectional"),
            id="ambiguous-input-direction",
        ),
        pytest.param(
            open_drain_alert_voltage_netlist(missing_pin_type="U2.3"),
            id="incomplete-supply-evidence",
        ),
        pytest.param(
            open_drain_alert_voltage_netlist(pullup_rail="PULLUP"),
            id="unparsed-rail-label",
        ),
        pytest.param(
            open_drain_alert_voltage_netlist().model_copy(update={"dnp_components": ("U2",)}),
            id="dnp-receiver",
        ),
        pytest.param(
            open_drain_alert_voltage_netlist(second_alert_receiver=True),
            id="multiple-alert-endpoints",
        ),
    ),
)
def test_unsupported_or_equal_alert_controls_stay_quiet_through_project_gates(
    synthetic_project: Path,
    gate: ProjectGate,
    observed: NetlistContract,
) -> None:
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=observed,
        output_name=f"open-drain-alert-voltage-control-{gate}",
    )

    assert not any(item.rule_id == RULE_ID for item in report.findings)
