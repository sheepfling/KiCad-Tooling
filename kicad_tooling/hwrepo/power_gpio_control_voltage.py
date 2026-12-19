"""Review direct GPIO drives into control pins across voltage-named rails."""

from __future__ import annotations

from .casefold_mapping_lookup import casefolded_unique_index
from .control_input_inventory import control_input_family
from .design_lint_gpio_control_voltage_candidate_evidence import (
    GpioControlInputVoltageCandidate,
    GpioControlInputVoltageEvidence,
    is_gpio_output_function,
)
from .digital_peer_voltage_analysis import (
    IC_REFERENCE,
    fully_mapped_endpoint_pair,
    nominal_voltage_from_net_name,
    pin_assignment_index,
    unambiguous_voltage_named_supply,
)
from .digital_peer_voltage_models import DigitalPeerVoltageAnalysis
from .digital_peer_voltage_types import VoltageNamedRail
from .netlist_contract_models import NetlistContract
from .return_nets import is_return_like_net_name

RULE_ID = "power.gpio_to_control_input_voltage_review"


def gpio_to_control_input_voltage_candidates(
    observed: NetlistContract,
    analysis: DigitalPeerVoltageAnalysis | None = None,
) -> tuple[GpioControlInputVoltageCandidate, ...]:
    """Flag direct GPIO-to-control links with differing explicit supply labels."""
    assignments = pin_assignment_index(observed)
    dnp = {reference.casefold() for reference in observed.dnp_components}
    functions = casefolded_unique_index(observed.pin_functions)
    electrical_types = {
        pin: value.strip().casefold()
        for pin, value in casefolded_unique_index(observed.pin_electrical_types).items()
    }
    rails: dict[str, VoltageNamedRail | None] = {}
    by_net: dict[str, tuple[str, ...]] = {
        net: tuple(sorted(pins, key=lambda pin: (pin.casefold(), pin)))
        for net, pins in observed.nets.items()
        if not is_return_like_net_name(net) and nominal_voltage_from_net_name(net) is None
    }
    candidates: list[GpioControlInputVoltageCandidate] = []

    for net, pins in sorted(by_net.items(), key=lambda item: (item[0].casefold(), item[0])):
        for output_pin in pins:
            output_reference, separator, _number = output_pin.rpartition(".")
            output_key = output_reference.casefold()
            output_function = functions.get(output_pin.casefold(), "")
            if (
                not separator
                or output_key in dnp
                or not IC_REFERENCE.fullmatch(output_reference)
                or output_key not in assignments.symbols_by_reference_key
                or electrical_types.get(output_pin.casefold()) != "output"
                or not is_gpio_output_function(output_function)
                or assignments.net_names_by_pin_key.get(output_pin.casefold()) != frozenset({net})
            ):
                continue
            for input_pin in pins:
                input_reference, input_separator, _input_number = input_pin.rpartition(".")
                input_key = input_reference.casefold()
                input_function = functions.get(input_pin.casefold(), "")
                if (
                    not input_separator
                    or input_key == output_key
                    or input_key in dnp
                    or not IC_REFERENCE.fullmatch(input_reference)
                    or input_key not in assignments.symbols_by_reference_key
                    or electrical_types.get(input_pin.casefold()) != "input"
                    or control_input_family(input_function) is None
                    or assignments.net_names_by_pin_key.get(input_pin.casefold())
                    != frozenset({net})
                ):
                    continue

                if output_reference not in rails:
                    rails[output_reference] = unambiguous_voltage_named_supply(
                        output_reference, observed, assignments
                    )
                if input_reference not in rails:
                    rails[input_reference] = unambiguous_voltage_named_supply(
                        input_reference, observed, assignments
                    )
                output_rail = rails[output_reference]
                input_rail = rails[input_reference]
                if (
                    output_rail is None
                    or input_rail is None
                    or output_rail.voltage_v == input_rail.voltage_v
                    or fully_mapped_endpoint_pair(
                        output_reference=output_reference,
                        output_pin=output_pin,
                        input_reference=input_reference,
                        input_pin=input_pin,
                        net=net,
                        analysis=analysis,
                        observed=observed,
                        assignments=assignments,
                    )
                ):
                    continue

                rail_relation = (
                    "output_higher"
                    if output_rail.voltage_v > input_rail.voltage_v
                    else "output_lower"
                )

                source_evidence = GpioControlInputVoltageEvidence(
                    observed=observed,
                    analysis=analysis,
                    signal_net=net,
                    output_pin=output_pin,
                    input_pin=input_pin,
                    output_function=output_function,
                    input_function=input_function,
                    output_rail=output_rail,
                    input_rail=input_rail,
                    rail_relation=rail_relation,
                )
                candidates.append(
                    GpioControlInputVoltageCandidate.from_source_evidence(
                        source_evidence,
                        message=(
                            "A direct GPIO output is assigned to a named reset, enable, or boot "
                            "control input, and the endpoint components have different explicit "
                            "supply-label values. Review output-high range, receiver VIH and "
                            "absolute-maximum limits, and power-off conditions. Rail names do not "
                            "establish actual voltage, output range, input tolerance, or "
                            "incompatibility; this prompt does not require level translation. A "
                            "complete exact digital-peer voltage map is evaluated separately."
                        ),
                    )
                )

    return tuple(
        sorted(
            candidates,
            key=lambda item: (
                item.subject.casefold(),
                item.subject,
            ),
        )
    )
