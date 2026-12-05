"""Synthetic IC supply maps and endpoints for electrical coverage regressions."""

from __future__ import annotations

from kicad_tooling.hwrepo.component_supply_range_models import (
    ComponentSupplyVoltageRangeMap,
    ComponentSupplyVoltageRangeRequirement,
)
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.power_connectivity_models import (
    PowerConnectivityAnalysis,
    PowerPinEndpointRequirement,
)
from tests.electrical_power_connectivity_support import (
    power_connectivity_netlist,
    power_connectivity_requirement,
)


def ic_supply_netlist() -> NetlistContract:
    """Return native-like input and output pin inventories for two fitted ICs."""
    observed = power_connectivity_netlist()
    nets = {
        net: tuple(sorted((*pins, "U40.2", "U41.2"))) if net == "VIN_IN" else pins
        for net, pins in observed.nets.items()
    }
    return observed.model_copy(
        update={
            "components": {
                **observed.components,
                "U40": ComponentContract(
                    value="Synthetic regulator",
                    footprint="Package_SO:SOIC-8",
                    part_id="SYNTHETIC-REGULATOR",
                ),
                "U41": ComponentContract(
                    value="Synthetic monitor",
                    footprint="Package_SOT:SOT-23-5",
                    part_id="SYNTHETIC-MONITOR",
                ),
            },
            "nets": nets,
            "pin_functions": {
                "U40.1": "VIN",
                "U40.2": "VOUT",
                "U41.1": "VIN",
                "U41.2": "VOUT",
            },
            "pin_electrical_types": {
                "U40.1": "power_in",
                "U40.2": "power_out",
                "U41.1": "power_in",
                "U41.2": "power_out",
            },
            "component_pin_numbers": {
                **observed.component_pin_numbers,
                "U40": ("1", "2"),
                "U41": ("1", "2"),
            },
        }
    )


def ic_supply_range_map(*, include_monitor: bool = True) -> ComponentSupplyVoltageRangeMap:
    """Return the authored synthetic supply-range map for the fitted IC pins."""
    requirements = [
        ComponentSupplyVoltageRangeRequirement(
            id="regulator-input",
            reference="U40",
            expected_symbol="Synthetic:PowerRegulator",
            expected_footprint="Package_SO:SOIC-8",
            expected_part_id="SYNTHETIC-REGULATOR",
            pin="U40.1",
            expected_pin_function="VIN",
            minimum_voltage_v=1.0,
            maximum_voltage_v=24.0,
            range_source="Synthetic fixture only",
            range_conditions="Synthetic fixture only; not a device rating",
        )
    ]
    if include_monitor:
        requirements.append(
            ComponentSupplyVoltageRangeRequirement(
                id="monitor-input",
                reference="U41",
                expected_symbol="Synthetic:VoltageMonitor",
                expected_footprint="Package_SOT:SOT-23-5",
                expected_part_id="SYNTHETIC-MONITOR",
                pin="U41.1",
                expected_pin_function="VIN",
                minimum_voltage_v=1.0,
                maximum_voltage_v=24.0,
                range_source="Synthetic fixture only",
                range_conditions="Synthetic fixture only; not a device rating",
            )
        )
    return ComponentSupplyVoltageRangeMap(
        basis="Synthetic source/load coverage fixture only",
        requirements=tuple(requirements),
    )


def ic_supply_connectivity_requirement(
    *, omit_component: str | None = None
) -> PowerConnectivityAnalysis:
    """Return the connector power requirement, optionally omitting one IC load."""
    requirement = power_connectivity_requirement()
    rail = requirement.rails[0]
    source_group = rail.source_groups[0]
    output_endpoints = tuple(
        PowerPinEndpointRequirement(
            id=pin,
            reference=reference,
            symbol=symbol,
            footprint=footprint,
            pins=(pin,),
        )
        for pin, reference, symbol, footprint in (
            ("U40.2", "U40", "Synthetic:PowerRegulator", "Package_SO:SOIC-8"),
            ("U41.2", "U41", "Synthetic:VoltageMonitor", "Package_SOT:SOT-23-5"),
        )
    )
    requirement = requirement.model_copy(
        update={
            "component_supply_pin_coverage": "required",
            "rails": (
                rail.model_copy(
                    update={
                        "source_groups": (
                            source_group.model_copy(
                                update={"endpoints": (*source_group.endpoints, *output_endpoints)}
                            ),
                        )
                    }
                ),
            ),
        }
    )
    if omit_component is None:
        return requirement
    rail = requirement.rails[0]
    load = rail.loads[0]
    return requirement.model_copy(
        update={
            "rails": (
                rail.model_copy(
                    update={
                        "loads": (
                            load.model_copy(
                                update={
                                    "endpoints": tuple(
                                        endpoint
                                        for endpoint in load.endpoints
                                        if endpoint.reference.casefold()
                                        != omit_component.casefold()
                                    )
                                }
                            ),
                        )
                    }
                ),
            )
        }
    )


def ic_power_output_connectivity_requirement(
    *,
    omit_source_pin: str | None = None,
    non_source_reasons: dict[str, str] | None = None,
) -> PowerConnectivityAnalysis:
    """Require fitted IC power outputs to be sourced or explicitly dispositioned."""
    requirement = ic_supply_connectivity_requirement()
    rail = requirement.rails[0]
    group = rail.source_groups[0]
    source_endpoints = tuple(
        endpoint
        for endpoint in group.endpoints
        if not any(pin.casefold() == (omit_source_pin or "").casefold() for pin in endpoint.pins)
    )
    rail = rail.model_copy(
        update={"source_groups": (group.model_copy(update={"endpoints": source_endpoints}),)}
    )
    return requirement.model_copy(
        update={
            "component_supply_pin_coverage": "off",
            "component_power_output_coverage": "required",
            "non_source_component_power_output_reasons": non_source_reasons or {},
            "rails": (rail,),
        }
    )


def ic_power_input_connectivity_requirement(
    *,
    omit_input_pin: str | None = None,
    unconnected_reasons: dict[str, str] | None = None,
) -> PowerConnectivityAnalysis:
    """Require every fitted IC power input to be mapped or explicitly open."""
    requirement = ic_supply_connectivity_requirement()
    rail = requirement.rails[0]
    load = rail.loads[0]
    if omit_input_pin is not None:
        load = load.model_copy(
            update={
                "endpoints": tuple(
                    endpoint
                    for endpoint in load.endpoints
                    if all(pin.casefold() != omit_input_pin.casefold() for pin in endpoint.pins)
                )
            }
        )
        rail = rail.model_copy(update={"loads": (load,)})
    return requirement.model_copy(
        update={
            "component_supply_pin_coverage": "off",
            "component_power_input_coverage": "required",
            "unconnected_component_supply_pin_reasons": unconnected_reasons or {},
            "rails": (rail,),
        }
    )
