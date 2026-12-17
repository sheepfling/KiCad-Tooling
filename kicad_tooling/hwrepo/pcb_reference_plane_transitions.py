"""Project-scoped review of mapped routes spanning adjacent reference nets."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from fractions import Fraction

from .design_lint_finding_models import DesignLintRuleOverride
from .design_lint_pcb_coverage_common import PcbRuleMode
from .pcb_reference_plane_models import (
    PcbReferencePlaneCoverageEntry,
    PcbReferencePlaneMap,
    PcbReferencePlaneTransitionTrack,
)


@dataclass(frozen=True, slots=True)
class PcbReferencePlaneTransitionCase:
    """One connected mapped route with expected and alternate plane coverage."""

    signal_layer: str | None
    reference_layer: str | None
    track_uuids: tuple[str, ...]
    alternate_reference_net: str | None
    expected_coverage_nm: Fraction
    alternate_coverage_nm: Fraction
    minimum_aggregate_coverage_um: int
    issues: tuple[str, ...] = ()


def pcb_reference_plane_transition_enabled(
    reference_plane_map: PcbReferencePlaneMap | None,
    mode: PcbRuleMode,
) -> bool:
    """Return whether a mapped project requirement opts into transition review."""
    return (
        reference_plane_map is not None
        and mode != "off"
        and any(
            item.transition_minimum_aggregate_coverage_um is not None
            for item in reference_plane_map.requirements
        )
    )


def pcb_reference_plane_scan_policy(
    reference_plane_map: PcbReferencePlaneMap | None,
    overrides: Mapping[str, DesignLintRuleOverride],
) -> tuple[PcbRuleMode, PcbRuleMode, bool]:
    """Resolve reference-plane modes and whether the native scan can be skipped."""
    reference_override = overrides.get("pcb.reference_plane_coverage")
    reference_mode = "review" if reference_override is None else reference_override.mode
    transition_override = overrides.get("pcb.reference_plane_net_transition")
    transition_mode = "review" if transition_override is None else transition_override.mode
    disabled = reference_plane_map is None or (
        reference_mode == "off"
        and not pcb_reference_plane_transition_enabled(reference_plane_map, transition_mode)
    )
    return reference_mode, transition_mode, disabled


def _connected_components(
    tracks: tuple[PcbReferencePlaneTransitionTrack, ...],
) -> tuple[tuple[PcbReferencePlaneTransitionTrack, ...], ...]:
    """Build disjoint components from the track-level contact relation."""
    by_id = {item.track_uuid.casefold(): item for item in tracks}
    neighbors: dict[str, set[str]] = {key: set() for key in by_id}
    for key, item in by_id.items():
        for identity in item.connected_track_uuids:
            contact = identity.casefold()
            if contact not in by_id:
                continue
            neighbors[key].add(contact)
            neighbors[contact].add(key)
    remaining = set(by_id)
    components: list[tuple[PcbReferencePlaneTransitionTrack, ...]] = []
    while remaining:
        pending = [min(remaining)]
        found: set[str] = set()
        while pending:
            current = pending.pop()
            if current in found:
                continue
            found.add(current)
            pending.extend(sorted(neighbors[current] - found, reverse=True))
        remaining.difference_update(found)
        components.append(tuple(by_id[item] for item in sorted(found)))
    return tuple(components)


def _aggregate_coverage_nm(
    tracks: Iterable[PcbReferencePlaneTransitionTrack],
) -> dict[str, tuple[str, Fraction]]:
    coverage: dict[str, tuple[str, Fraction]] = {}
    for track in tracks:
        if track.segment_length_nm is None:
            continue
        for item in track.net_coverages:
            key = item.net.casefold()
            previous_name, previous_length = coverage.get(key, (item.net, Fraction()))
            length = Fraction(
                track.segment_length_nm * item.covered_fraction_numerator,
                item.covered_fraction_denominator,
            )
            coverage[key] = (previous_name, previous_length + length)
    return coverage


def pcb_reference_plane_transition_cases(
    entry: PcbReferencePlaneCoverageEntry,
) -> tuple[PcbReferencePlaneTransitionCase, ...]:
    """Find opted-in connected routes with enough fill from two reference nets.

    Coverage is summed over each connected component of mapped native track items.
    Contacts are treated as an undirected relation because each endpoint stores
    its own view of a shared track contact. A contact outside the mapped evidence
    is an incomplete review case. A branched component can combine fill along
    separate branches, so these cases do not assert a local plane transition or
    electrical fault.
    """
    minimum_um = entry.transition_minimum_aggregate_coverage_um
    if minimum_um is None:
        return ()
    minimum_nm = minimum_um * 1000
    groups: dict[tuple[str, str], list[PcbReferencePlaneTransitionTrack]] = {}
    for track in entry.transition_tracks:
        key = (track.signal_layer.casefold(), track.reference_layer.casefold())
        groups.setdefault(key, []).append(track)

    cases: list[PcbReferencePlaneTransitionCase] = []
    incomplete_by_layer: dict[tuple[str, str], list[PcbReferencePlaneTransitionTrack]] = {}
    for key, tracks in sorted(groups.items()):
        signal_layer = tracks[0].signal_layer
        reference_layer = tracks[0].reference_layer
        by_id = {item.track_uuid.casefold(): item for item in tracks}
        unresolved_contacts = tuple(
            sorted(
                {
                    (item.track_uuid, contact)
                    for item in tracks
                    for contact in item.connected_track_uuids
                    if contact.casefold() not in by_id
                },
                key=lambda pair: (pair[0].casefold(), pair[1].casefold()),
            )
        )
        if unresolved_contacts:
            cases.append(
                PcbReferencePlaneTransitionCase(
                    signal_layer=signal_layer,
                    reference_layer=reference_layer,
                    track_uuids=tuple(
                        sorted(
                            {source for source, _contact in unresolved_contacts}, key=str.casefold
                        )
                    ),
                    alternate_reference_net=None,
                    expected_coverage_nm=Fraction(),
                    alternate_coverage_nm=Fraction(),
                    minimum_aggregate_coverage_um=minimum_um,
                    issues=tuple(
                        f"Track {source} reports an unmapped track contact {contact} "
                        f"on {signal_layer}/{reference_layer}"
                        for source, contact in unresolved_contacts
                    ),
                )
            )
        for component in _connected_components(tuple(tracks)):
            component_issues = tuple(
                sorted({item.issue for item in component if item.issue}, key=str.casefold)
            )
            incomplete_by_layer.setdefault(key, []).extend(
                item for item in component if item.issue is not None
            )
            observed = _aggregate_coverage_nm(component)
            expected = observed.get(
                entry.reference_net.casefold(), (entry.reference_net, Fraction())
            )
            if expected[1] < minimum_nm:
                continue
            component_ids = tuple(sorted((item.track_uuid for item in component), key=str.casefold))
            for net_key, (alternate_name, alternate_length) in sorted(observed.items()):
                if net_key == entry.reference_net.casefold() or alternate_length < minimum_nm:
                    continue
                cases.append(
                    PcbReferencePlaneTransitionCase(
                        signal_layer=signal_layer,
                        reference_layer=reference_layer,
                        track_uuids=component_ids,
                        alternate_reference_net=alternate_name,
                        expected_coverage_nm=expected[1],
                        alternate_coverage_nm=alternate_length,
                        minimum_aggregate_coverage_um=minimum_um,
                        issues=component_issues,
                    )
                )

    for tracks in incomplete_by_layer.values():
        if not tracks:
            continue
        cases.append(
            PcbReferencePlaneTransitionCase(
                signal_layer=tracks[0].signal_layer,
                reference_layer=tracks[0].reference_layer,
                track_uuids=tuple(sorted({item.track_uuid for item in tracks}, key=str.casefold)),
                alternate_reference_net=None,
                expected_coverage_nm=Fraction(),
                alternate_coverage_nm=Fraction(),
                minimum_aggregate_coverage_um=minimum_um,
                issues=tuple(
                    sorted({item.issue for item in tracks if item.issue}, key=str.casefold)
                ),
            )
        )
    represented_issues = {
        track.issue for track in entry.transition_tracks if track.issue is not None
    }
    unreported_issues = tuple(
        sorted(set(entry.transition_issues) - represented_issues, key=str.casefold)
    )
    if unreported_issues:
        cases.append(
            PcbReferencePlaneTransitionCase(
                signal_layer=None,
                reference_layer=None,
                track_uuids=(),
                alternate_reference_net=None,
                expected_coverage_nm=Fraction(),
                alternate_coverage_nm=Fraction(),
                minimum_aggregate_coverage_um=minimum_um,
                issues=unreported_issues,
            )
        )
    return tuple(
        sorted(
            cases,
            key=lambda item: (
                item.signal_layer or "",
                item.reference_layer or "",
                item.alternate_reference_net or "",
                item.track_uuids,
                item.issues,
            ),
        )
    )
