"""Check authored connected-signal minima using exact native assignments."""

from collections.abc import Mapping
from typing import TYPE_CHECKING

from .connector_required_contact_nets import required_contact_net_mismatches
from .connector_supply_contact_count import contact_net_minimum_failures, qualifying_supply_contacts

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


def distinct_signal_net_minimum_failure(
    assignments: Mapping[str, tuple[str, ...]], open_numbers: frozenset[str], minimum: int | None
) -> str | None:
    """Check the number of distinct unambiguous signal nets without naming them."""
    if minimum is None:
        return None
    contacts = qualifying_supply_contacts(assignments, open_numbers, ())
    count = len({assignments[number][0] for number in contacts})
    return (
        f"Distinct signal nets {count} are below the reviewed minimum {minimum}"
        if count < minimum
        else None
    )


def signal_net_minimum_failures(
    assignments: Mapping[str, tuple[str, ...]],
    open_numbers: frozenset[str],
    minimums: Mapping[str, int],
) -> tuple[str, ...]:
    """Describe missing contacts for each independently reviewed signal net."""
    return contact_net_minimum_failures(assignments, open_numbers, minimums, role="Signal")


def signal_count_failed(entry: "ConnectorReturnDistributionEntry") -> bool:
    """Evaluate all reviewed signal contact count limits."""
    return bool(
        signal_minimum_failed(entry)
        or distinct_signal_net_minimum_failure(
            entry.signal_observed_nets,
            frozenset(entry.signal_open_numbers),
            entry.minimum_distinct_signal_nets,
        )
        or signal_net_minimum_failures(
            entry.signal_observed_nets,
            frozenset(entry.signal_open_numbers),
            entry.minimum_signal_pins_by_net,
        )
    )


def validate_signal_count_evidence(entry: "ConnectorReturnDistributionEntry") -> None:
    """Require complete signal assignment evidence when the minimum is requested."""
    if (
        entry.minimum_connected_signal_pins is None
        and entry.minimum_distinct_signal_nets is None
        and not entry.minimum_signal_pins_by_net
    ) or entry.status == "INCOMPLETE":
        return
    if set(entry.signal_observed_nets) != set(entry.signal_pin_map) or not set(
        entry.signal_open_numbers
    ) <= set(entry.signal_pin_map):
        raise ValueError("Signal count evidence must cover the mapped signal pins")
    if entry.status in {"COMPLETE", "BELOW_SCOPE"} and distinct_signal_net_minimum_failure(
        entry.signal_observed_nets,
        frozenset(entry.signal_open_numbers),
        entry.minimum_distinct_signal_nets,
    ):
        raise ValueError("Distinct signal nets must meet the reviewed minimum")
    if entry.status in {"COMPLETE", "BELOW_SCOPE"} and signal_minimum_failed(entry):
        raise ValueError("Connected signal count must meet the reviewed minimum")
    if entry.status in {"COMPLETE", "BELOW_SCOPE"} and signal_net_minimum_failures(
        entry.signal_observed_nets,
        frozenset(entry.signal_open_numbers),
        entry.minimum_signal_pins_by_net,
    ):
        raise ValueError("Signal contacts must meet each reviewed net minimum")


def validate_required_signal_evidence(entry: "ConnectorReturnDistributionEntry") -> None:
    """Validate exact signal-pin evidence independently of the ratio scope."""
    if entry.status == "INCOMPLETE" or not entry.required_signal_pin_nets:
        return
    required = set(entry.required_signal_pin_nets)
    if (
        not required <= entry.signal_pin_map.keys()
        or required != set(entry.required_signal_observed_nets)
        or not set(entry.required_signal_open_pins) <= required
    ):
        raise ValueError("Required signal evidence must cover exact mapped signal pins")
    if entry.signal_observed_nets and (
        any(
            entry.required_signal_observed_nets[number] != entry.signal_observed_nets.get(number)
            for number in required
        )
        or set(entry.required_signal_open_pins) != set(entry.signal_open_numbers) & required
    ):
        raise ValueError("Required signal evidence must match the signal contact inventory")
    expected = required_contact_net_mismatches(
        entry.required_signal_pin_nets,
        entry.signal_pin_map,
        entry.required_signal_observed_nets,
        frozenset(entry.required_signal_open_pins),
    )
    if expected != entry.signal_pin_net_mismatches:
        raise ValueError("Required signal mismatches must match observed net evidence")
