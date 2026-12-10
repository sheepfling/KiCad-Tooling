"""Source-bound voltage-label review for fitted open-collector signals."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal

from .control_input_inventory import control_input_family
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .digital_peer_voltage_analysis import (
    IC_REFERENCE,
    nominal_voltage_from_net_name,
    pin_assignment_index,
    unambiguous_voltage_named_supply,
)
from .digital_peer_voltage_types import VoltageNamedRail
from .netlist_contract_models import NetlistContract
from .resistor_paths import VisibleResistorPath, positive_power_nets, visible_resistor_paths
from .return_nets import is_return_like_net_name

CONTROL_RULE_ID = "power.open_drain_control_input_pullup_voltage_review"
ALERT_RULE_ID = "power.open_drain_alert_input_pullup_voltage_review"
_OPEN_COLLECTOR_TYPES = frozenset({"open_collector"})
_ALERT_INPUT_FUNCTIONS = frozenset(
    {
        "alert",
        "alert#",
        "alert_n",
        "~{alert}",
        "smbalert",
        "smbalert#",
        "smbalert_n",
        "~{smbalert}",
        "int",
        "int#",
        "int_n",
        "~{int}",
        "irq",
        "irq#",
        "irq_n",
        "~{irq}",
        "drdy",
        "drdy_n",
        "~{drdy}",
    }
)


@dataclass(frozen=True, slots=True)
class _OpenDrainVoltageObservation:
    signal_net: str
    driver_pin: str
    receiver_pin: str
    driver_reference: str
    receiver_reference: str
    driver_function: str
    receiver_function: str
    driver_symbol: str
    receiver_symbol: str
    pullup_paths: tuple[VisibleResistorPath, ...]
    pullup_rail: str
    pullup_voltage_v: Decimal
    driver_supply: VoltageNamedRail | None
    receiver_supply: VoltageNamedRail | None
    relations: tuple[str, ...]


def _pullup_voltage_observations(
    observed: NetlistContract,
    *,
    receiver_matches: Callable[[str], bool],
    exact_device_pair: bool = False,
) -> tuple[_OpenDrainVoltageObservation, ...]:
    """Collect exact fitted open-collector/input links with one visible rail."""
    assignments = pin_assignment_index(observed)
    dnp = {reference.casefold() for reference in observed.dnp_components}
    functions = {pin.casefold(): function for pin, function in observed.pin_functions.items()}
    pin_types = {
        pin.casefold(): value.strip().casefold()
        for pin, value in observed.pin_electrical_types.items()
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
    result: list[_OpenDrainVoltageObservation] = []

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
                    _OpenDrainVoltageObservation(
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
    observation: _OpenDrainVoltageObservation,
    *,
    rule_id: DesignLintRuleId,
    input_evidence_key: str,
    subject_suffix: str,
    signal_description: str,
) -> Candidate:
    assert observation.driver_supply is not None
    assert observation.receiver_supply is not None
    evidence = {
        "signal_net": (observation.signal_net,),
        "open_collector_output": (
            (
                f"{observation.driver_pin}: {observation.driver_function} "
                f"({observation.driver_symbol})"
            ),
        ),
        input_evidence_key: (
            (
                f"{observation.receiver_pin}: {observation.receiver_function} "
                f"({observation.receiver_symbol})"
            ),
        ),
        "pullup_paths": tuple(
            f"{'+'.join(path.references)} ({path.resistance_ohms:g} Ω): "
            f"{observation.signal_net} ↔ {path.rail_net}"
            for path in observation.pullup_paths
        ),
        "pullup_rail_label": (f"{observation.pullup_rail}: {observation.pullup_voltage_v} V",),
        "driver_supply_label": (
            f"{observation.driver_supply.net}: {observation.driver_supply.voltage_v} V",
        ),
        "receiver_supply_label": (
            f"{observation.receiver_supply.net}: {observation.receiver_supply.voltage_v} V",
        ),
        "pullup_label_relations": observation.relations,
    }
    return Candidate(
        rule_id=rule_id,
        subject=(
            f"{observation.driver_pin} -> {observation.receiver_pin} on "
            f"{observation.signal_net}: {subject_suffix}"
        ),
        message=(
            f"A visible fitted resistor path pulls this open-collector {signal_description} "
            "to a positive voltage-labeled rail that differs from at least one endpoint supply "
            "label. Review the output pin's absolute maximum, the receiver's VIH and absolute "
            "maximum, and power sequencing. Net labels do not establish actual voltage, device "
            "limits, or incompatibility; this prompt does not require level translation."
        ),
        evidence=evidence,
    )


def open_drain_control_pullup_voltage_candidates(
    observed: NetlistContract,
) -> tuple[Candidate, ...]:
    """Prompt when a visible pull-up label differs from either control endpoint supply."""
    return tuple(
        _candidate(
            item,
            rule_id=CONTROL_RULE_ID,
            input_evidence_key="control_input",
            subject_suffix="open-collector pull-up voltage-domain review",
            signal_description="control",
        )
        for item in _pullup_voltage_observations(
            observed, receiver_matches=lambda name: control_input_family(name) is not None
        )
        if item.relations
    )


def open_drain_alert_input_pullup_voltage_candidates(
    observed: NetlistContract,
) -> tuple[Candidate, ...]:
    """Review bounded alert/interrupt inputs with a differently labeled pull-up rail."""
    observations = _pullup_voltage_observations(
        observed,
        receiver_matches=lambda name: name.strip().casefold() in _ALERT_INPUT_FUNCTIONS,
        exact_device_pair=True,
    )
    by_net: dict[str, list[_OpenDrainVoltageObservation]] = {}
    for item in observations:
        by_net.setdefault(item.signal_net, []).append(item)

    candidates: list[Candidate] = []
    for items in by_net.values():
        if len(items) != 1 or not items[0].relations:
            continue
        candidates.append(
            _candidate(
                items[0],
                rule_id=ALERT_RULE_ID,
                input_evidence_key="alert_input",
                subject_suffix="open-collector alert/interrupt pull-up voltage review",
                signal_description="alert/interrupt",
            )
        )
    return tuple(sorted(candidates, key=lambda item: (item.subject.casefold(), item.subject)))
