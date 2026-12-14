"""Evaluate project-mapped transformer pin groups against a native netlist."""

from __future__ import annotations

from dataclasses import dataclass

from .casefold_mapping_lookup import lookup_unique_casefold
from .component_transformer_winding_map_models import (
    TransformerWindingMap,
    TransformerWindingMapRequirement,
)
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract


@dataclass(frozen=True, slots=True)
class TransformerWindingMapIssue:
    """One exact map/source mismatch for a configured transformer."""

    requirement_id: str
    messages: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class TransformerWindingNetOverlap:
    """One native net assigned to pins from more than one mapped side."""

    requirement_id: str
    net: str
    sides: tuple[str, ...]
    pin_assignments: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class TransformerWindingMapEvaluation:
    """Deterministic results for one authored map entry."""

    issues: tuple[TransformerWindingMapIssue, ...]
    overlaps: tuple[TransformerWindingNetOverlap, ...]


def evaluate_transformer_winding_map_entry(
    requirement: TransformerWindingMapRequirement,
    observed: NetlistContract,
) -> TransformerWindingMapEvaluation:
    """Check exact component/pin identity, then find nets shared across sides."""
    component = lookup_unique_casefold(observed.components, requirement.reference)
    symbol = lookup_unique_casefold(observed.component_symbols, requirement.reference)
    inventory = lookup_unique_casefold(observed.component_pin_numbers, requirement.reference)
    issues: list[str] = []
    if component is None:
        issues.append(f"{requirement.reference} is absent or ambiguous in the native netlist")
    else:
        if component.value != requirement.expected_value:
            issues.append(
                f"{requirement.reference} value is {component.value!r}; "
                f"expected {requirement.expected_value!r}"
            )
        if component.footprint != requirement.expected_footprint:
            issues.append(
                f"{requirement.reference} footprint is {component.footprint or '<empty>'!r}; "
                f"expected {requirement.expected_footprint!r}"
            )
        if component.part_id is None or component.part_id.casefold() != (
            requirement.expected_part_id.casefold()
        ):
            issues.append(
                f"{requirement.reference} PART_ID is {component.part_id or '<missing>'!r}; "
                f"expected {requirement.expected_part_id!r}"
            )
    if symbol != requirement.expected_symbol:
        issues.append(
            f"{requirement.reference} symbol is {symbol or '<unknown>'!r}; "
            f"expected {requirement.expected_symbol!r}"
        )
    if requirement.reference.casefold() in {
        reference.casefold() for reference in observed.dnp_components
    }:
        issues.append(f"{requirement.reference} is marked DNP but the map requires it fitted")

    expected_pins = {pin.number.casefold(): pin for side in requirement.sides for pin in side.pins}
    if inventory is None:
        issues.append(f"{requirement.reference} native pin inventory is unavailable or ambiguous")
    elif len(inventory) != len(expected_pins) or {
        str(number).casefold() for number in inventory
    } != set(expected_pins):
        issues.append(
            f"{requirement.reference} native pin inventory differs from the complete winding map"
        )

    assigned_nets: dict[str, tuple[str, ...]] = {}
    for expected in expected_pins.values():
        pin_ref = f"{requirement.reference}.{expected.number}"
        actual_function = lookup_unique_casefold(observed.pin_functions, pin_ref)
        actual_type = lookup_unique_casefold(observed.pin_electrical_types, pin_ref)
        if actual_function != expected.function:
            issues.append(
                f"{pin_ref} function is {actual_function or '<missing>'!r}; "
                f"expected {expected.function!r}"
            )
        if actual_type is None or actual_type.casefold() != expected.electrical_type.casefold():
            issues.append(
                f"{pin_ref} electrical type is {actual_type or '<missing>'!r}; "
                f"expected {expected.electrical_type!r}"
            )
        assigned_nets[expected.number.casefold()] = tuple(
            sorted(
                (
                    net
                    for net, pins in observed.nets.items()
                    if any(pin.casefold() == pin_ref.casefold() for pin in pins)
                ),
                key=lambda item: (item.casefold(), item),
            )
        )
        if len(assigned_nets[expected.number.casefold()]) != 1:
            actual = assigned_nets[expected.number.casefold()]
            label = ", ".join(actual) if actual else "unconnected"
            issues.append(f"{pin_ref} has {len(actual)} native net assignments: {label}")

    if issues:
        return TransformerWindingMapEvaluation(
            issues=(
                TransformerWindingMapIssue(
                    requirement_id=requirement.id,
                    messages=tuple(sorted(set(issues), key=lambda item: (item.casefold(), item))),
                ),
            ),
            overlaps=(),
        )

    nets_by_side: dict[str, dict[str, str]] = {}
    for side in requirement.sides:
        nets_by_side[side.id] = {
            next(iter(assigned_nets[pin.number.casefold()])): pin.number for pin in side.pins
        }
    # Keep original net spelling while grouping case-insensitively as KiCad does.
    names_by_normalized: dict[str, str] = {}
    for net in sorted(
        {name for side_nets in nets_by_side.values() for name in side_nets},
        key=lambda item: (item.casefold(), item),
    ):
        names_by_normalized.setdefault(net.casefold(), net)
    overlaps: list[TransformerWindingNetOverlap] = []
    for normalized_net, display_net in names_by_normalized.items():
        sides_with_net = tuple(
            side.id
            for side in sorted(requirement.sides, key=lambda item: (item.id.casefold(), item.id))
            if any(net.casefold() == normalized_net for net in nets_by_side[side.id])
        )
        if len(sides_with_net) < 2:
            continue
        assignments = tuple(
            sorted(
                (
                    f"{requirement.reference}.{pin.number} ({side.id}) -> {display_net}"
                    for side in requirement.sides
                    for pin in side.pins
                    if assigned_nets[pin.number.casefold()][0].casefold() == normalized_net
                ),
                key=lambda item: (item.casefold(), item),
            )
        )
        overlaps.append(
            TransformerWindingNetOverlap(
                requirement_id=requirement.id,
                net=display_net,
                sides=sides_with_net,
                pin_assignments=assignments,
            )
        )
    return TransformerWindingMapEvaluation(
        issues=(),
        overlaps=tuple(sorted(overlaps, key=lambda item: (item.net.casefold(), item.net))),
    )


