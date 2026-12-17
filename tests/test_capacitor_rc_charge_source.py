"""Synthetic source anchoring for a mapped capacitor charging path."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract
from kicad_tooling.hwrepo.power_path_models import PowerPathEndpointRequirement
from tests.test_capacitor_rc_charge import charge_envelope
from tests.test_capacitor_rc_charge_path import charge_path_netlist, charge_resistor
from tests.test_component_voltage_ratings import requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def source_endpoint():
    return PowerPathEndpointRequirement(
        reference="J1",
        pin="J1.1",
        symbol="Connector_Generic:Conn_01x02",
        footprint="Connector:Test",
        net="SOURCE",
    )


def source_netlist():
    observed = charge_path_netlist()
    return observed.model_copy(
        update={
            "components": {
                **observed.components,
                "J1": ComponentContract(value="Input", footprint="Connector:Test"),
            },
            "component_symbols": {
                **observed.component_symbols,
                "J1": "Connector_Generic:Conn_01x02",
            },
            "component_pin_numbers": {**observed.component_pin_numbers, "J1": ("1", "2")},
            "nets": {**observed.nets, "SOURCE": ("R1.1", "J1.1"), "GND": ("C1.2", "J1.2")},
        }
    )


def source_checks(observed):
    spec = requirement()
    charge = charge_envelope().model_copy(
        update={"resistor": charge_resistor(), "source_endpoint": source_endpoint()}
    )
    entry = spec.requirements[0].model_copy(update={"rc_charge": charge})
    return component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), observed
    )


def test_source_endpoint_is_required_when_declared():
    observed = source_netlist()
    assert (
        next(c for c in source_checks(observed) if c.id.endswith("/rc-charge-path")).status
        == "PASS"
    )
    for change in (
        {"dnp_components": ("J1",)},
        {"nets": {**observed.nets, "SOURCE": ("R1.1",)}},
        {"component_symbols": {**observed.component_symbols, "J1": "Device:R"}},
        {"component_pin_numbers": {**observed.component_pin_numbers, "J1": ("2",)}},
        {"nets": {**observed.nets, "OTHER": ("J1.1",)}},
    ):
        checks = source_checks(observed.model_copy(update=change))
        assert next(c for c in checks if c.id.endswith("/rc-charge-path")).status == "FAIL"
        assert (
            next(c for c in checks if c.id.endswith("/rc-charge-time")).status == "NOT_APPLICABLE"
        )


def test_source_endpoint_must_meet_mapped_path():
    charge = charge_envelope()
    for change in (
        {"source_endpoint": source_endpoint().model_dump()},
        {
            "resistor": charge_resistor().model_dump(),
            "source_endpoint": {
                **source_endpoint().model_dump(),
                "net": "OTHER",
            },
        },
    ):
        with pytest.raises(ValidationError):
            type(charge).model_validate({**charge.model_dump(), **change})
