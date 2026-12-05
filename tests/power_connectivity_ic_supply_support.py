"""Synthetic IC supply maps and endpoints for electrical coverage regressions."""

from __future__ import annotations

from kicad_tooling.hwrepo.component_supply_range_models import (
    ComponentSupplyVoltageRangeMap,
    ComponentSupplyVoltageRangeRequirement,
)
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.power_connectivity_models import PowerConnectivityAnalysis
from tests.electrical_power_connectivity_support import (
    power_connectivity_netlist,
    power_connectivity_requirement,
)


def ic_supply_netlist() -> NetlistContract:
    """Return a complete synthetic power-input inventory for two fitted ICs."""
    observed = power_connectivity_netlist()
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
            "pin_functions": {"U40.1": "VIN", "U41.1": "VIN"},
            "pin_electrical_types": {"U40.1": "power_in", "U41.1": "power_in"},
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
    requirement = power_connectivity_requirement().model_copy(
        update={"component_supply_pin_coverage": "required"}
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
