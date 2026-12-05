"""Synthetic coverage tests for mapped IC power pins in the power contract."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.component_supply_range_models import (
    ComponentSupplyVoltageRangeMap,
)
from kicad_tooling.hwrepo.power_connectivity_ic_coverage import (
    power_connectivity_ic_supply_coverage_check,
)
from kicad_tooling.hwrepo.power_connectivity_models import (
    PowerConnectivityAnalysis,
    PowerConnectivityRailRequirement,
    PowerLoadConnectivityRequirement,
    PowerPinEndpointRequirement,
    PowerSourceGroupRequirement,
)
from tests.design_lint_fixtures.component_supply_voltage_ranges import (
    SUPPLY_FOOTPRINT,
    SUPPLY_SYMBOL,
    supply_range_map,
    supply_range_map_coverage_netlist,
    supply_range_requirement,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def complete_supply_map() -> ComponentSupplyVoltageRangeMap:
    """Map every fitted power-input pin in the two-IC synthetic netlist."""
    return supply_range_map(
        supply_range_requirement(),
        supply_range_requirement(
            id="u1-ground-input",
            pin="U1.2",
            expected_pin_function="GND",
            minimum_voltage_v=0.0,
            maximum_voltage_v=0.0,
        ),
        supply_range_requirement(
            id="u3-input",
            reference="U3",
            pin="U3.1",
            expected_pin_function="VIN",
            expected_part_id="SYNTHETIC-UNCOVERED-SUPPLY-IC",
        ),
        supply_range_requirement(
            id="u3-ground-input",
            reference="U3",
            pin="U3.2",
            expected_pin_function="VDD",
            expected_part_id="SYNTHETIC-UNCOVERED-SUPPLY-IC",
            minimum_voltage_v=0.0,
            maximum_voltage_v=0.0,
        ),
    )


def connectivity_requirement(
    *, declared_pins: tuple[str, ...] | None = None
) -> PowerConnectivityAnalysis:
    """Build an explicit source/load contract for a chosen synthetic pin set."""
    pins = declared_pins or ("U1.1", "U1.2", "U3.1", "U3.2")
    source_pins = tuple(pin for pin in pins if pin.endswith(".1"))
    load_pins = tuple(pin for pin in pins if pin.endswith(".2"))

    def endpoint(pin: str) -> PowerPinEndpointRequirement:
        reference = pin.rsplit(".", 1)[0]
        return PowerPinEndpointRequirement(
            id=pin,
            reference=reference,
            symbol=SUPPLY_SYMBOL,
            footprint=SUPPLY_FOOTPRINT,
            pins=(pin,),
        )

    return PowerConnectivityAnalysis(
        basis="Synthetic reviewed IC power membership",
        component_supply_pin_coverage="required",
        rails=(
            PowerConnectivityRailRequirement(
                id="synthetic-rail",
                basis="Synthetic supply rail",
                net="3V3",
                source_groups=(
                    PowerSourceGroupRequirement(
                        id="synthetic-sources",
                        basis="Synthetic source membership",
                        selection="all",
                        endpoints=tuple(endpoint(pin) for pin in source_pins),
                    ),
                ),
                loads=(
                    PowerLoadConnectivityRequirement(
                        id="synthetic-loads",
                        basis="Synthetic load membership",
                        endpoints=tuple(endpoint(pin) for pin in load_pins),
                    ),
                ),
            ),
        ),
    )


def test_coverage_is_opt_in_and_requires_the_authored_supply_map() -> None:
    observed = supply_range_map_coverage_netlist()
    off = connectivity_requirement().model_copy(update={"component_supply_pin_coverage": "off"})

    assert (
        power_connectivity_ic_supply_coverage_check(off, observed, None).status == "NOT_APPLICABLE"
    )
    missing = power_connectivity_ic_supply_coverage_check(
        connectivity_requirement(), observed, None
    )
    assert missing.status == "NOT_CONFIGURED"
    assert "component_supply_voltage_range_map" in missing.detail


def test_complete_mapped_ic_supply_inventory_is_quiet() -> None:
    result = power_connectivity_ic_supply_coverage_check(
        connectivity_requirement(),
        supply_range_map_coverage_netlist(),
        complete_supply_map(),
    )

    assert result.status == "PASS", result.detail
    assert "all 4 source-matched" in result.detail


def test_omitted_component_supply_endpoint_blocks_coverage() -> None:
    result = power_connectivity_ic_supply_coverage_check(
        connectivity_requirement(declared_pins=("U1.1", "U1.2", "U3.1")),
        supply_range_map_coverage_netlist(),
        complete_supply_map(),
    )

    assert result.status == "NOT_CONFIGURED"
    assert "U3.2" in result.detail
    assert "not an inferred electrical defect" in result.detail


def test_unmapped_native_power_input_pin_is_not_hidden_by_partial_range_map() -> None:
    result = power_connectivity_ic_supply_coverage_check(
        connectivity_requirement(),
        supply_range_map_coverage_netlist(),
        supply_range_map(supply_range_requirement()),
    )

    assert result.status == "NOT_CONFIGURED"
    assert "U1.2" in result.detail
    assert "U3.1" in result.detail


def test_explicit_open_supply_pin_reason_covers_only_a_currently_open_pin() -> None:
    observed = supply_range_map_coverage_netlist().model_copy(
        update={
            "nets": {
                net: tuple(pin for pin in pins if pin != "U3.2")
                for net, pins in supply_range_map_coverage_netlist().nets.items()
                if tuple(pin for pin in pins if pin != "U3.2")
            }
        }
    )
    requirement = connectivity_requirement(declared_pins=("U1.1", "U1.2", "U3.1")).model_copy(
        update={"unconnected_component_supply_pin_reasons": {"U3.2": "Synthetic reserved pin"}}
    )
    partial_map = supply_range_map(
        *(item for item in complete_supply_map().requirements if item.pin != "U3.2")
    )

    result = power_connectivity_ic_supply_coverage_check(requirement, observed, partial_map)

    assert result.status == "PASS", result.detail
    assert "1 unconnected power_in pins have explicit reasons" in result.detail


def test_connected_pin_cannot_be_exempted_as_intentionally_open() -> None:
    requirement = connectivity_requirement().model_copy(
        update={"unconnected_component_supply_pin_reasons": {"U3.2": "Synthetic reserved pin"}}
    )
    result = power_connectivity_ic_supply_coverage_check(
        requirement,
        supply_range_map_coverage_netlist(),
        complete_supply_map(),
    )

    assert result.status == "NOT_CONFIGURED"
    assert "has an unconnected reason but is assigned to a net" in result.detail


def test_stale_pin_map_identity_keeps_coverage_incomplete() -> None:
    stale = complete_supply_map().model_copy(
        update={
            "requirements": (
                complete_supply_map()
                .requirements[0]
                .model_copy(update={"expected_part_id": "SYNTHETIC-STALE-PART"}),
                *complete_supply_map().requirements[1:],
            )
        }
    )
    result = power_connectivity_ic_supply_coverage_check(
        connectivity_requirement(), supply_range_map_coverage_netlist(), stale
    )

    assert result.status == "NOT_CONFIGURED"
    assert "U1.1 has stale native component identity" in result.detail


def test_unknown_native_pin_type_does_not_claim_complete_coverage() -> None:
    observed = supply_range_map_coverage_netlist().model_copy(
        update={
            "pin_electrical_types": {
                key: value
                for key, value in supply_range_map_coverage_netlist().pin_electrical_types.items()
                if key != "U3.2"
            }
        }
    )
    result = power_connectivity_ic_supply_coverage_check(
        connectivity_requirement(), observed, complete_supply_map()
    )

    assert result.status == "NOT_CONFIGURED"
    assert "U3.2" in result.detail
    assert "without native electrical types" in result.detail
