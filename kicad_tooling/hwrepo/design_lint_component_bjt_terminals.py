"""Review supported BJT terminal pairs assigned to one schematic net."""

from __future__ import annotations

from collections.abc import Iterator, Mapping

from .casefold_mapping_lookup import casefolded_unique_index
from .component_bjt_symbols import BjtPinRoleNumbers, basic_bjt_role_numbers
from .design_lint_component_terminal_candidate_evidence import (
    ComponentTerminalCandidate,
    ComponentTerminalSameNetEvidence,
)
from .netlist_contract_models import NetlistContract

COLLECTOR_EMITTER_RULE_ID = "component.bjt_collector_emitter_same_net"
BASE_EMITTER_RULE_ID = "component.bjt_base_emitter_same_net"
BASE_COLLECTOR_RULE_ID = "component.bjt_base_collector_same_net"


def _fitted_bjt_role_mappings(
    observed: NetlistContract,
) -> Iterator[tuple[str, str, BjtPinRoleNumbers, Mapping[str, list[str]]]]:
    fitted = {reference.casefold() for reference in observed.components}
    dnp = {reference.casefold() for reference in observed.dnp_components}
    inventories = casefolded_unique_index(observed.component_pin_numbers)
    functions = casefolded_unique_index(observed.pin_functions)
    symbols = casefolded_unique_index(observed.component_symbols)
    nets_by_pin: dict[str, list[str]] = {}
    for net, pins in observed.nets.items():
        for pin in pins:
            nets_by_pin.setdefault(pin.casefold(), []).append(net)

    for reference, symbol in sorted(
        observed.component_symbols.items(), key=lambda item: (item[0].casefold(), item[0])
    ):
        reference_key = reference.casefold()
        if (
            reference_key not in fitted
            or reference_key in dnp
            or symbols.get(reference_key) != symbol
        ):
            continue
        roles = basic_bjt_role_numbers(
            reference,
            symbol,
            inventories.get(reference_key, ()),
            functions,
        )
        if roles is not None:
            yield reference, symbol, roles, nets_by_pin


def bjts_with_collector_emitter_on_same_net(
    observed: NetlistContract,
) -> tuple[ComponentTerminalCandidate, ...]:
    """Review fitted, supported basic BJTs with collector and emitter on one net."""
    findings: list[ComponentTerminalCandidate] = []
    for reference, symbol, roles, nets_by_pin in _fitted_bjt_role_mappings(observed):
        collector_pin = f"{reference}.{roles.collector}"
        emitter_pin = f"{reference}.{roles.emitter}"
        collector_nets = nets_by_pin.get(collector_pin.casefold(), ())
        emitter_nets = nets_by_pin.get(emitter_pin.casefold(), ())
        if len(collector_nets) != 1 or len(emitter_nets) != 1:
            continue
        collector_net, emitter_net = collector_nets[0], emitter_nets[0]
        if collector_net.casefold() != emitter_net.casefold():
            continue

        family = symbol.casefold().rsplit(":", 1)[-1].removeprefix("q_").split("_", 1)[0]
        findings.append(
            ComponentTerminalCandidate.from_source_evidence(
                ComponentTerminalSameNetEvidence(
                    rule_id=COLLECTOR_EMITTER_RULE_ID,
                    component_kind="bjt",
                    reference=reference,
                    symbol=symbol,
                    device_type=family,
                    first_pin=collector_pin,
                    first_net=collector_net,
                    second_pin=emitter_pin,
                    second_net=emitter_net,
                ),
                subject=f"{reference}: BJT collector and emitter share one schematic net",
                message=(
                    "The native schematic assigns this supported BJT's collector and emitter to "
                    "the same net, bypassing its controllable conduction path in the netlist. "
                    "Review whether the assignment is intentional. This prompt does not prove "
                    "a defect or establish PCB copper continuity or physical behavior."
                ),
            )
        )
    return tuple(findings)


def bjts_with_base_emitter_on_same_net(
    observed: NetlistContract,
) -> tuple[ComponentTerminalCandidate, ...]:
    """Review fitted, supported basic BJTs with base and emitter on one net."""
    findings: list[ComponentTerminalCandidate] = []
    for reference, symbol, roles, nets_by_pin in _fitted_bjt_role_mappings(observed):
        base_pin = f"{reference}.{roles.base}"
        emitter_pin = f"{reference}.{roles.emitter}"
        base_nets = nets_by_pin.get(base_pin.casefold(), ())
        emitter_nets = nets_by_pin.get(emitter_pin.casefold(), ())
        if len(base_nets) != 1 or len(emitter_nets) != 1:
            continue
        base_net, emitter_net = base_nets[0], emitter_nets[0]
        if base_net.casefold() != emitter_net.casefold():
            continue

        family = symbol.casefold().rsplit(":", 1)[-1].removeprefix("q_").split("_", 1)[0]
        findings.append(
            ComponentTerminalCandidate.from_source_evidence(
                ComponentTerminalSameNetEvidence(
                    rule_id=BASE_EMITTER_RULE_ID,
                    component_kind="bjt",
                    reference=reference,
                    symbol=symbol,
                    device_type=family,
                    first_pin=base_pin,
                    first_net=base_net,
                    second_pin=emitter_pin,
                    second_net=emitter_net,
                ),
                subject=f"{reference}: BJT base and emitter share one schematic net",
                message=(
                    "The native schematic assigns this supported BJT's base and emitter to "
                    "the same net, bypassing the base-emitter junction in the netlist. "
                    "Review whether the assignment is intentional. This prompt does not "
                    "prove a defect or establish PCB copper continuity or physical behavior."
                ),
            )
        )
    return tuple(findings)


def bjts_with_base_collector_on_same_net(
    observed: NetlistContract,
) -> tuple[ComponentTerminalCandidate, ...]:
    """Review fitted, supported basic BJTs with base and collector on one net."""
    findings: list[ComponentTerminalCandidate] = []
    for reference, symbol, roles, nets_by_pin in _fitted_bjt_role_mappings(observed):
        base_pin = f"{reference}.{roles.base}"
        collector_pin = f"{reference}.{roles.collector}"
        base_nets = nets_by_pin.get(base_pin.casefold(), ())
        collector_nets = nets_by_pin.get(collector_pin.casefold(), ())
        if len(base_nets) != 1 or len(collector_nets) != 1:
            continue
        base_net, collector_net = base_nets[0], collector_nets[0]
        if base_net.casefold() != collector_net.casefold():
            continue

        family = symbol.casefold().rsplit(":", 1)[-1].removeprefix("q_").split("_", 1)[0]
        findings.append(
            ComponentTerminalCandidate.from_source_evidence(
                ComponentTerminalSameNetEvidence(
                    rule_id=BASE_COLLECTOR_RULE_ID,
                    component_kind="bjt",
                    reference=reference,
                    symbol=symbol,
                    device_type=family,
                    first_pin=base_pin,
                    first_net=base_net,
                    second_pin=collector_pin,
                    second_net=collector_net,
                ),
                subject=f"{reference}: BJT base and collector share one schematic net",
                message=(
                    "The native schematic assigns this supported BJT's base and collector to "
                    "the same net. This can be an intentional diode-connected configuration; "
                    "review whether it matches the intended design. The prompt does not prove "
                    "a defect or establish PCB copper continuity or physical behavior."
                ),
            )
        )
    return tuple(findings)
