"""Source-bound coverage of fitted IC power outputs in authored source groups."""

from __future__ import annotations

from .electrical_report_models import BoundElectricalInputs, ElectricalCheck
from .netlist_contract_models import NetlistContract
from .power_connectivity_ic_inventory import fitted_integrated_circuit_pin_inventories
from .power_connectivity_models import PowerConnectivityAnalysis

_CHECK_ID = "power-connectivity/component-power-output-coverage"


def source_bound_power_connectivity_ic_output_coverage_check(
    requirement: PowerConnectivityAnalysis,
    observed: NetlistContract,
    bound_inputs: BoundElectricalInputs,
) -> ElectricalCheck:
    """Evaluate IC output coverage only when its project inputs are source-bound."""
    if requirement.component_power_output_coverage == "off":
        return power_connectivity_ic_output_coverage_check(requirement, observed)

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
                "or ambiguous; IC power-output coverage is not source-bound."
            ),
        )
    return power_connectivity_ic_output_coverage_check(requirement, observed)


def power_connectivity_ic_output_coverage_check(
    requirement: PowerConnectivityAnalysis,
    observed: NetlistContract,
) -> ElectricalCheck:
    """Require each fitted U/IC ``power_out`` pin to be sourced or dispositioned."""
    if requirement.component_power_output_coverage == "off":
        return ElectricalCheck(
            id=_CHECK_ID,
            status="NOT_APPLICABLE",
            detail="IC power-output coverage was not requested by the power-connectivity contract.",
        )

    source_pins = {
        pin.casefold()
        for rail in requirement.rails
        for group in rail.source_groups
        for endpoint in group.endpoints
        for pin in endpoint.pins
    }
    reasons = {
        pin.casefold(): (pin, reason)
        for pin, reason in requirement.non_source_component_power_output_reasons.items()
    }
    connected_nets: dict[str, list[str]] = {}
    for net, pins in observed.nets.items():
        for pin in pins:
            connected_nets.setdefault(pin.casefold(), []).append(net)

    issues: list[str] = []
    discovered: set[str] = set()
    sourced: set[str] = set()
    dispositioned: set[str] = set()
    for inventory in fitted_integrated_circuit_pin_inventories(observed):
        issues.extend(inventory.issues)
        for pin, electrical_type in inventory.typed_pins:
            if electrical_type != "power_out":
                continue
            key = pin.casefold()
            discovered.add(key)
            reason = reasons.get(key)
            if key in source_pins:
                if reason is not None:
                    issues.append(f"{pin} is both a source endpoint and given a non-source reason")
                if len(connected_nets.get(key, ())) != 1:
                    issues.append(f"{pin} source endpoint does not have one unique current net")
                sourced.add(key)
            elif reason is not None:
                dispositioned.add(key)
            else:
                issues.append(
                    f"{pin} is absent from power source groups and has no non-source reason"
                )

    for key, (pin, _reason) in reasons.items():
        if key not in discovered:
            issues.append(
                f"Non-source reason is stale or does not name a fitted IC power_out pin: {pin}"
            )

    if issues:
        return ElectricalCheck(
            id=_CHECK_ID,
            status="NOT_CONFIGURED",
            detail=(
                "IC power-output source coverage is incomplete or stale: "
                f"{sorted(set(issues), key=lambda item: (item.casefold(), item))}. "
                "Resolve each native power_out pin in the project-authored source map; "
                "this result is not an inferred electrical defect."
            ),
        )

    return ElectricalCheck(
        id=_CHECK_ID,
        status="PASS",
        detail=(
            f"The power contract accounts for all {len(sourced) + len(dispositioned)} fitted IC "
            f"power_out pins: {len(sourced)} source endpoints and "
            f"{len(dispositioned)} explicit non-source dispositions."
        ),
    )
