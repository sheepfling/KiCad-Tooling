"""Check explicit PCB return mappings against native schematic assignments."""

from __future__ import annotations

from .casefold_mapping_lookup import casefolded_unique_index
from .electrical_report_models import ElectricalCheck
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    ambiguous_native_pin_spellings,
    native_open_pins,
    netlist_pin_inventory_contains,
    netlist_pin_net_assignments,
    netlist_pin_net_index,
)
from .pcb_return_path_models import PcbReturnEndpointRequirement, PcbReturnPathsAnalysis
from .pcb_return_schematic_identity import (
    return_bond_schematic_identity_check,
    return_schematic_identity_check,
)


def requires_return_schematic(spec: PcbReturnPathsAnalysis) -> bool:
    """Only explicitly mapped endpoints require a schematic capture."""
    return any(
        any(endpoint.schematic_pin for endpoint in domain.endpoints)
        or any(bond.schematic_nets for bond in domain.bonds)
        for domain in spec.domains
    )


def pcb_return_schematic_checks(
    spec: PcbReturnPathsAnalysis, observed: NetlistContract | None
) -> tuple[ElectricalCheck, ...]:
    """Compare mapped pins with fitted, unambiguous native net assignments."""
    if not requires_return_schematic(spec):
        return ()
    if observed is None:
        return (
            ElectricalCheck(
                id="pcb-return-paths/schematic",
                status="NOT_RUN",
                detail="No current source-bound schematic netlist for mapped return endpoints.",
            ),
        )
    components = casefolded_unique_index(observed.components)
    dnp = {ref.casefold() for ref in observed.dnp_components}
    assignments = netlist_pin_net_index(observed)
    occurrences = netlist_pin_net_assignments(observed)
    types = casefolded_unique_index(observed.pin_electrical_types)
    complete = {reference.casefold() for reference in observed.complete_symbol_inventories}
    open_pins = native_open_pins(observed)
    ambiguous = ambiguous_native_pin_spellings(observed)
    checks: list[ElectricalCheck] = []
    for domain in spec.domains:
        bond_identity_ok: dict[str, bool] = {}
        for bond in domain.bonds:
            bond_identity = return_bond_schematic_identity_check(bond, observed, domain.id)
            if bond_identity is not None:
                checks.append(bond_identity)
                bond_identity_ok[bond.reference.casefold()] = bond_identity.status == "PASS"
        bond_endpoints = tuple(
            PcbReturnEndpointRequirement(
                pad=pin, schematic_pin=pin, net=net, footprint=bond.footprint
            )
            for bond in domain.bonds
            for pin, net in bond.schematic_nets.items()
        )
        for endpoint in (*domain.endpoints, *bond_endpoints):
            pin = endpoint.schematic_pin
            if pin is None:
                continue
            identity = return_schematic_identity_check(endpoint, observed, domain.id)
            if identity is not None:
                checks.append(identity)
            is_bond = endpoint in bond_endpoints
            stage = "bond-schematic" if is_bond else "schematic"
            reference = pin.rsplit(".", 1)[0].casefold()
            key = pin.casefold()
            nets = assignments.get(key, frozenset())
            inventory = netlist_pin_inventory_contains(observed, pin)
            component = components.get(reference)
            footprint = component.footprint if component is not None else None
            footprint_matches = footprint == endpoint.footprint and reference not in dnp
            checks.append(
                ElectricalCheck(
                    id=f"pcb-return-paths/{domain.id}/{stage}-footprint/{endpoint.pad}",
                    status="PASS" if footprint_matches else "FAIL",
                    detail=(
                        f"{pin} uses the reviewed footprint {endpoint.footprint}."
                        if footprint_matches
                        else f"{pin} does not establish a fitted schematic footprint "
                        f"{endpoint.footprint}; native footprint={footprint}, dnp={reference in dnp}."
                    ),
                )
            )
            incomplete = reference in components and reference not in complete
            contradictory = (
                reference not in components
                or reference in dnp
                or key in open_pins
                or key in ambiguous
                or len(occurrences.get(key, ())) > 1
                or (types.get(key) or "").strip().casefold() == "no_connect"
                or bool(nets - {endpoint.net})
                or (not incomplete and (inventory is not True or not nets))
            )
            identity_ok = (identity is None or identity.status == "PASS") and (
                not is_bond or bond_identity_ok.get(pin.rsplit(".", 1)[0].casefold(), True)
            )
            status = (
                "FAIL" if contradictory else "NOT_RUN" if incomplete or not identity_ok else "PASS"
            )
            checks.append(
                ElectricalCheck(
                    id=f"pcb-return-paths/{domain.id}/{stage}/{endpoint.pad}",
                    status=status,
                    detail=(
                        f"{pin} is fitted and assigned exclusively to {endpoint.net}."
                        if status == "PASS"
                        else f"{pin} requires matching native identity and complete library inventory."
                        if status == "NOT_RUN"
                        else f"{pin} does not establish a fitted, inventoried assignment "
                        f"exclusively to {endpoint.net}; native nets={sorted(nets)}, "
                        f"inventory={inventory}, open={key in open_pins}, "
                        f"ambiguous={key in ambiguous}, dnp={reference in dnp}."
                    ),
                )
            )
    return tuple(checks)
