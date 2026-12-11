"""Review fitted Ethernet management clock and data pins sharing one net."""

from __future__ import annotations

from .bus_signal_pairs import ethernet_management_function_role
from .component_references import is_integrated_circuit_reference
from .design_lint_ethernet_management_same_net_candidate_evidence import (
    ETHERNET_MANAGEMENT_SAME_NET_RULE_ID,
    EthernetManagementSameNetCandidate,
    EthernetManagementSameNetEvidence,
)
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import netlist_pin_net_index

RULE_ID = ETHERNET_MANAGEMENT_SAME_NET_RULE_ID


def ethernet_management_same_net_candidates(
    observed: NetlistContract,
) -> tuple[Candidate, ...]:
    """Review one exact MDC/MDIO pair on a single native net."""
    references = {reference.casefold(): reference for reference in observed.components}
    dnp = {reference.casefold() for reference in observed.dnp_components}
    inventory = {
        reference.casefold(): {number.casefold() for number in numbers}
        for reference, numbers in observed.component_pin_numbers.items()
    }
    assignments = netlist_pin_net_index(observed)
    pin_types = {
        pin.casefold(): value.strip().casefold()
        for pin, value in observed.pin_electrical_types.items()
    }
    by_reference: dict[str, dict[str, list[tuple[str, str]]]] = {}
    for pin, function in observed.pin_functions.items():
        reference, separator, number = pin.rpartition(".")
        role = ethernet_management_function_role(function)
        if not separator or not number or role is None:
            continue
        by_reference.setdefault(reference.casefold(), {}).setdefault(role, []).append(
            (pin, function)
        )

    findings: list[Candidate] = []
    for reference_key, roles in sorted(by_reference.items()):
        reference = references.get(reference_key)
        if (
            reference is None
            or reference_key in dnp
            or not is_integrated_circuit_reference(reference)
            or len(roles.get("clock", ())) != 1
            or len(roles.get("data", ())) != 1
        ):
            continue
        pins = roles["clock"][0], roles["data"][0]
        if reference_key not in inventory or any(
            pin.rpartition(".")[2].casefold() not in inventory[reference_key]
            for pin, _function in pins
        ):
            continue
        pin_clock, function_clock = pins[0]
        pin_data, function_data = pins[1]
        nets_clock = assignments.get(pin_clock.casefold(), set())
        nets_data = assignments.get(pin_data.casefold(), set())
        if len(nets_clock) != 1 or len(nets_data) != 1:
            continue
        net_clock = next(iter(nets_clock))
        net_data = next(iter(nets_data))
        if net_clock != net_data:
            continue
        if pin_types.get(pin_clock.casefold()) == pin_types.get(pin_data.casefold()) == "output":
            continue

        source_evidence = EthernetManagementSameNetEvidence(
            observed=observed,
            reference=reference,
            clock_pin=pin_clock,
            clock_function=function_clock,
            data_pin=pin_data,
            data_function=function_data,
            net=net_clock,
            clock_electrical_type=pin_types.get(pin_clock.casefold()),
            data_electrical_type=pin_types.get(pin_data.casefold()),
        )
        findings.append(
            EthernetManagementSameNetCandidate.from_source_evidence(
                source_evidence,
                subject=f"{reference}: Ethernet MDC/MDIO share {net_clock}",
                message=(
                    f"The native Ethernet management clock pin {pin_clock} ({function_clock}) "
                    f"and data pin {pin_data} ({function_data}) on {reference} share one "
                    f"schematic net ({net_clock}). Review whether this is intentional or a "
                    "pin-assignment mistake; native pin names do not establish the exact "
                    "device pinout or intended topology."
                ),
            )
        )
    return tuple(sorted(findings, key=lambda item: (item.subject.casefold(), item.subject)))
