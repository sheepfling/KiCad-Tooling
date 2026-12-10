"""Pin-level coverage for native ground and return symbol functions."""

from __future__ import annotations

from collections.abc import Set as AbstractSet
from dataclasses import dataclass

from .casefold_mapping_lookup import lookup_unique_casefold
from .connector_identity import is_return_function, native_pin_metadata_is_missing
from .electrical_report_models import ElectricalCheck
from .grounding_models import GroundingAnalysis
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    NetlistPinNetIndex,
    netlist_exact_pin_net_index,
    netlist_pin_net_index,
    netlist_pin_nets_sorted,
)


@dataclass(frozen=True, slots=True)
class GroundReturnPinObservation:
    """One native pin function that identifies a ground or return contact."""

    pin: str
    function: str
    nets: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class UnclassifiedConnectedPinObservation:
    """One connected inventory pin whose native function metadata is absent."""

    pin: str
    nets: tuple[str, ...]


def recognized_ground_return_pins(
    observed: NetlistContract,
) -> tuple[GroundReturnPinObservation, ...]:
    """Collect native return-function pins without inferring from net names."""
    pin_nets = netlist_exact_pin_net_index(observed)
    return tuple(
        GroundReturnPinObservation(
            pin=pin,
            function=function,
            nets=tuple(sorted(pin_nets.get(pin, ()), key=lambda name: (name.casefold(), name))),
        )
        for pin, function in sorted(
            observed.pin_functions.items(),
            key=lambda item: (item[0].casefold(), item[0]),
        )
        if is_return_function(function)
    )


def grounding_return_pin_coverage_check(
    spec: GroundingAnalysis,
    observed: NetlistContract,
) -> ElectricalCheck:
    """Require each recognized return pin to be domain-mapped or exactly excepted."""
    return_pins = recognized_ground_return_pins(observed)
    recognized_by_key = {item.pin.casefold(): item for item in return_pins}
    domain_pin_keys = {pin.casefold() for domain in spec.domains for pin in domain.pins}
    exceptions = {
        pin.casefold(): (pin, reason) for pin, reason in spec.reviewed_return_pin_exceptions.items()
    }
    missing = tuple(
        item
        for item in return_pins
        if item.pin.casefold() not in domain_pin_keys and item.pin.casefold() not in exceptions
    )
    stale = tuple(
        (pin, reason)
        for key, (pin, reason) in sorted(exceptions.items())
        if key not in recognized_by_key
    )
    if missing or stale:
        missing_detail = tuple(_describe_observation(item) for item in missing)
        stale_detail = tuple(f"{pin} ({reason})" for pin, reason in stale)
        return ElectricalCheck(
            id="grounding/return-pin-coverage",
            status="FAIL",
            detail=(
                f"Recognized ground/return pins without a domain or exact pin exception={list(missing_detail)}; "
                f"stale return-pin exceptions={list(stale_detail)}. Map each observed return pin to a ground domain or record a reasoned exact-pin exception."
            ),
        )
    exception_detail = tuple(
        f"{pin} ({reason})" for pin, reason in sorted(spec.reviewed_return_pin_exceptions.items())
    )
    return ElectricalCheck(
        id="grounding/return-pin-coverage",
        status="PASS",
        detail=(
            f"All {len(return_pins)} recognized ground/return pin(s) are covered by a ground domain "
            f"or exact pin exception; reviewed exceptions={list(exception_detail)}."
        ),
    )


