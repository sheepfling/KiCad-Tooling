"""Reviewed RS-485 split midpoint capacitor fault and control cases."""

import pytest

from kicad_tooling.hwrepo.models import ComponentContract
from kicad_tooling.hwrepo.rs485_heuristics import rs485_checks
from kicad_tooling.hwrepo.rs485_models import Rs485Analysis
from kicad_tooling.hwrepo.split_termination_capacitor_models import (
    SplitTerminationCapacitorRequirement,
)
from tests.electrical_rs485_support import rs485_netlist, rs485_requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint]


def _requirement() -> Rs485Analysis:
    spec = rs485_requirement(termination_mode="split")
    bus = spec.buses[0]
    pair = bus.pairs[0]
    endpoint = pair.terminations[0]
    cap = SplitTerminationCapacitorRequirement(
        reference="C90",
        expected_symbol="Device:C",
        expected_footprint="Synthetic:C",
        midpoint_pin="C90.1",
        reference_pin="C90.2",
        reference_net="GND_BUS",
        minimum_nominal_capacitance_pf=90,
        maximum_nominal_capacitance_pf=110,
    )
    endpoint = endpoint.model_copy(update={"midpoint_capacitor": cap})
    pair = pair.model_copy(update={"terminations": (endpoint, *pair.terminations[1:])})
    bus = bus.model_copy(update={"pairs": (pair,)})
    return spec.model_copy(update={"buses": (bus,)})


@pytest.mark.parametrize("fault", ("control", "missing", "dnp", "value", "symbol", "net"))
def test_midpoint_capacitor_uses_exact_native_evidence(fault: str) -> None:
    spec = _requirement()
    source = rs485_netlist(spec)
    if fault != "missing":
        mid = spec.buses[0].pairs[0].terminations[0].midpoint_net
        assert mid is not None
        source = source.model_copy(
            update={
                "components": {
                    **source.components,
                    "C90": ComponentContract(
                        value="120pF" if fault == "value" else "100pF", footprint="Synthetic:C"
                    ),
                },
                "component_symbols": {
                    **source.component_symbols,
                    "C90": "Device:R" if fault == "symbol" else "Device:C",
                },
                "component_pin_numbers": {**source.component_pin_numbers, "C90": ("1", "2")},
                "nets": {
                    **source.nets,
                    mid: (*source.nets[mid], "C90.1"),
                    "OTHER" if fault == "net" else "GND_BUS": (
                        *source.nets.get("OTHER" if fault == "net" else "GND_BUS", ()),
                        "C90.2",
                    ),
                },
                "dnp_components": (*source.dnp_components, "C90")
                if fault == "dnp"
                else source.dnp_components,
            }
        )
    checks = {item.id: item for item in rs485_checks(spec, source)}
    check = checks["rs485/fieldbus/pair/shared/termination/local-end/midpoint-capacitor"]
    assert check.status == ("PASS" if fault == "control" else "FAIL")
