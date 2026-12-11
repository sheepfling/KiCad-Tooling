"""Review fitted SPI data-output pins that share one schematic net."""

from __future__ import annotations

from .design_lint_spi_same_net_candidate_evidence import (
    SPI_SHARED_DATA_OUTPUT_TYPES,
    SPI_SHARED_DATA_OUTPUTS_RULE_ID,
    SpiSameNetCandidate,
    SpiSharedDataOutputsEvidence,
)
from .netlist_contract_models import NetlistContract
from .return_nets import is_return_like_net_name
from .spi_role_assignments import (
    SpiRoleAssignmentGroup,
    SpiRolePinAssignment,
    spi_role_assignment_groups,
)

RULE_ID = SPI_SHARED_DATA_OUTPUTS_RULE_ID


def spi_data_outputs_share_net_candidates(
    observed: NetlistContract,
) -> tuple[SpiSameNetCandidate, ...]:
    """Find unambiguous fitted SPI data-output groups not resolved by ERC.

    Only exact MISO/SDO/CIPO aliases on fitted IC references are considered.
    Native ``input`` pins are receivers and do not count. If two counted pins
    have native ``output`` type, ERC already has a direct conflict to report.
    """
    endpoints_by_net: dict[str, list[tuple[str, SpiRolePinAssignment]]] = {}
    unsupported_by_net: set[str] = set()
    output_counts_by_net: dict[str, set[str]] = {}
    display_names: dict[str, set[str]] = {}
    groups_by_net: dict[str, list[SpiRoleAssignmentGroup]] = {}
    for group in spi_role_assignment_groups(observed):
        for endpoint in group.roles.get("data_output", ()):
            if len(endpoint.nets) != 1:
                continue
            net = endpoint.nets[0]
            if not net.strip() or is_return_like_net_name(net):
                continue
            key = net.casefold()
            display_names.setdefault(key, set()).add(net)
            groups = groups_by_net.setdefault(key, [])
            if group not in groups:
                groups.append(group)
            if not endpoint.in_component_inventory:
                unsupported_by_net.add(key)
                continue
            electrical_type = endpoint.electrical_type
            if electrical_type == "input":
                continue
            if electrical_type not in SPI_SHARED_DATA_OUTPUT_TYPES:
                unsupported_by_net.add(key)
                continue
            endpoints_by_net.setdefault(key, []).append((group.reference, endpoint))
            if electrical_type == "output":
                output_counts_by_net.setdefault(key, set()).add(endpoint.pin.casefold())

    findings: list[SpiSameNetCandidate] = []
    for key, endpoints in sorted(endpoints_by_net.items()):
        if (
            key in unsupported_by_net
            or len(display_names.get(key, ())) != 1
            or len(output_counts_by_net.get(key, ())) >= 2
        ):
            continue
        ordered = sorted(
            set(endpoints),
            key=lambda item: tuple(
                part.casefold()
                for part in (
                    item[0],
                    item[1].pin,
                    item[1].function,
                    item[1].electrical_type,
                )
            ),
        )
        by_reference: dict[str, list[tuple[str, SpiRolePinAssignment]]] = {}
        for endpoint in ordered:
            by_reference.setdefault(endpoint[0].casefold(), []).append(endpoint)
        if len(by_reference) < 2 or any(len(items) != 1 for items in by_reference.values()):
            continue

        net = next(iter(display_names[key]))
        references = tuple(
            sorted((items[0][0] for items in by_reference.values()), key=str.casefold)
        )
        pins = tuple(sorted((item[1].pin for item in ordered), key=str.casefold))
        electrical_types = tuple(
            sorted((item[1].electrical_type for item in ordered), key=str.casefold)
        )
        source_evidence = SpiSharedDataOutputsEvidence(
            observed=observed,
            groups=tuple(groups_by_net[key]),
            net=net,
        )
        findings.append(
            SpiSameNetCandidate.from_source_evidence(
                source_evidence,
                subject=f"{', '.join(references)}: SPI data-output pins share {net}",
                message=(
                    f"Fitted IC SPI MISO/SDO/CIPO pins {', '.join(pins)} share one schematic net "
                    f"({net}) with native pin types {', '.join(electrical_types)}. Review whether "
                    "the shared data path is intentional. Tri-state and other shared-bus designs "
                    "can be valid; pin-function names do not prove bus membership or driver behavior."
                ),
            )
        )
    return tuple(findings)
