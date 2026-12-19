"""Review connector returns assigned to native protocol-signal nets."""

from __future__ import annotations

from collections import defaultdict

from .casefold_mapping_lookup import casefolded_unique_index
from .connector_coverage_models import ConnectorCoverageReport
from .connector_identity import connector_candidate_references, is_return_function
from .connector_return_signal_roles import connector_return_protocol_signal_role
from .design_lint_connector_return_signal_net_candidate_evidence import (
    ConnectorReturnProtocolSignalEvidence,
    ConnectorReturnSignalNetCandidate,
    ConnectorReturnSignalNetEvidence,
    mapped_connector_return_signal_nets,
)
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract


def return_pin_protocol_signal_net_candidates(
    observed: NetlistContract,
    *,
    connector_coverage: ConnectorCoverageReport | None = None,
    reviewed_connector_references: tuple[str, ...] = (),
) -> tuple[ConnectorReturnSignalNetCandidate, ...]:
    """Prompt when a fitted connector return shares a net with a recognized signal role.

    The finding is a review hint. It does not establish that the native return
    role is correct or that the signal must remain separate from the return.
    """
    connector_references = {
        reference.casefold()
        for reference in connector_candidate_references(observed, reviewed_connector_references)
    }
    dnp_references = {reference.casefold() for reference in observed.dnp_components}
    symbols = casefolded_unique_index(observed.component_symbols)
    functions = casefolded_unique_index(observed.pin_functions)
    reliable = reliable_native_pin_assignments(observed, exact_net_names=True)
    pin_nets: dict[str, set[str]] = defaultdict(set)
    for net, pins in observed.nets.items():
        for pin in pins:
            pin_nets[pin.casefold()].add(net)

    covered_mapped_nets = mapped_connector_return_signal_nets(observed, connector_coverage)
    return_pins_by_net: dict[str, set[str]] = defaultdict(set)
    signal_roles_by_net: dict[str, dict[str, tuple[str, str]]] = defaultdict(dict)
    for pin, function in sorted(observed.pin_functions.items()):
        reference, separator, _number = pin.rpartition(".")
        if (
            not separator
            or reference.casefold() in dnp_references
            or reference not in observed.component_symbols
            or reference.casefold() not in symbols
            or functions.get(pin.casefold()) != function
        ):
            continue
        assigned_nets = pin_nets.get(pin.casefold(), set())
        if len(assigned_nets) != 1 or reliable.get(pin.casefold()) not in assigned_nets:
            continue
        net = next(iter(assigned_nets))
        if reference.casefold() in connector_references and is_return_function(function):
            return_pins_by_net[net].add(pin)
        role = connector_return_protocol_signal_role(
            function, reference, connector_references, observed
        )
        if role is not None:
            signal_roles_by_net[net][pin] = (function, role)

    findings: list[ConnectorReturnSignalNetCandidate] = []
    for net in sorted(return_pins_by_net.keys() & signal_roles_by_net.keys()):
        if net in covered_mapped_nets:
            continue
        returns = tuple(sorted(return_pins_by_net[net], key=str.casefold))
        signals = signal_roles_by_net[net]
        signal_pins = tuple(sorted(signals, key=str.casefold))
        source_evidence = ConnectorReturnSignalNetEvidence(
            observed=observed,
            connector_coverage=connector_coverage,
            reviewed_connector_references=reviewed_connector_references,
            assigned_net=net,
            return_pins=returns,
            signal_roles=tuple(
                ConnectorReturnProtocolSignalEvidence(
                    pin=pin,
                    native_function=signals[pin][0],
                    protocol_role=signals[pin][1],
                )
                for pin in signal_pins
            ),
        )
        findings.append(
            ConnectorReturnSignalNetCandidate.from_source_evidence(
                source_evidence,
                message=(
                    "A fitted connector return contact shares one schematic net with a pin whose "
                    "native function identifies a supported protocol signal. Review the approved "
                    "pinout and intended connection. Native function text is a review clue; this "
                    "check does not establish the pinout, required isolation, PCB copper path, "
                    "or off-board behavior."
                ),
            )
        )
    return tuple(findings)
