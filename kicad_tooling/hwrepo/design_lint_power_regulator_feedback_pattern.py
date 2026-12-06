"""Recognize a narrow native feedback-pin and two-resistor divider pattern."""

from __future__ import annotations

from dataclasses import dataclass

from .casefold_mapping_lookup import lookup_unique_casefold
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import netlist_pin_net_index
from .resistor_paths import (
    RESISTOR_REFERENCE_PATTERN,
    DirectResistor,
    direct_resistors,
)

_FEEDBACK_FUNCTIONS = frozenset({"fb", "fbk", "vfb", "adj", "vadj"})
_OUTPUT_FUNCTIONS = frozenset({"out", "output", "vout"})
_RESISTOR_SYMBOL = "Device:R"


@dataclass(frozen=True, slots=True)
class RegulatorFeedbackDividerPattern:
    """One exact pin-function/resistor shape observed in the native netlist."""

    reference: str
    feedback_pin: str
    output_pin: str
    feedback_function: str
    output_function: str
    feedback_electrical_type: str
    output_electrical_type: str
    feedback_net: str
    output_net: str
    reference_net: str
    output_resistor: DirectResistor
    reference_resistor: DirectResistor


def regulator_feedback_divider_patterns(
    observed: NetlistContract,
) -> tuple[RegulatorFeedbackDividerPattern, ...]:
    """Find fitted devices with exact feedback/output functions and two direct resistors.

    This is a bounded review heuristic. It does not identify a regulator from a
    part name or reference prefix and does not establish that a requirement is
    missing in an electrical sense.
    """
    assignments = netlist_pin_net_index(observed)
    dnp = {reference.casefold() for reference in observed.dnp_components}
    functions_by_reference: dict[str, dict[str, list[str]]] = {}
    for pin, function in observed.pin_functions.items():
        reference, separator, _number = pin.rpartition(".")
        if not separator or reference.casefold() in dnp:
            continue
        if lookup_unique_casefold(observed.components, reference) is None:
            continue
        normalized = function.strip().casefold()
        if normalized not in _FEEDBACK_FUNCTIONS | _OUTPUT_FUNCTIONS:
            continue
        roles = functions_by_reference.setdefault(reference.casefold(), {})
        roles.setdefault(normalized, []).append(pin)

    fitted_resistors = direct_resistors(
        observed,
        include_zero_ohm=True,
        include_device_r_symbol=True,
    )
    patterns: list[RegulatorFeedbackDividerPattern] = []
    for folded_reference, functions in sorted(functions_by_reference.items()):
        feedback_pins = tuple(
            pin
            for function, pins in functions.items()
            if function in _FEEDBACK_FUNCTIONS
            for pin in pins
        )
        output_pins = tuple(
            pin
            for function, pins in functions.items()
            if function in _OUTPUT_FUNCTIONS
            for pin in pins
        )
        if len(feedback_pins) != 1 or len(output_pins) != 1:
            continue
        feedback_pin, output_pin = feedback_pins[0], output_pins[0]
        feedback_function = lookup_unique_casefold(observed.pin_functions, feedback_pin)
        output_function = lookup_unique_casefold(observed.pin_functions, output_pin)
        feedback_type = lookup_unique_casefold(observed.pin_electrical_types, feedback_pin)
        output_type = lookup_unique_casefold(observed.pin_electrical_types, output_pin)
        if (
            feedback_function is None
            or output_function is None
            or feedback_type != "input"
            or output_type not in {"output", "power_out"}
        ):
            continue
        feedback_nets = assignments.get(feedback_pin.casefold(), frozenset())
        output_nets = assignments.get(output_pin.casefold(), frozenset())
        if len(feedback_nets) != 1 or len(output_nets) != 1:
            continue
        feedback_net = next(iter(feedback_nets))
        output_net = next(iter(output_nets))
        if feedback_net.casefold() == output_net.casefold():
            continue

        feedback_net_pins = lookup_unique_casefold(observed.nets, feedback_net)
        if feedback_net_pins is None:
            continue
        resistor_references_on_feedback = {
            pin.rpartition(".")[0]
            for pin in feedback_net_pins
            if _is_resistor_reference(observed, pin.rpartition(".")[0])
            and pin.rpartition(".")[0].casefold() not in dnp
        }
        attached_resistors = tuple(
            resistor
            for resistor in fitted_resistors
            if feedback_net.casefold()
            in {resistor.first_net.casefold(), resistor.second_net.casefold()}
        )
        if len(attached_resistors) != 2 or {
            resistor.reference.casefold() for resistor in attached_resistors
        } != {reference.casefold() for reference in resistor_references_on_feedback}:
            continue

        output_side = tuple(
            resistor
            for resistor in attached_resistors
            if _other_resistor_net(resistor, feedback_net).casefold() == output_net.casefold()
        )
        reference_side = tuple(
            resistor
            for resistor in attached_resistors
            if _other_resistor_net(resistor, feedback_net).casefold() != output_net.casefold()
        )
        if len(output_side) != 1 or len(reference_side) != 1:
            continue
        reference_net = _other_resistor_net(reference_side[0], feedback_net)
        if reference_net.casefold() == feedback_net.casefold():
            continue
        reference = next(
            component
            for component in observed.components
            if component.casefold() == folded_reference
        )
        patterns.append(
            RegulatorFeedbackDividerPattern(
                reference=reference,
                feedback_pin=feedback_pin,
                output_pin=output_pin,
                feedback_function=feedback_function,
                output_function=output_function,
                feedback_electrical_type=feedback_type,
                output_electrical_type=output_type,
                feedback_net=feedback_net,
                output_net=output_net,
                reference_net=reference_net,
                output_resistor=output_side[0],
                reference_resistor=reference_side[0],
            )
        )
    return tuple(sorted(patterns, key=lambda item: item.reference.casefold()))


def _is_resistor_reference(observed: NetlistContract, reference: str) -> bool:
    if RESISTOR_REFERENCE_PATTERN.fullmatch(reference) is not None:
        return True
    return lookup_unique_casefold(observed.component_symbols, reference) == _RESISTOR_SYMBOL


def _other_resistor_net(resistor: DirectResistor, known_net: str) -> str:
    if resistor.first_net.casefold() == known_net.casefold():
        return resistor.second_net
    return resistor.first_net
