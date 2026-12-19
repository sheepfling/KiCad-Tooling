"""Validate unique native connector identity before using mapped evidence."""

from collections.abc import Mapping
from dataclasses import dataclass

from .casefold_mapping_lookup import casefolded_unique_index
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    NetlistPinNetAssignmentsByPin,
    ambiguous_native_pin_spellings,
    netlist_pin_net_assignments,
)


@dataclass(frozen=True, slots=True)
class ConnectorNativeIdentity:
    """Unique native identity indexes for a coverage scan."""

    symbols: Mapping[str, str]
    inventories: Mapping[str, tuple[str, ...]]
    component_references: Mapping[str, str]
    present_component_references: frozenset[str]
    ambiguous_pins: frozenset[str]
    repeated_pins: frozenset[str]

    def matches(self, observed: NetlistContract, reference: str, symbol: str | None) -> bool:
        key = reference.casefold()
        return (
            symbol is not None
            and observed.component_symbols.get(reference) == symbol
            and self.symbols.get(key) == symbol
            and key in self.inventories
            and (
                key not in self.present_component_references
                or self.component_references.get(key) == reference
            )
        )

    def issues(
        self, observed: NetlistContract, reference: str, pin_numbers: set[str]
    ) -> tuple[str, ...]:
        """Describe ambiguous native identities for coverage reports."""
        issues: list[str] = []
        if not self.matches(observed, reference, observed.component_symbols.get(reference)):
            issues.append(
                "Native connector symbol or pin inventory identity is ambiguous or missing"
            )
        if any(f"{reference}.{number}".casefold() in self.ambiguous_pins for number in pin_numbers):
            issues.append("Native connector pin evidence has conflicting reference spellings")
        if any(f"{reference}.{number}".casefold() in self.repeated_pins for number in pin_numbers):
            issues.append("Native connector pin evidence has repeated net occurrences")
        return tuple(issues)


def connector_native_identity(
    observed: NetlistContract,
    *,
    assignments: NetlistPinNetAssignmentsByPin | None = None,
) -> ConnectorNativeIdentity:
    """Build source identity indexes once for a connector coverage scan."""
    by_pin = netlist_pin_net_assignments(observed) if assignments is None else assignments
    return ConnectorNativeIdentity(
        casefolded_unique_index(observed.component_symbols),
        casefolded_unique_index(observed.component_pin_numbers),
        casefolded_unique_index({reference: reference for reference in observed.components}),
        frozenset(reference.casefold() for reference in observed.components),
        ambiguous_native_pin_spellings(observed),
        frozenset(pin for pin, nets in by_pin.items() if len(nets) > 1),
    )
