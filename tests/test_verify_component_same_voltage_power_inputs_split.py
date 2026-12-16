"""Carry same-voltage IC supply-input review through project gates."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.models import DesignLintIgnore, DesignLintReport, NetlistContract
from tests.design_lint_fixtures.same_voltage_power_inputs import (
    RULE_ID,
    same_voltage_power_input_netlist,
)
from tests.verify_component_peer_gate_support import (
    ProjectGate,
    RuleMode,
    create_component_peer_lint_project,
    run_component_peer_lint_gate,
    set_component_peer_rule_policy,
)

PolicyDecision = Literal["default_off", "block", "off", "ignore"]

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    return create_component_peer_lint_project(tmp_path / "repository")


def _set_rule_policy(
    project: Path,
    *,
    mode: RuleMode | None,
    ignores: tuple[DesignLintIgnore, ...] = (),
    reason: str,
) -> None:
    set_component_peer_rule_policy(
        project,
        rule_id=RULE_ID,
        mode=mode,
        ignores=ignores,
        reason=reason,
    )


def _run_gate(
    project: Path,
    *,
    gate: ProjectGate,
    observed: NetlistContract,
    output_name: str,
) -> DesignLintReport:
    return run_component_peer_lint_gate(
        project,
        rule_id=RULE_ID,
        gate=gate,
        observed=observed,
        output_name=output_name,
        require_peer_pin_coverage=False,
        preserve_contract_metadata=True,
    )


def _finding(report: DesignLintReport):
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    assert len(findings) == 1
    finding = findings[0]
    assert finding.evidence["U1.1"] == ("+3V3",)
    assert finding.evidence["U1.2"] == ("3.3V",)
    return finding


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_catalog_default_keeps_same_voltage_ic_supply_review_opt_in(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=same_voltage_power_input_netlist(),
        output_name=f"same-voltage-ic-supply-default-{gate}",
    )

    finding = _finding(report)
    assert (finding.mode, finding.disposition) == ("off", "RULE_OFF")


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_project_review_exposes_split_same_voltage_ic_supply_inputs(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    _set_rule_policy(
        synthetic_project,
        mode="review",
        reason="Synthetic project opts into same-voltage split supply-input review.",
    )
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=same_voltage_power_input_netlist(),
        output_name=f"same-voltage-ic-supply-review-{gate}",
    )

    finding = _finding(report)
    assert (finding.mode, finding.disposition) == ("review", "OPEN")


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    "observed",
    (
        same_voltage_power_input_netlist(nets={"+3V3": ("U1.1", "U1.2")}),
        same_voltage_power_input_netlist(nets={"+3V3": ("U1.1",), "+1V8": ("U1.2",)}),
        same_voltage_power_input_netlist(electrical_types={"U1.1": "power_in", "U1.2": "passive"}),
        same_voltage_power_input_netlist(functions={"U1.1": "VDD", "U1.2": "VDD"}),
        same_voltage_power_input_netlist(dnp=("U1",)),
        same_voltage_power_input_netlist(pin_numbers=("1", "2", "3")),
        same_voltage_power_input_netlist(nets={"+3V3": ("U1.1",)}),
        same_voltage_power_input_netlist(reference="J1"),
    ),
    ids=(
        "common-net",
        "different-voltage-labels",
        "passive-pin",
        "same-function-covered-elsewhere",
        "dnp",
        "incomplete-inventory",
        "open-supply-input",
        "connector",
    ),
)
def test_same_voltage_ic_supply_controls_stay_quiet_at_project_gates(
    synthetic_project: Path,
    gate: ProjectGate,
    observed: NetlistContract,
) -> None:
    _set_rule_policy(
        synthetic_project,
        mode="review",
        reason="Synthetic project opts into same-voltage split supply-input review.",
    )
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=observed,
        output_name=f"same-voltage-ic-supply-control-{gate}",
    )

    assert not any(item.rule_id == RULE_ID for item in report.findings)


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    ("decision", "mode", "disposition"),
    (
        pytest.param("default_off", None, "RULE_OFF", id="catalog-default-off"),
        pytest.param("block", "block", "OPEN", id="project-block"),
        pytest.param("off", "off", "RULE_OFF", id="project-off"),
        pytest.param("ignore", "review", "IGNORED", id="exact-ignore"),
    ),
)
def test_project_policy_controls_same_voltage_ic_supply_review(
    synthetic_project: Path,
    gate: ProjectGate,
    decision: PolicyDecision,
    mode: RuleMode | None,
    disposition: Literal["RULE_OFF", "OPEN", "IGNORED"],
) -> None:
    ignores: tuple[DesignLintIgnore, ...] = ()
    if decision == "ignore":
        _set_rule_policy(
            synthetic_project,
            mode="review",
            reason="Synthetic project opts into same-voltage split supply-input review.",
        )
        baseline = _run_gate(
            synthetic_project,
            gate="verify",
            observed=same_voltage_power_input_netlist(),
            output_name="same-voltage-ic-supply-ignore-baseline",
        )
        ignores = (
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=_finding(baseline).fingerprint,
                reason="Synthetic project reviewed this exact split-supply exception.",
            ),
        )

    _set_rule_policy(
        synthetic_project,
        mode=mode,
        ignores=ignores,
        reason=f"Synthetic project gate policy selects {decision}.",
    )
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=same_voltage_power_input_netlist(),
        output_name=f"same-voltage-ic-supply-policy-{decision}-{gate}",
    )

    finding = _finding(report)
    assert finding.mode == (mode or "off")
    assert finding.disposition == disposition
    if decision == "block":
        assert report.status == "FAIL"
