"""Source-bound voltage-label review for fitted open-collector signals."""

from __future__ import annotations

from collections.abc import Callable

from .casefold_mapping_lookup import casefolded_unique_index
from .control_input_inventory import control_input_family
from .design_lint_power_open_drain_voltage_evidence import (
    ALERT_RULE_ID,
    CONTROL_RULE_ID,
    OpenDrainVoltageCandidate,
    OpenDrainVoltageObservation,
    OpenDrainVoltageReviewKind,
    OpenDrainVoltageSourceEvidence,
    is_open_drain_alert_input_function,
)
from .digital_peer_voltage_analysis import (
    IC_REFERENCE,
    nominal_voltage_from_net_name,
    pin_assignment_index,
    unambiguous_voltage_named_supply,
)
from .digital_peer_voltage_types import VoltageNamedRail
from .netlist_contract_models import NetlistContract
from .resistor_paths import positive_power_nets, visible_resistor_paths
from .return_nets import is_return_like_net_name

_OPEN_COLLECTOR_TYPES = frozenset({"open_collector"})

__all__ = (
    "ALERT_RULE_ID",
    "CONTROL_RULE_ID",
    "open_drain_alert_input_pullup_voltage_candidates",
    "open_drain_control_pullup_voltage_candidates",
)


def _pullup_voltage_observations(
    observed: NetlistContract,
    *,
    receiver_matches: Callable[[str], bool],
    exact_device_pair: bool = False,
) -> tuple[OpenDrainVoltageObservation, ...]:
    """Collect exact fitted open-collector/input links with one visible rail."""
    assignments = pin_assignment_index(observed)
    dnp = {reference.casefold() for reference in observed.dnp_components}
    functions = casefolded_unique_index(observed.pin_functions)
    pin_types = {
        pin: value.strip().casefold()
        for pin, value in casefolded_unique_index(observed.pin_electrical_types).items()
    }
    targets = {
        net
        for net in positive_power_nets(observed)
        if nominal_voltage_from_net_name(net) is not None
    }
    paths_by_net = {
        net.casefold(): paths for net, paths in visible_resistor_paths(observed, targets).items()
    }
    supplies: dict[str, VoltageNamedRail | None] = {}
    by_net = {
        net: tuple(sorted(set(pins), key=lambda pin: (pin.casefold(), pin)))
        for net, pins in observed.nets.items()
        if nominal_voltage_from_net_name(net) is None and not is_return_like_net_name(net)
    }
    result: list[OpenDrainVoltageObservation] = []

    for net, pins in sorted(by_net.items(), key=lambda item: (item[0].casefold(), item[0])):
        paths = paths_by_net.get(net.casefold(), ())
        if not paths:
            continue
        if exact_device_pair:
            device_pins = tuple(
                pin
                for pin in pins
                if (reference := pin.rpartition(".")[0])
                and IC_REFERENCE.fullmatch(reference)
                and reference.casefold() not in dnp
                and assignments.net_names_by_pin_key.get(pin.casefold()) == frozenset({net})
            )
            output_pins = tuple(
                pin for pin in device_pins if pin_types.get(pin.casefold()) in _OPEN_COLLECTOR_TYPES
            )
            input_pins = tuple(
                pin
                for pin in device_pins
                if pin_types.get(pin.casefold()) == "input"
                and receiver_matches(functions.get(pin.casefold(), ""))
            )
            if len(device_pins) != 2 or len(output_pins) != 1 or len(input_pins) != 1:
                continue
        pullup_rails = {path.rail_net for path in paths}
        if len(pullup_rails) != 1:
            continue
        pullup_rail = next(iter(pullup_rails))
        pullup_voltage = nominal_voltage_from_net_name(pullup_rail)
        if pullup_voltage is None:
            continue
        pullup_paths = tuple(path for path in paths if path.rail_net == pullup_rail)

        for driver_pin in pins:
            driver_reference, separator, _number = driver_pin.rpartition(".")
            driver_key = driver_reference.casefold()
            if (
                not separator
                or driver_key in dnp
                or not IC_REFERENCE.fullmatch(driver_reference)
                or driver_key not in assignments.symbols_by_reference_key
                or pin_types.get(driver_pin.casefold()) not in _OPEN_COLLECTOR_TYPES
                or assignments.net_names_by_pin_key.get(driver_pin.casefold()) != frozenset({net})
            ):
                continue
            for receiver_pin in pins:
                receiver_reference, receiver_separator, _receiver_number = receiver_pin.rpartition(
                    "."
                )
                receiver_key = receiver_reference.casefold()
                receiver_function = functions.get(receiver_pin.casefold(), "")
                if (
                    not receiver_separator
                    or receiver_key == driver_key
                    or receiver_key in dnp
                    or not IC_REFERENCE.fullmatch(receiver_reference)
                    or receiver_key not in assignments.symbols_by_reference_key
                    or pin_types.get(receiver_pin.casefold()) != "input"
                    or not receiver_matches(receiver_function)
                    or assignments.net_names_by_pin_key.get(receiver_pin.casefold())
                    != frozenset({net})
                ):
                    continue

                if driver_reference not in supplies:
                    supplies[driver_reference] = unambiguous_voltage_named_supply(
                        driver_reference, observed, assignments
                    )
                if receiver_reference not in supplies:
                    supplies[receiver_reference] = unambiguous_voltage_named_supply(
                        receiver_reference, observed, assignments
                    )
                driver_supply = supplies[driver_reference]
                receiver_supply = supplies[receiver_reference]
                relations = ()
                if driver_supply is not None and receiver_supply is not None:
                    relations = tuple(
                        relation
                        for relation, supply in (
                            ("pullup_higher_than_driver", driver_supply),
                            ("pullup_lower_than_driver", driver_supply),
                            ("pullup_higher_than_receiver", receiver_supply),
                            ("pullup_lower_than_receiver", receiver_supply),
                        )
                        if (pullup_voltage > supply.voltage_v and "higher" in relation)
                        or (pullup_voltage < supply.voltage_v and "lower" in relation)
                    )

                result.append(
                    OpenDrainVoltageObservation(
                        signal_net=net,
                        driver_pin=driver_pin,
                        receiver_pin=receiver_pin,
                        driver_reference=driver_reference,
                        receiver_reference=receiver_reference,
                        driver_function=functions.get(driver_pin.casefold(), ""),
                        receiver_function=receiver_function,
                        driver_symbol=assignments.symbols_by_reference_key[driver_key],
                        receiver_symbol=assignments.symbols_by_reference_key[receiver_key],
                        pullup_paths=pullup_paths,
                        pullup_rail=pullup_rail,
                        pullup_voltage_v=pullup_voltage,
                        driver_supply=driver_supply,
                        receiver_supply=receiver_supply,
                        relations=relations,
                    )
                )

    return tuple(
        sorted(
            result,
            key=lambda item: (
                item.signal_net.casefold(),
                item.driver_pin.casefold(),
                item.receiver_pin.casefold(),
            ),
        )
    )


