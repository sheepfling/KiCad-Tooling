"""Validate unique native connector identity before using mapped evidence."""

from collections.abc import Mapping
from dataclasses import dataclass

from .casefold_mapping_lookup import casefolded_unique_index
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import ambiguous_native_pin_spellings


@dataclass(frozen=True, slots=True)
class ConnectorNativeIdentity:
    """Unique native identity indexes for a coverage scan."""

    symbols: Mapping[str, str]
    inventories: Mapping[str, tuple[str, ...]]
    ambiguous_pins: frozenset[str]

    def matches(self, observed: NetlistContract, reference: str, symbol: str | None) -> bool:
        key = reference.casefold()
        return (
            symbol is not None
            and observed.component_symbols.get(reference) == symbol
            and self.symbols.get(key) == symbol
            and key in self.inventories
        )


def connector_native_identity(observed: NetlistContract) -> ConnectorNativeIdentity:
    """Build source identity indexes once for a connector coverage scan."""
    return ConnectorNativeIdentity(
        casefolded_unique_index(observed.component_symbols),
        casefolded_unique_index(observed.component_pin_numbers),
        ambiguous_native_pin_spellings(observed),
    )
