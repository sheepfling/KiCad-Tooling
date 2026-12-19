"""Verify exact native part identity for a mapped return endpoint."""

from .casefold_mapping_lookup import casefolded_unique_index
from .electrical_report_models import ElectricalCheck
from .netlist_contract_models import NetlistContract
from .pcb_return_identity_models import PcbReturnSchematicIdentity
from .pcb_return_path_models import PcbReturnBondRequirement, PcbReturnEndpointRequirement
from .pin_relationship_functions import pin_electrical_type_issues, pin_function_issues


def return_schematic_identity_check(
    endpoint: PcbReturnEndpointRequirement, observed: NetlistContract, domain: str
) -> ElectricalCheck | None:
    identity, pin = endpoint.schematic_identity, endpoint.schematic_pin
    if identity is None or pin is None:
        return None
    return _identity_check(
        identity, pin, observed, f"pcb-return-paths/{domain}/schematic-identity/{endpoint.pad}"
    )


def return_bond_schematic_identity_check(
    bond: PcbReturnBondRequirement, observed: NetlistContract, domain: str
) -> ElectricalCheck | None:
    """Check the reviewed identity of a mapped net-tie component."""
    if bond.schematic_identity is None:
        return None
    return _identity_check(
        bond.schematic_identity,
        bond.reference,
        observed,
        f"pcb-return-paths/{domain}/bond-schematic-identity/{bond.reference}",
    )


def _identity_check(
    identity: PcbReturnSchematicIdentity, pin: str, observed: NetlistContract, check_id: str
) -> ElectricalCheck:
    reference = pin.split(".", 1)[0].casefold()
    component = casefolded_unique_index(observed.components).get(reference)
    symbol = casefolded_unique_index(observed.component_symbols).get(reference)
    dnp = reference in {ref.casefold() for ref in observed.dnp_components}
    part_id = component.part_id if component is not None else None
    issues = ()
    if identity.pin_function is not None:
        issues += pin_function_issues(observed, {pin: identity.pin_function})
    if identity.pin_electrical_type is not None:
        issues += pin_electrical_type_issues(observed, {pin: identity.pin_electrical_type})
    passed = symbol == identity.symbol and part_id == identity.part_id and not dnp and not issues
    return ElectricalCheck(
        id=check_id,
        status="PASS" if passed else "FAIL",
        detail=(
            f"{pin}: native symbol {symbol!r} and PART_ID {part_id!r}; "
            f"expected {identity.symbol!r} and {identity.part_id!r}, dnp={dnp}. "
            f"Pin metadata issues: {'; '.join(issues) or 'none'}. Basis: {identity.basis}."
        ),
    )