def _candidate(
    observation: OpenDrainVoltageObservation,
    *,
    observed: NetlistContract,
    review_kind: OpenDrainVoltageReviewKind,
) -> OpenDrainVoltageCandidate:
    return OpenDrainVoltageCandidate.from_source_evidence(
        OpenDrainVoltageSourceEvidence(
            observed=observed,
            observation=observation,
            review_kind=review_kind,
        )
    )


def open_drain_control_pullup_voltage_candidates(
    observed: NetlistContract,
) -> tuple[OpenDrainVoltageCandidate, ...]:
    """Prompt when a visible pull-up label differs from either control endpoint supply."""
    return tuple(
        _candidate(item, observed=observed, review_kind="control")
        for item in _pullup_voltage_observations(
            observed, receiver_matches=lambda name: control_input_family(name) is not None
        )
        if item.relations
    )


def open_drain_alert_input_pullup_voltage_candidates(
    observed: NetlistContract,
) -> tuple[OpenDrainVoltageCandidate, ...]:
    """Review bounded alert/interrupt inputs with a differently labeled pull-up rail."""
    observations = _pullup_voltage_observations(
        observed,
        receiver_matches=is_open_drain_alert_input_function,
        exact_device_pair=True,
    )
    by_net: dict[str, list[OpenDrainVoltageObservation]] = {}
    for item in observations:
        by_net.setdefault(item.signal_net, []).append(item)

    candidates: list[OpenDrainVoltageCandidate] = []
    for items in by_net.values():
        if len(items) != 1 or not items[0].relations:
            continue
        candidates.append(_candidate(items[0], observed=observed, review_kind="alert"))
    return tuple(sorted(candidates, key=lambda item: (item.subject.casefold(), item.subject)))
