"""Review connector returns assigned to recognized protocol-signal nets."""

from __future__ import annotations

from collections import defaultdict

from .connector_coverage_models import ConnectorCoverageReport
from .connector_identity import connector_candidate_references, is_return_function
from .connector_return_signal_net_candidate_evidence import (
    ConnectorProtocolSignalRoleEvidence,
    ConnectorReturnProtocolSignalCandidate,
    ConnectorReturnProtocolSignalSource,
    connector_mapped_return_signal_nets,
    protocol_signal_role,
)
from .design_lint_types import Candidate
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import netlist_pin_net_index


def return_pin_protocol_signal_net_candidates(
    observed: NetlistContract,
    *,
    connector_coverage: ConnectorCoverageReport | None = None,
    reviewed_connector_references: tuple[str, ...] = (),
    netlist_sha256: Digest | None = None,
) -> tuple[Candidate, ...]:
    """Prompt when a fitted connector return shares a net with a recognized signal role.

    The finding is a review hint. It does not establish that the native return
    role is correct or that the signal must remain separate from the return.
    """
    connector_references = {
        reference.casefold()
        for reference in connector_candidate_references(observed, reviewed_connector_references)
    }
    dnp_references = {reference.casefold() for reference in observed.dnp_components}
    pin_nets = netlist_pin_net_index(observed)

    covered_mapped_nets = connector_mapped_return_signal_nets(observed, connector_coverage)
    return_pins_by_net: dict[str, set[str]] = defaultdict(set)
    signal_roles_by_net: dict[str, dict[str, ConnectorProtocolSignalRoleEvidence]] = defaultdict(
        dict
    )
    for pin, function in sorted(observed.pin_functions.items()):
        reference, separator, _number = pin.rpartition(".")
        if (
            not separator
            or reference.casefold() in dnp_references
            or reference not in observed.component_symbols
        ):
            continue
        assigned_nets = pin_nets.get(pin.casefold(), frozenset())
        if len(assigned_nets) != 1:
            continue
        net = next(iter(assigned_nets))
        if reference.casefold() in connector_references and is_return_function(function):
            return_pins_by_net[net].add(pin)
        role = protocol_signal_role(function, reference, connector_references, observed)
        if role is not None:
            signal_roles_by_net[net][pin] = ConnectorProtocolSignalRoleEvidence(
                pin=pin,
                native_function=function,
                protocol_role=role,
            )

    findings: list[ConnectorReturnProtocolSignalCandidate] = []
    for net in sorted(return_pins_by_net.keys() & signal_roles_by_net.keys()):
        if net in covered_mapped_nets:
            continue
        returns = tuple(sorted(return_pins_by_net[net], key=str.casefold))
        signal_roles = tuple(
            signal_roles_by_net[net][pin]
            for pin in sorted(signal_roles_by_net[net], key=str.casefold)
        )
        findings.append(
            ConnectorReturnProtocolSignalCandidate.from_source_evidence(
                ConnectorReturnProtocolSignalSource(
                    observed=observed,
                    connector_coverage=connector_coverage,
                    reviewed_connector_references=reviewed_connector_references,
                    netlist_sha256=netlist_sha256,
                    assigned_net=net,
                    return_pins=returns,
                    signal_roles=signal_roles,
                )
            )
        )
    return tuple(findings)
