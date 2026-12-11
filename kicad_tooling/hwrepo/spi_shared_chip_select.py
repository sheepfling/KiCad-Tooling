"""Review fitted SPI device inputs that share one chip-select net."""

from __future__ import annotations

from .design_lint_spi_same_net_candidate_evidence import (
    SPI_SHARED_CHIP_SELECT_RULE_ID,
    SpiSameNetCandidate,
    SpiSharedChipSelectInputsEvidence,
)
from .netlist_contract_models import NetlistContract
from .spi_role_assignments import (
    SpiRoleAssignmentGroup,
    SpiRolePinAssignment,
    spi_role_assignment_groups,
)

RULE_ID = SPI_SHARED_CHIP_SELECT_RULE_ID


def spi_chip_select_inputs_share_net_candidates(
    observed: NetlistContract,
) -> tuple[SpiSameNetCandidate, ...]:
    """Find multiple fitted IC chip-select inputs assigned to one exact net.

    Only native input-typed pins with bounded SPI chip-select functions count.
    Driver pins are retained only to suppress groups that already contain two
    native output pins, which ERC can classify independently.
    """
    inputs_by_net: dict[str, list[tuple[str, SpiRolePinAssignment]]] = {}
    outputs_by_net: dict[str, set[str]] = {}
    display_names: dict[str, set[str]] = {}
    groups_by_net: dict[str, list[SpiRoleAssignmentGroup]] = {}
    for group in spi_role_assignment_groups(observed):
        for endpoint in group.roles.get("chip_select", ()):
            if not endpoint.in_component_inventory or len(endpoint.nets) != 1:
                continue
            net = endpoint.nets[0]
            if not net.strip():
                continue
            key = net.casefold()
            display_names.setdefault(key, set()).add(net)
            groups = groups_by_net.setdefault(key, [])
            if group not in groups:
                groups.append(group)
            if endpoint.electrical_type == "input":
                inputs_by_net.setdefault(key, []).append((group.reference, endpoint))
            elif endpoint.electrical_type == "output":
                outputs_by_net.setdefault(key, set()).add(endpoint.pin.casefold())

    findings: list[SpiSameNetCandidate] = []
    for key, endpoints in sorted(inputs_by_net.items()):
        if len(display_names.get(key, ())) != 1 or len(outputs_by_net.get(key, ())) >= 2:
            continue
        ordered = sorted(
            set(endpoints),
            key=lambda item: tuple(
                part.casefold() for part in (item[0], item[1].pin, item[1].function)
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
        source_evidence = SpiSharedChipSelectInputsEvidence(
            observed=observed,
            groups=tuple(groups_by_net[key]),
            net=net,
        )
        findings.append(
            SpiSameNetCandidate.from_source_evidence(
                source_evidence,
                subject=f"{', '.join(references)}: SPI chip-select inputs share {net}",
                message=(
                    f"Fitted IC chip-select input pins {', '.join(pins)} share one schematic net "
                    f"({net}). Review whether selecting these devices together is intentional. "
                    "Shared chip-select wiring can be deliberate; native function names do not "
                    "prove polarity, device role, or required bus topology."
                ),
            )
        )
    return tuple(findings)
