"""Native component identity and pin inventory checks for mapped RC filters."""

from collections.abc import Set as AbstractSet

from .casefold_mapping_lookup import lookup_unique_casefold as _lookup
from .netlist_contract_models import ComponentContract, NetlistContract


def rc_filter_component_issues(
    observed: NetlistContract,
    reference: str,
    expected_symbol: str,
    expected_footprint: str,
    expected_pins: tuple[str, str],
    dnp: AbstractSet[str],
    expected_part_id: str | None = None,
) -> list[str]:
    issues: list[str] = []
    component: ComponentContract | None = _lookup(observed.components, reference)
    if component is None:
        issues.append(f"Mapped component {reference} is missing or ambiguous in the native netlist")
        return issues
    symbol = _lookup(observed.component_symbols, reference)
    if symbol != expected_symbol:
        issues.append(f"{reference} symbol is {symbol or '<unknown>'}; expected {expected_symbol}")
    if component.footprint != expected_footprint:
        issues.append(
            f"{reference} footprint is {component.footprint or '<empty>'}; "
            f"expected {expected_footprint}"
        )
    if expected_part_id is not None and component.part_id != expected_part_id:
        issues.append(
            f"{reference} part ID is {component.part_id or '<unknown>'}; expected {expected_part_id}"
        )
    if reference.casefold() in dnp:
        issues.append(f"{reference} is marked DNP but the mapped filter requires it fitted")
    inventory = _lookup(observed.component_pin_numbers, reference)
    if inventory is None:
        issues.append(f"{reference} native symbol pin inventory is unavailable")
    else:
        expected = {pin.rsplit(".", 1)[1].casefold() for pin in expected_pins}
        actual = {str(number).casefold() for number in inventory}
        if actual != expected:
            missing = sorted(expected - actual)
            unlisted = sorted(actual - expected)
            if missing:
                issues.append(
                    f"{reference} mapped pins are missing from native inventory: {missing}"
                )
            if unlisted:
                issues.append(f"{reference} has unmapped native pins: {unlisted}")
    return issues
