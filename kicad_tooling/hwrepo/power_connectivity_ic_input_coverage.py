"""Source-bound coverage of fitted IC power inputs in power requirements."""

from __future__ import annotations

from .electrical_report_models import BoundElectricalInputs, ElectricalCheck
from .netlist_contract_models import NetlistContract
from .power_connectivity_ic_inventory import fitted_integrated_circuit_pin_inventories
from .power_connectivity_models import PowerConnectivityAnalysis

_CHECK_ID = "power-connectivity/component-power-input-coverage"


def source_bound_power_connectivity_ic_input_coverage_check(
    requirement: PowerConnectivityAnalysis,
    observed: NetlistContract,
    bound_inputs: BoundElectricalInputs,
) -> ElectricalCheck:
    """Evaluate IC input coverage only when project requirements are source-bound."""
    if requirement.component_power_input_coverage == "off":
        return power_connectivity_ic_input_coverage_check(requirement, observed)

    role_counts = {
        role: sum(role in item.roles for item in bound_inputs.entries)
        for role in ("project-manifest", "project-checks", "electrical-requirements")
    }
    if any(count != 1 for count in role_counts.values()):
        return ElectricalCheck(
            id=_CHECK_ID,
            status="NOT_RUN",
            detail=(
                "The project manifest, checks, or electrical requirements binding is absent "
                "or ambiguous; IC power-input coverage is not source-bound."
            ),
        )
    return power_connectivity_ic_input_coverage_check(requirement, observed)


def power_connectivity_ic_input_coverage_check(
    requirement: PowerConnectivityAnalysis,
    observed: NetlistContract,
) -> ElectricalCheck:
    """Require fitted U/IC ``power_in`` pins to be mapped or explicitly open."""
    if requirement.component_power_input_coverage == "off":
        return ElectricalCheck(
            id=_CHECK_ID,
            status="NOT_APPLICABLE",
            detail="IC power-input coverage was not requested by the power-connectivity contract.",
        )

    source_pins = {
        pin.casefold()
        for rail in requirement.rails
        for group in rail.source_groups
        for endpoint in group.endpoints
        for pin in endpoint.pins
    }
    load_pins = {
        pin.casefold()
        for rail in requirement.rails
        for load in rail.loads
        for endpoint in load.endpoints
        for pin in endpoint.pins
    }
    open_reasons = {
        pin.casefold(): (pin, reason)
        for pin, reason in requirement.unconnected_component_supply_pin_reasons.items()
    }
    pin_nets: dict[str, list[str]] = {}
    for net, pins in observed.nets.items():
        for pin in pins:
            pin_nets.setdefault(pin.casefold(), []).append(net)

    issues: list[str] = []
    connected: set[str] = set()
    open_pins: set[str] = set()
    for inventory in fitted_integrated_circuit_pin_inventories(observed):
        issues.extend(inventory.issues)
        for pin, electrical_type in inventory.typed_pins:
            if electrical_type != "power_in":
                continue
            key = pin.casefold()
            nets = tuple(sorted(pin_nets.get(key, ()), key=lambda item: (item.casefold(), item)))
            reason = open_reasons.get(key)
            if nets:
                connected.add(key)
                if len(nets) != 1:
                    issues.append(f"{pin} has multiple current net assignments: {nets}")
                if key in source_pins:
                    issues.append(f"Native power_in pin {pin} is declared as a source endpoint")
                elif key not in load_pins:
                    issues.append(
                        f"Connected power input {pin} is absent from power load endpoints"
                    )
                if key in load_pins and reason is not None:
                    issues.append(
                        f"{pin} is both in the power endpoint map and given an open reason"
                    )
                if reason is not None:
                    issues.append(f"{pin} has an open reason but is assigned to a net")
            else:
                open_pins.add(key)
                if reason is None:
                    issues.append(f"Open power input {pin} has no project-authored reason")
                if key in load_pins or key in source_pins:
                    issues.append(f"Open power input {pin} appears in the power endpoint map")

    for key, (pin, _reason) in open_reasons.items():
        if key not in open_pins:
            issues.append(
                f"Unconnected-pin reason is stale or does not name an open IC power_in pin: {pin}"
            )

    if issues:
        return ElectricalCheck(
            id=_CHECK_ID,
            status="NOT_CONFIGURED",
            detail=(
                "IC power-input endpoint coverage is incomplete or stale: "
                f"{sorted(set(issues), key=lambda item: (item.casefold(), item))}. "
                "Resolve coverage from current native pin assignments and project-authored power requirements; "
                "this result is not an inferred electrical defect."
            ),
        )

    return ElectricalCheck(
        id=_CHECK_ID,
        status="PASS",
        detail=(
            f"The power contract accounts for all {len(connected) + len(open_pins)} fitted IC "
            f"power_in pins: {len(connected)} connected endpoints and "
            f"{len(open_pins)} explicit open-pin reasons."
        ),
    )