def transformer_winding_map_mismatch_candidates(
    observed: NetlistContract,
    winding_map: TransformerWindingMap | None,
) -> tuple[Candidate, ...]:
    """Prompt when an exact authored transformer map is stale or incomplete."""
    if winding_map is None:
        return ()
    from .design_lint_component_transformer_map_candidate_evidence import (
        TransformerWindingMapCandidate,
        TransformerWindingMapFindingEvidence,
    )

    findings: list[Candidate] = []
    for requirement in winding_map.requirements:
        result = evaluate_transformer_winding_map_entry(requirement, observed)
        if not result.issues:
            continue
        source = TransformerWindingMapFindingEvidence(
            observed=observed,
            winding_map=winding_map,
            requirement_id=requirement.id,
            issue=result.issues[0],
        )
        findings.append(
            TransformerWindingMapCandidate.from_source_evidence(
                source,
                subject=f"{requirement.reference}: transformer winding map needs refresh",
                message=(
                    f"The project-authored transformer winding map {requirement.id!r} does not "
                    f"match the source-bound native netlist: {'; '.join(result.issues[0].messages)}. "
                    "Review the exact part and pin inventory, then update the map before relying "
                    "on its cross-side net review."
                ),
            )
        )
    return tuple(sorted(findings, key=lambda item: (item.rule_id, item.subject)))


def mapped_transformer_winding_groups_share_net_candidates(
    observed: NetlistContract,
    winding_map: TransformerWindingMap | None,
) -> tuple[Candidate, ...]:
    """Review native nets assigned to pins from multiple mapped sides."""
    if winding_map is None:
        return ()
    from .design_lint_component_transformer_map_candidate_evidence import (
        TransformerWindingMapCandidate,
        TransformerWindingMapFindingEvidence,
    )

    findings: list[Candidate] = []
    for requirement in winding_map.requirements:
        result = evaluate_transformer_winding_map_entry(requirement, observed)
        if result.issues:
            continue
        for overlap in result.overlaps:
            source = TransformerWindingMapFindingEvidence(
                observed=observed,
                winding_map=winding_map,
                requirement_id=requirement.id,
                overlap=overlap,
            )
            findings.append(
                TransformerWindingMapCandidate.from_source_evidence(
                    source,
                    subject=(
                        f"{requirement.reference}: mapped sides {' / '.join(overlap.sides)} "
                        f"share {overlap.net}"
                    ),
                    message=(
                        f"The project-mapped winding sides of {requirement.reference} share the "
                        f"native net {overlap.net}. Review whether this cross-side connection is "
                        "intentional. The map does not assert that sides must be isolated or "
                        "establish transformer operation, isolation suitability, physical "
                        "connectivity, PCB copper continuity, or assembly state."
                    ),
                )
            )
    return tuple(sorted(findings, key=lambda item: (item.rule_id, item.subject)))