def grounding_return_component_pin_role_check(
    spec: GroundingAnalysis,
    observed: NetlistContract,
) -> ElectricalCheck:
    """Require review for connected, unnamed pins on components with known returns."""
    return_pins = recognized_ground_return_pins(observed)
    return_components = {item.pin.rsplit(".", 1)[0].casefold() for item in return_pins}
    net_index = netlist_pin_net_index(observed)
    domain_pin_keys = {pin.casefold() for domain in spec.domains for pin in domain.pins}
    reviewed = {
        pin.casefold(): (pin, reason) for pin, reason in spec.reviewed_unclassified_pins.items()
    }
    unclassified = _unclassified_connected_return_component_pins(
        observed,
        return_components,
        net_index,
    )
    unclassified_by_key = {item.pin.casefold(): item for item in unclassified}
    missing = tuple(
        item
        for item in unclassified
        if item.pin.casefold() not in domain_pin_keys and item.pin.casefold() not in reviewed
    )
    stale = tuple(
        (pin, reason)
        for key, (pin, reason) in sorted(reviewed.items())
        if key not in unclassified_by_key
    )
    if missing or stale:
        missing_detail = tuple(_describe_unclassified_pin(item) for item in missing)
        stale_detail = tuple(f"{pin} ({reason})" for pin, reason in stale)
        return ElectricalCheck(
            id="grounding/return-component-pin-role-evidence",
            status="FAIL",
            detail=(
                "Connected inventory pins on return-bearing components have no native pin-function "
                f"metadata and lack an authored disposition={list(missing_detail)}; "
                f"stale unclassified-pin reviews={list(stale_detail)}. Add the pin to its authored "
                "ground domain only when that is the reviewed intent, or record an exact "
                "reviewed_unclassified_pins rationale."
            ),
        )
    review_detail = tuple(
        f"{pin} ({reason})" for pin, reason in sorted(spec.reviewed_unclassified_pins.items())
    )
    return ElectricalCheck(
        id="grounding/return-component-pin-role-evidence",
        status="PASS",
        detail=(
            f"All {len(unclassified)} connected unclassified pin(s) on return-bearing components "
            "have an authored ground-domain assignment or exact review; "
            f"reviewed exceptions={list(review_detail)}."
        ),
    )


def _unclassified_connected_return_component_pins(
    observed: NetlistContract,
    return_components: AbstractSet[str],
    net_index: NetlistPinNetIndex,
) -> tuple[UnclassifiedConnectedPinObservation, ...]:
    observations: list[UnclassifiedConnectedPinObservation] = []
    for reference, inventory in sorted(
        observed.component_pin_numbers.items(), key=lambda item: (item[0].casefold(), item[0])
    ):
        if reference.casefold() not in return_components:
            continue
        for number in sorted(inventory, key=lambda value: (value.casefold(), value)):
            pin = f"{reference}.{number}"
            function = lookup_unique_casefold(observed.pin_functions, pin)
            if not native_pin_metadata_is_missing(function):
                continue
            nets = netlist_pin_nets_sorted(net_index, pin)
            if nets:
                observations.append(UnclassifiedConnectedPinObservation(pin=pin, nets=nets))
    return tuple(observations)


def pending_ground_return_pin_hint(observed: NetlistContract) -> str:
    """Name recognized returns and missing pin roles when grounding is pending."""
    pins = recognized_ground_return_pins(observed)
    hints: list[str] = []
    if pins:
        listed = tuple(_describe_observation(item) for item in pins[:12])
        suffix = f"; and {len(pins) - len(listed)} more" if len(pins) > len(listed) else ""
        hints.append(
            " Recognized ground/return pins need an authored domain or exact pin exception: "
            f"{', '.join(listed)}{suffix}."
        )
        unclassified = _unclassified_connected_return_component_pins(
            observed,
            {item.pin.rsplit(".", 1)[0].casefold() for item in pins},
            netlist_pin_net_index(observed),
        )
        if unclassified:
            missing_roles = tuple(_describe_unclassified_pin(item) for item in unclassified[:12])
            suffix = (
                f"; and {len(unclassified) - len(missing_roles)} more"
                if len(unclassified) > len(missing_roles)
                else ""
            )
            hints.append(
                " Connected pins on return-bearing components lack native function metadata "
                "and need review: "
                f"{', '.join(missing_roles)}{suffix}."
            )
    return "".join(hints)


def _describe_observation(item: GroundReturnPinObservation) -> str:
    nets = ",".join(item.nets) if item.nets else "<unassigned>"
    return f"{item.pin} ({item.function}; net(s)={nets})"


def _describe_unclassified_pin(item: UnclassifiedConnectedPinObservation) -> str:
    return f"{item.pin} (native function missing; net(s)={','.join(item.nets)})"
