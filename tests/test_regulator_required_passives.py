"""Regressions for project-authored regulator passive topology checks."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_power_candidates import scan_power_candidates
from kicad_tooling.hwrepo.design_lint_power_inputs import PowerCandidateInputs
from kicad_tooling.hwrepo.design_lint_power_regulator_passives import (
    regulator_required_passive_candidates,
)
from kicad_tooling.hwrepo.models import (
    ComponentContract,
    ContractCoachReport,
    DesignLintPolicy,
    DesignLintRuleOverride,
)
from kicad_tooling.hwrepo.regulator_passive_models import (
    RegulatorPassiveComponentRequirement,
    RegulatorPassivePinRequirement,
    RegulatorPassiveTopologyAlternative,
    RegulatorPassiveTopologyMap,
    RegulatorPassiveTopologyRequirement,
    RegulatorRequiredPassive,
)
from tests.test_regulator_feedback import regulator_feedback_map, regulator_netlist
from tests.test_regulator_feedback import report as feedback_report

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]

RULE_ID = "power.regulator_required_passive_topology_mismatch"


@pytest.mark.parametrize("fault", (False, True))
def test_passive_map_preserves_exact_terminal_identity(fault: bool) -> None:
    from kicad_tooling.hwrepo.regulator_passive_checks import regulator_passive_topology_issues

    mapping = topology_map()
    item = mapping.requirements[0]
    passive = item.required_passives[0]
    component = RegulatorPassiveComponentRequirement.model_validate(
        {
            **passive.component.model_dump(),
            "pins": ({"pin": "C1.A", "net": "REG_OUT"}, {"pin": "C1.a", "net": "FB"}),
        }
    )
    passive = passive.model_copy(update={"component": component})
    mapping = mapping.model_copy(
        update={"requirements": (item.model_copy(update={"required_passives": (passive,)}),)}
    )
    observed = regulator_netlist(with_compensation_capacitor=True)
    observed = observed.model_copy(
        update={
            "component_pin_numbers": {**observed.component_pin_numbers, "C1": ("A", "a")},
            "nets": {
                net: tuple(
                    {"C1.1": "C1.a" if fault else "C1.A", "C1.2": "C1.A" if fault else "C1.a"}.get(
                        pin, pin
                    )
                    for pin in pins
                )
                for net, pins in observed.nets.items()
            },
        }
    )
    assert bool(regulator_passive_topology_issues(mapping, observed)) is fault


def topology_map(*, include_alternative: bool = False) -> RegulatorPassiveTopologyMap:
    return RegulatorPassiveTopologyMap(
        basis="Synthetic reviewed regulator application schematic",
        requirements=(
            RegulatorPassiveTopologyRequirement(
                id="main-regulator",
                basis="Synthetic reviewed compensation topology",
                regulator=RegulatorPassiveComponentRequirement(
                    reference="U1",
                    value="SYNTH-ADJ",
                    symbol="Synthetic:AdjustableRegulator",
                    footprint="Synthetic:SOIC-8",
                    pins=(
                        RegulatorPassivePinRequirement(pin="U1.1", net="REG_OUT"),
                        RegulatorPassivePinRequirement(pin="U1.2", net="FB"),
                        RegulatorPassivePinRequirement(pin="U1.3", net="VIN"),
                        RegulatorPassivePinRequirement(pin="U1.4", net="GND"),
                        *(
                            RegulatorPassivePinRequirement(pin=f"U1.{pin}", net=None)
                            for pin in range(5, 9)
                        ),
                    ),
                ),
                required_passives=(
                    RegulatorRequiredPassive(
                        role="feedback-compensation",
                        component=RegulatorPassiveComponentRequirement(
                            reference="C1",
                            value="100pF",
                            symbol="Device:C",
                            footprint="Synthetic:0603",
                            pins=(
                                RegulatorPassivePinRequirement(pin="C1.1", net="REG_OUT"),
                                RegulatorPassivePinRequirement(pin="C1.2", net="FB"),
                            ),
                        ),
                    ),
                ),
                approved_alternatives=(
                    (
                        RegulatorPassiveTopologyAlternative(
                            id="alternate-compensation",
                            basis="Synthetic reviewed alternate compensation population",
                            required_passives=(
                                RegulatorRequiredPassive(
                                    role="feedback-compensation",
                                    component=RegulatorPassiveComponentRequirement(
                                        reference="C2",
                                        value="10pF",
                                        symbol="Device:C",
                                        footprint="Synthetic:0603",
                                        pins=(
                                            RegulatorPassivePinRequirement(
                                                pin="C2.1", net="REG_OUT"
                                            ),
                                            RegulatorPassivePinRequirement(pin="C2.2", net="FB"),
                                        ),
                                    ),
                                ),
                            ),
                        ),
                    )
                    if include_alternative
                    else ()
                ),
            ),
        ),
    )


def lint(netlist, *, mode: str | None = None):
    policy = DesignLintPolicy(
        regulator_passive_topology_map=topology_map(),
        rules=()
        if mode is None
        else (
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode=mode,
                reason="Synthetic policy exercise",
            ),
        ),
    )
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-regulator",
        observed=netlist,
        netlist_sha256="a" * 64,
    )
    return evaluate("synthetic-regulator", coach, policy)


def catalog_reachable_rule_ids() -> set[str]:
    return {
        item.rule_id
        for item in regulator_required_passive_candidates(regulator_netlist(), topology_map())
    }


@pytest.mark.architecture
def test_regulator_passive_rule_is_routed_through_power_candidate_group() -> None:
    power_inputs = PowerCandidateInputs(
        component_role_map=None,
        power_path_map=None,
        power_sequence_map=None,
        oscillator_output_path_map=None,
        ic_decoupling_map=None,
        regulator_passive_topology_map=topology_map(),
    )
    findings = scan_power_candidates(regulator_netlist(), power_inputs)
    assert any(item.rule_id == RULE_ID for item in findings)

    root = Path(__file__).parents[1] / "kicad_tooling" / "hwrepo"
    evaluation_tree = ast.parse(
        (root / "design_lint_evaluation_candidates.py").read_text(encoding="utf-8")
    )
    assert not any(
        isinstance(node, ast.Name) and node.id == "regulator_required_passive_candidates"
        for node in ast.walk(evaluation_tree)
    )

    aggregation_tree = ast.parse(
        (root / "design_lint_candidate_aggregation.py").read_text(encoding="utf-8")
    )
    power_scan_call = next(
        node
        for node in ast.walk(aggregation_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "scan_power_candidates"
    )
    assert len(power_scan_call.args) >= 2
    power_argument = power_scan_call.args[1]
    assert isinstance(power_argument, ast.Attribute)
    assert isinstance(power_argument.value, ast.Name)
    assert power_argument.value.id == "inputs"
    assert power_argument.attr == "power"


def with_alternate_passive(source):
    components = dict(source.components)
    components["C2"] = ComponentContract(value="10pF", footprint="Synthetic:0603")
    nets = dict(source.nets)
    nets["REG_OUT"] = (*nets["REG_OUT"], "C2.1")
    nets["FB"] = (*nets["FB"], "C2.2")
    return source.model_copy(
        update={
            "components": components,
            "nets": nets,
            "component_symbols": {**source.component_symbols, "C2": "Device:C"},
            "component_pin_numbers": {**source.component_pin_numbers, "C2": ("1", "2")},
        }
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_missing_required_compensation_passive_is_reviewed() -> None:
    source = regulator_netlist()
    baseline = feedback_report(source, regulator_feedback_map())
    assert not any(
        item.rule_id == "power.regulator_feedback_mismatch" for item in baseline.findings
    )
    result = lint(source)
    finding = next(item for item in result.findings if item.rule_id == RULE_ID)
    assert finding.mode == "review"
    assert "C1 is absent" in finding.message
    assert "not verified by this check" in finding.message


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_exact_present_topology_is_a_valid_control() -> None:
    report = lint(regulator_netlist(with_compensation_capacitor=True))
    assert not any(item.rule_id == RULE_ID for item in report.findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("pin", ("U1.1", "U1.2", "C1.1", "C1.2"))
def test_open_required_topology_pin_is_reviewed(pin: str) -> None:
    source = regulator_netlist(with_compensation_capacitor=True)
    observed = source.model_copy(update={"unconnected_nets": {"open": (pin.lower(),)}})
    finding = next(item for item in lint(observed).findings if item.rule_id == RULE_ID)
    assert f"{pin} is explicitly unconnected" in finding.message
    assert not any(item.rule_id == RULE_ID for item in lint(source).findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_explicitly_approved_alternative_topology_is_a_valid_control() -> None:
    alternate = with_alternate_passive(regulator_netlist())
    dnp_primary = with_alternate_passive(
        regulator_netlist(with_compensation_capacitor=True)
    ).model_copy(update={"dnp_components": ("C1",)})
    report = evaluate(
        "synthetic-regulator",
        ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic-regulator",
            observed=alternate,
            netlist_sha256="a" * 64,
        ),
        DesignLintPolicy(regulator_passive_topology_map=topology_map(include_alternative=True)),
    )
    assert not any(item.rule_id == RULE_ID for item in report.findings)
    dnp_report = evaluate(
        "synthetic-regulator",
        ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic-regulator",
            observed=dnp_primary,
            netlist_sha256="a" * 64,
        ),
        DesignLintPolicy(regulator_passive_topology_map=topology_map(include_alternative=True)),
    )
    assert not any(item.rule_id == RULE_ID for item in dnp_report.findings)

    mixed = with_alternate_passive(regulator_netlist(with_compensation_capacitor=True))
    mixed_report = evaluate(
        "synthetic-regulator",
        ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic-regulator",
            observed=mixed,
            netlist_sha256="a" * 64,
        ),
        DesignLintPolicy(regulator_passive_topology_map=topology_map(include_alternative=True)),
    )
    assert any(item.rule_id == RULE_ID for item in mixed_report.findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_dnp_or_wrong_net_required_passive_is_reported_and_can_block() -> None:
    source = regulator_netlist(with_compensation_capacitor=True)
    dnp_source = source.model_copy(update={"dnp_components": ("C1",)})
    wrong_net_source = source.model_copy(
        update={
            "nets": {
                **source.nets,
                "REG_OUT": tuple(pin for pin in source.nets["REG_OUT"] if pin != "C1.1"),
                "OTHER": ("C1.1",),
            }
        }
    )
    assert any(item.rule_id == RULE_ID for item in lint(dnp_source).findings)
    blocked = lint(wrong_net_source, mode="block")
    assert next(item for item in blocked.findings if item.rule_id == RULE_ID).mode == "block"
    disabled = lint(wrong_net_source, mode="off")
    finding = next(item for item in disabled.findings if item.rule_id == RULE_ID)
    assert finding.disposition == "RULE_OFF"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_candidate_output_is_order_stable() -> None:
    source = regulator_netlist()
    reordered = source.model_copy(
        update={
            "components": dict(reversed(tuple(source.components.items()))),
            "nets": dict(reversed(tuple(source.nets.items()))),
        }
    )
    assert lint(source).findings == lint(reordered).findings
