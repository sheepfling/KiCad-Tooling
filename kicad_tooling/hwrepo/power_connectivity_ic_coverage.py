"""Source-bound coverage of mapped IC supply pins in power requirements."""

from __future__ import annotations

from .component_references import is_integrated_circuit_reference
from .component_supply_range_models import ComponentSupplyVoltageRangeMap
from .electrical_report_models import BoundElectricalInputs, ElectricalCheck
from .netlist_contract_models import NetlistContract
from .power_connectivity_models import PowerConnectivityAnalysis
from .project_models import ProjectConfig

_CHECK_ID = "power-connectivity/component-supply-coverage"


def source_bound_power_connectivity_ic_supply_coverage_check(
    config: ProjectConfig,
    requirement: PowerConnectivityAnalysis,
    observed: NetlistContract,
    bound_inputs: BoundElectricalInputs,
) -> ElectricalCheck:
    """Evaluate the project-authored IC supply map against current source inputs."""
    if requirement.component_supply_pin_coverage == "off":
        return power_connectivity_ic_supply_coverage_check(requirement, observed, None)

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
                "or ambiguous; IC supply coverage is not source-bound."
            ),
        )

    policy = config.design_lint
    supply_map = None if policy is None else policy.component_supply_voltage_range_map
    return power_connectivity_ic_supply_coverage_check(requirement, observed, supply_map)


