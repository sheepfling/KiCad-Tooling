"""Check authored connected-signal minima using exact native assignments."""

from collections.abc import Mapping
from typing import TYPE_CHECKING

from .connector_supply_contact_count import qualifying_supply_contacts

if TYPE_CHECKING:
    from .connector_return_distribution_models import ConnectorReturnDistributionEntry


def connected_signal_count(
    assignments: Mapping[str, tuple[str, ...]], open_numbers: frozenset[str]
) -> int:
    """Count unambiguous connected signal contacts without inferring their function."""
    return len(qualifying_supply_contacts(assignments, open_numbers, ()))


def signal_minimum_failed(entry: "ConnectorReturnDistributionEntry") -> bool:
    minimum = entry.minimum_connected_signal_pins
    return (
        minimum is not None
        and connected_signal_count(entry.signal_observed_nets, frozenset(entry.signal_open_numbers))
        < minimum
    )


def validate_signal_count_evidence(entry: "ConnectorReturnDistributionEntry") -> None:
    """Require complete signal assignment evidence when the minimum is requested."""
    if entry.minimum_connected_signal_pins is None or entry.status == "INCOMPLETE":
        return
    if set(entry.signal_observed_nets) != set(entry.signal_pin_map) or not set(
        entry.signal_open_numbers
    ) <= set(entry.signal_pin_map):
        raise ValueError("Signal count evidence must cover the mapped signal pins")
    if entry.status in {"COMPLETE", "BELOW_SCOPE"} and signal_minimum_failed(entry):
        raise ValueError("Connected signal count must meet the reviewed minimum")
