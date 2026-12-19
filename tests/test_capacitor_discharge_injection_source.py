"""Bind a reviewed injection source to the native discharge node."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_discharge_time_models import CapacitorDischargeTime
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.power_path_models import PowerPathEndpointRequirement
from tests.test_capacitor_discharge_injected_stress import injected_envelope
from tests.test_capacitor_discharge_path import discharge_path_netlist
from tests.test_component_voltage_ratings import requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def source_envelope() -> CapacitorDischargeTime:
    data = injected_envelope(0.001).model_dump()
    data["injection"]["source_endpoint"] = PowerPathEndpointRequirement(
        reference="J1",
        pin="J1.1",
        symbol="Connector_Generic:Conn_01x02",
        footprint="Synthetic:Connector",
        net="VINPUT",
    )
    return CapacitorDischargeTime.model_validate(data)


def source_observation():
    observed = discharge_path_netlist()
    return observed.model_copy(
        update={
            "components": {
                **observed.components,
                "J1": ComponentContract(value="Input", footprint="Synthetic:Connector"),
            },
            "component_symbols": {
                **observed.component_symbols,
                "J1": "Connector_Generic:Conn_01x02",
            },
            "component_pin_numbers": {**observed.component_pin_numbers, "J1": ("1", "2")},
            "nets": {
                **observed.nets,
                "VINPUT": ("C1.1", "R1.1", "J1.1"),
                "GND": ("C1.2", "R1.2", "J1.2"),
            },
        }
    )


@pytest.mark.parametrize("fault", ["dnp", "open", "wrong-net", "ambiguous"])
def test_injection_source_must_match_native_node(fault: str) -> None:
    observed = source_observation()
    spec = requirement()
    entry = spec.requirements[0].model_copy(update={"discharge_time": source_envelope()})

    def checks(native: NetlistContract):
        return component_voltage_rating_checks(
            spec.model_copy(update={"requirements": (entry,)}), native
        )

    assert next(c for c in checks(observed) if c.id.endswith("/discharge-path")).status == "PASS"
    updates = {
        "dnp": {"dnp_components": ("J1",)},
        "open": {"unconnected_nets": {"open": ("J1.1",)}},
        "wrong-net": {
            "nets": {"VINPUT": ("C1.1", "R1.1"), "GND": ("C1.2", "R1.2", "J1.1", "J1.2")}
        },
        "ambiguous": {"nets": {**observed.nets, "OTHER": ("J1.1",)}},
    }
    rows = checks(observed.model_copy(update=updates[fault]))
    assert next(c for c in rows if c.id.endswith("/discharge-path")).status == "FAIL"
    assert (
        next(c for c in rows if c.id.endswith("/discharge-injected-peak-power")).status
        == "NOT_APPLICABLE"
    )


def test_source_requires_mapped_resistor() -> None:
    with pytest.raises(ValidationError, match="mapped discharge resistor"):
        CapacitorDischargeTime.model_validate(
            {**source_envelope().model_dump(), "resistor": None, "injected_stress": None}
        )
