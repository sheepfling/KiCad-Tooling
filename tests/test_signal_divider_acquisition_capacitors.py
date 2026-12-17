"""Unmodeled capacitors invalidate the single pole acquisition estimate."""

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import ComponentContract, ContractCoachReport, DesignLintPolicy
from kicad_tooling.hwrepo.signal_divider_models import (
    SignalDividerAcquisitionBudget,
    SignalDividerSourceResistance,
)
from tests.design_lint_fixtures.signal_divider import signal_divider_map, signal_divider_netlist

RULE_ID = "interface.signal_divider_input_range_mismatch"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


@pytest.mark.parametrize(
    ("dnp", "mapped", "expected"),
    (
        (False, True, "INCOMPLETE"),
        (True, True, "COMPLETE"),
        (False, False, "COMPLETE"),
    ),
)
def test_input_capacitor_requires_a_separate_acquisition_model(
    dnp: bool, mapped: bool, expected: str
) -> None:
    mapping = signal_divider_map(tolerance_percents=(1, 1))
    (divider,) = mapping.dividers
    if mapped:
        divider = divider.model_copy(
            update={
                "source_resistance": SignalDividerSourceResistance(
                    minimum_ohms=0, maximum_ohms=0, basis="Synthetic ideal source"
                ),
                "acquisition_budget": SignalDividerAcquisitionBudget(
                    maximum_sampling_capacitance_pf=10,
                    maximum_switch_resistance_ohms=0,
                    required_time_constants=8,
                    available_acquisition_ns=10000,
                    basis="Synthetic timing",
                ),
            }
        )
    observed = signal_divider_netlist()
    observed = observed.model_copy(
        update={
            "components": {
                **observed.components,
                "C1": ComponentContract(value="1nF", footprint="Synthetic:0603"),
            },
            "component_symbols": {**observed.component_symbols, "C1": "Device:C"},
            "component_pin_numbers": {**observed.component_pin_numbers, "C1": ("1", "2")},
            "nets": {
                **observed.nets,
                "ADC_IN": (*observed.nets["ADC_IN"], "C1.1"),
                "GND": (*observed.nets["GND"], "C1.2"),
            },
            "dnp_components": ("C1",) if dnp else (),
        }
    )
    report = evaluate(
        "synthetic-cap",
        ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic-cap",
            observed=observed,
            netlist_sha256="a" * 64,
        ),
        DesignLintPolicy(signal_divider_map=mapping.model_copy(update={"dividers": (divider,)})),
    )
    entry = report.signal_divider_coverage.entries[0]
    assert entry.status == expected
    assert entry.unmodeled_capacitors == (("C1",) if mapped and not dnp else ())
    if entry.unmodeled_capacitors:
        assert entry.calculated_acquisition_required_ns is None
        finding = next(item for item in report.findings if item.rule_id == RULE_ID)
        assert finding.evidence["unmodeled_input_capacitors"] == ("C1",)


@pytest.mark.parametrize("inventory", (None, ("1",), ("1", "2", "3")))
def test_native_tap_assignment_blocks_even_with_incomplete_capacitor_inventory(
    inventory: tuple[str, ...] | None,
) -> None:
    from kicad_tooling.hwrepo.netlist_pin_assignments import netlist_pin_net_index
    from kicad_tooling.hwrepo.signal_divider_capacitors import unmodeled_divider_capacitors

    observed = signal_divider_netlist()
    observed = observed.model_copy(
        update={
            "component_symbols": {**observed.component_symbols, "C1": "Device:C"},
            "component_pin_numbers": {
                **observed.component_pin_numbers,
                **({} if inventory is None else {"C1": inventory}),
            },
            "nets": {**observed.nets, "ADC_IN": (*observed.nets["ADC_IN"], "C1.1")},
        }
    )
    assert unmodeled_divider_capacitors("ADC_IN", observed, netlist_pin_net_index(observed)) == (
        "C1",
    )
