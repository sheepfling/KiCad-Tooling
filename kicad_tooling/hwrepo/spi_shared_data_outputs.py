"""Review fitted SPI data-output pins that share one schematic net."""

from __future__ import annotations

from .design_lint_spi_same_net_candidate_evidence import (
    SPI_SHARED_DATA_OUTPUT_TYPES,
    SPI_SHARED_DATA_OUTPUTS_RULE_ID,
    SpiSharedDataOutputEndpoint,
    SpiSharedDataOutputsCandidate,
    SpiSharedDataOutputsEvidence,
)
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .return_nets import is_return_like_net_name
from .spi_role_assignments import spi_role_assignment_groups

RULE_ID = SPI_SHARED_DATA_OUTPUTS_RULE_ID


def spi_data_outputs_share_net_candidates(
    observed: NetlistContract,
    *,
    netlist_sha256: Digest | None = None,
) -> tuple[SpiSharedDataOutputsCandidate, ...]:
    """Find unambiguous fitted SPI data-output groups not resolved by ERC.

    Only exact MISO/SDO/CIPO aliases on fitted IC references are considered.
    Native ``input`` pins are receivers and do not count. If two counted pins
    have native ``output`` type, ERC already has a direct conflict to report.
    """
    endpoints_by_net: dict[str, list[SpiSharedDataOutputEndpoint]] = {}
    unsupported_by_net: set[str] = set()
    output_counts_by_net: dict[str, set[str]] = {}
    display_names: dict[str, set[str]] = {}
    for group in spi_role_assignment_groups(observed):
        for assignment in group.roles.get("data_output", ()):
            if len(assignment.nets) != 1:
                continue
            net = assignment.nets[0]
            if not net.strip() or is_return_like_net_name(net):
                continue
            key = net.casefold()
            display_names.setdefault(key, set()).add(net)
            if not assignment.in_component_inventory:
                unsupported_by_net.add(key)
                continue
            if assignment.electrical_type == "input":
                continue
            if assignment.electrical_type not in SPI_SHARED_DATA_OUTPUT_TYPES:
                unsupported_by_net.add(key)
                continue
            endpoints_by_net.setdefault(key, []).append(
                SpiSharedDataOutputEndpoint(group=group, assignment=assignment)
            )
            if assignment.electrical_type == "output":
                output_counts_by_net.setdefault(key, set()).add(assignment.pin.casefold())

    findings: list[SpiSharedDataOutputsCandidate] = []
    for key, endpoints in sorted(endpoints_by_net.items()):
        if (
            key in unsupported_by_net
            or len(display_names.get(key, ())) != 1
            or len(output_counts_by_net.get(key, ())) >= 2
        ):
            continue
        unique_endpoints = {
            (
                endpoint.group.reference,
                endpoint.assignment.pin,
                endpoint.assignment.function,
                endpoint.assignment.electrical_type,
            ): endpoint
            for endpoint in endpoints
        }
        ordered = sorted(
            unique_endpoints.values(),
            key=lambda item: tuple(
                part.casefold()
                for part in (
                    item.group.reference,
                    item.assignment.pin,
                    item.assignment.function,
                    item.assignment.electrical_type,
                )
            ),
        )
        by_reference: dict[str, list[SpiSharedDataOutputEndpoint]] = {}
        for endpoint in ordered:
            by_reference.setdefault(endpoint.reference.casefold(), []).append(endpoint)
        if len(by_reference) < 2 or any(len(items) != 1 for items in by_reference.values()):
            continue

        net = next(iter(display_names[key]))
        source_evidence = SpiSharedDataOutputsEvidence(
            observed=observed,
            netlist_sha256=netlist_sha256,
            endpoints=tuple(ordered),
            net=net,
        )
        findings.append(SpiSharedDataOutputsCandidate.from_source_evidence(source_evidence))
    return tuple(findings)