def power_connectivity_ic_supply_coverage_check(
    requirement: PowerConnectivityAnalysis,
    observed: NetlistContract,
    supply_map: ComponentSupplyVoltageRangeMap | None,
) -> ElectricalCheck:
    """Require every fitted U/IC ``power_in`` pin to be mapped or explicitly open."""
    if requirement.component_supply_pin_coverage == "off":
        return ElectricalCheck(
            id=_CHECK_ID,
            status="NOT_APPLICABLE",
            detail="IC supply-pin coverage was not requested by the power-connectivity contract.",
        )
    if supply_map is None:
        return ElectricalCheck(
            id=_CHECK_ID,
            status="NOT_CONFIGURED",
            detail=(
                "IC supply-pin coverage requires the project-authored "
                "component_supply_voltage_range_map."
            ),
        )

    components = {key.casefold(): (key, value) for key, value in observed.components.items()}
    symbols = {key.casefold(): value for key, value in observed.component_symbols.items()}
    dnp = {item.casefold() for item in observed.dnp_components}
    inventories = {key.casefold(): value for key, value in observed.component_pin_numbers.items()}
    functions = {key.casefold(): (key, value) for key, value in observed.pin_functions.items()}
    electrical_types = {
        key.casefold(): (key, value.casefold())
        for key, value in observed.pin_electrical_types.items()
    }
    pin_nets: dict[str, list[str]] = {}
    for net, pins in observed.nets.items():
        for pin in pins:
            pin_nets.setdefault(pin.casefold(), []).append(net)

    mapped = {item.pin.casefold(): item for item in supply_map.requirements}
    open_reasons = {
        pin.casefold(): (pin, reason)
        for pin, reason in requirement.unconnected_component_supply_pin_reasons.items()
    }
    issues: list[str] = []
    connected_supply_pins: dict[str, str] = {}
    discovered_open_pins: set[str] = set()

    ic_references = {
        reference
        for reference, _component in observed.components.items()
        if is_integrated_circuit_reference(reference) and reference.casefold() not in dnp
    }
    for reference in sorted(ic_references, key=lambda item: (item.casefold(), item)):
        key = reference.casefold()
        inventory = inventories.get(key)
        if not inventory:
            issues.append(f"{reference} has no complete native pin-number inventory")
            continue
        numbers = {number.casefold() for number in inventory}
        typed_for_component = {
            pin: value for pin, value in electrical_types.items() if pin.rpartition(".")[0] == key
        }
        outside_inventory = sorted(
            pin
            for pin, _value in typed_for_component.values()
            if pin.rsplit(".", 1)[1].casefold() not in numbers
        )
        if outside_inventory:
            issues.append(f"{reference} has typed pins outside its inventory: {outside_inventory}")
        missing_types = sorted(
            f"{reference}.{number}"
            for number in inventory
            if f"{reference}.{number}".casefold() not in electrical_types
        )
        if missing_types:
            issues.append(f"{reference} has pins without native electrical types: {missing_types}")

        supply_pins = tuple(
            pin for pin, pin_type in typed_for_component.values() if pin_type == "power_in"
        )
        for pin in sorted(supply_pins, key=lambda item: (item.casefold(), item)):
            pin_key = pin.casefold()
            if pin_key in open_reasons:
                if pin_key in mapped:
                    issues.append(f"{pin} is both mapped and given an unconnected reason")
                if pin_nets.get(pin_key):
                    issues.append(f"{pin} has an unconnected reason but is assigned to a net")
                discovered_open_pins.add(pin_key)
                continue

            range_requirement = mapped.get(pin_key)
            if range_requirement is None:
                issues.append(f"{pin} is absent from the component supply range map")
                continue
            component = components.get(key)
            if component is None:
                issues.append(f"{reference} is absent from the native component inventory")
                continue
            _actual_reference, actual_component = component
            identity_matches = (
                symbols.get(key) == range_requirement.expected_symbol
                and actual_component.footprint == range_requirement.expected_footprint
                and actual_component.part_id == range_requirement.expected_part_id
            )
            if not identity_matches:
                issues.append(f"{pin} has stale native component identity")
            pin_number = pin.rsplit(".", 1)[1].casefold()
            if pin_number not in numbers:
                issues.append(f"{pin} is absent from the native pin inventory")
            actual_function = functions.get(pin_key)
            if (
                actual_function is None
                or actual_function[1].casefold()
                != range_requirement.expected_pin_function.casefold()
            ):
                issues.append(f"{pin} has stale or missing native pin-function evidence")
            if electrical_types.get(pin_key, ("", ""))[1] != "power_in":
                issues.append(f"{pin} is not a native power_in pin")
            nets = tuple(sorted(pin_nets.get(pin_key, ())))
            if len(nets) != 1:
                issues.append(f"{pin} does not have one unique current net assignment")
            connected_supply_pins[pin_key] = pin

    for pin_key, (pin, _reason) in open_reasons.items():
        if pin_key not in discovered_open_pins:
            issues.append(
                f"Unconnected-pin reason is stale or does not name an IC power_in pin: {pin}"
            )

    for pin_key, range_requirement in mapped.items():
        reference = range_requirement.reference.casefold()
        if reference in dnp:
            continue
        if pin_key not in electrical_types:
            issues.append(
                f"Mapped supply pin {range_requirement.pin} has no native electrical type"
            )
        elif electrical_types[pin_key][1] != "power_in":
            issues.append(f"Mapped supply pin {range_requirement.pin} is not a native power_in pin")

    declared = {
        pin.casefold()
        for rail in requirement.rails
        for group in rail.source_groups
        for endpoint in group.endpoints
        for pin in endpoint.pins
    }
    declared.update(
        pin.casefold()
        for rail in requirement.rails
        for load in rail.loads
        for endpoint in load.endpoints
        for pin in endpoint.pins
    )
    missing = sorted(
        (pin for key, pin in connected_supply_pins.items() if key not in declared),
        key=lambda item: (item.casefold(), item),
    )
    open_in_contract = sorted(
        (open_reasons[key][0] for key in discovered_open_pins if key in declared),
        key=lambda item: (item.casefold(), item),
    )
    if missing or open_in_contract:
        issues.append(
            f"power endpoint map omits connected supply pins {missing} or includes explicitly open pins {open_in_contract}"
        )

    if issues:
        return ElectricalCheck(
            id=_CHECK_ID,
            status="NOT_CONFIGURED",
            detail=(
                "IC power endpoint coverage is incomplete or stale: "
                f"{sorted(set(issues), key=lambda item: (item.casefold(), item))}. "
                "Resolve coverage against the project-authored range map; this result is not an inferred electrical defect."
            ),
        )

    return ElectricalCheck(
        id=_CHECK_ID,
        status="PASS",
        detail=(
            f"The power contract covers all {len(connected_supply_pins)} source-matched "
            "fitted IC power_in pins; "
            f"{len(discovered_open_pins)} unconnected power_in pins have explicit reasons."
        ),
    )
