"""Review short narrow-width islands in simple native PCB track chains."""

from __future__ import annotations

from dataclasses import dataclass
from math import isqrt
from pathlib import Path

from .design_lint_pcb_coverage_common import PcbGeometrySourceEvidence, map_sha256
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .pcb_connectivity_observations import PcbTrackObservation
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_track_width_consistency_models import PcbTrackWidthConsistencyMap
from .project_models import ProjectConfig
from .source_state_models import SourceHashInventory

RULE_ID: DesignLintRuleId = "pcb.track_width_island_review"
SUPPORTED_TRACK_WIDTH_ISLAND_KICAD_VERSIONS = frozenset({"10.0.0", "10.0.5"})


@dataclass(frozen=True, slots=True)
class _Endpoint:
    point_nm: tuple[int, int]
    pads: tuple[str, ...]
    vias: tuple[str, ...]
    tracks: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class PcbTrackWidthIslandMeasurement:
    """One short constant-width run between two wider simple track runs."""

    net: str
    layer: str
    track_uuids: tuple[str, ...]
    flanking_track_uuids: tuple[str, str]
    width_nm: int
    flanking_widths_nm: tuple[int, int]
    length_nm: int


def _endpoints(track: PcbTrackObservation) -> tuple[_Endpoint, _Endpoint]:
    return (
        _Endpoint(track.start_nm, track.start_pads, track.start_vias, track.start_tracks),
        _Endpoint(track.end_nm, track.end_pads, track.end_vias, track.end_tracks),
    )


def _reciprocal_neighbor(
    track: PcbTrackObservation,
    endpoint: _Endpoint,
    tracks_by_id: dict[str, PcbTrackObservation],
) -> PcbTrackObservation | None:
    if endpoint.pads or endpoint.vias or len(endpoint.tracks) != 1:
        return None
    neighbor = tracks_by_id.get(endpoint.tracks[0].casefold())
    if (
        neighbor is None
        or neighbor.geometry_kind != "segment"
        or neighbor.net is None
        or track.net is None
        or neighbor.net.casefold() != track.net.casefold()
        or neighbor.layer.casefold() != track.layer.casefold()
    ):
        return None
    matches = tuple(
        candidate
        for candidate in _endpoints(neighbor)
        if candidate.point_nm == endpoint.point_nm
        and not candidate.pads
        and not candidate.vias
        and len(candidate.tracks) == 1
        and candidate.tracks[0].casefold() == track.uuid.casefold()
    )
    return neighbor if len(matches) == 1 else None


def _track_length_nm(track: PcbTrackObservation) -> int:
    dx = track.end_nm[0] - track.start_nm[0]
    dy = track.end_nm[1] - track.start_nm[1]
    squared = dx * dx + dy * dy
    root = isqrt(squared)
    return root + int(squared - root * root >= root + 1)


def _simple_track_components(
    snapshot: PcbConnectivitySnapshot,
) -> tuple[tuple[PcbTrackObservation, ...], ...]:
    tracks_by_id = {
        item.uuid.casefold(): item
        for item in snapshot.tracks
        if item.net is not None
        and item.geometry_kind == "segment"
        and all(len(endpoint.tracks) <= 1 for endpoint in _endpoints(item))
    }
    neighbors: dict[str, set[str]] = {key: set() for key in tracks_by_id}
    for track in tracks_by_id.values():
        for endpoint in _endpoints(track):
            neighbor = _reciprocal_neighbor(track, endpoint, tracks_by_id)
            if neighbor is not None:
                neighbors[track.uuid.casefold()].add(neighbor.uuid.casefold())

    components: list[tuple[PcbTrackObservation, ...]] = []
    unseen = set(tracks_by_id)
    while unseen:
        seed = min(unseen)
        pending = [seed]
        found: set[str] = set()
        while pending:
            current = pending.pop()
            if current in found:
                continue
            found.add(current)
            pending.extend(sorted(neighbors[current] - found, reverse=True))
        unseen.difference_update(found)
        if len(found) < 3:
            continue
        degrees = {key: len(neighbors[key] & found) for key in found}
        endpoints = sorted(key for key, degree in degrees.items() if degree == 1)
        if len(endpoints) != 2 or any(degree not in {1, 2} for degree in degrees.values()):
            continue
        ordered = [endpoints[0]]
        previous: str | None = None
        while len(ordered) < len(found):
            choices = sorted(
                (neighbors[ordered[-1]] & found) - {ordered[-2] if len(ordered) > 1 else ""}
            )
            if len(choices) != 1:
                break
            current = choices[0]
            if current == previous or current in ordered:
                break
            previous = ordered[-1]
            ordered.append(current)
        if len(ordered) == len(found):
            components.append(tuple(tracks_by_id[key] for key in ordered))
    return tuple(components)


def short_track_width_island_measurements(
    snapshot: PcbConnectivitySnapshot,
    options: PcbTrackWidthConsistencyMap,
) -> tuple[PcbTrackWidthIslandMeasurement, ...]:
    """Measure short narrow constant-width runs on reciprocal straight chains."""
    if int(snapshot.schema_version) < 8:
        raise ValueError("Track-width island review requires PCB endpoint-contact schema 8+")
    maximum_length_nm = options.max_island_length_um * 1000
    found: list[PcbTrackWidthIslandMeasurement] = []
    for chain in _simple_track_components(snapshot):
        runs: list[tuple[int, int, int]] = []
        start = 0
        while start < len(chain):
            stop = start + 1
            while stop < len(chain) and chain[stop].width_nm == chain[start].width_nm:
                stop += 1
            length_nm = sum(_track_length_nm(item) for item in chain[start:stop])
            runs.append((start, stop, length_nm))
            start = stop
        for index in range(1, len(runs) - 1):
            start, stop, length_nm = runs[index]
            previous_start, previous_stop, _ = runs[index - 1]
            next_start = runs[index + 1][0]
            width_nm = chain[start].width_nm
            previous_width_nm = chain[previous_start].width_nm
            next_width_nm = chain[next_start].width_nm
            if (
                width_nm >= previous_width_nm
                or width_nm >= next_width_nm
                or length_nm > maximum_length_nm
            ):
                continue
            flanking_tracks = (chain[previous_stop - 1], chain[next_start])
            found.append(
                PcbTrackWidthIslandMeasurement(
                    net=chain[start].net or "",
                    layer=chain[start].layer,
                    track_uuids=tuple(item.uuid for item in chain[start:stop]),
                    flanking_track_uuids=(flanking_tracks[0].uuid, flanking_tracks[1].uuid),
                    width_nm=width_nm,
                    flanking_widths_nm=(previous_width_nm, next_width_nm),
                    length_nm=length_nm,
                )
            )
    return tuple(
        sorted(
            found,
            key=lambda item: (
                item.net.casefold(),
                item.layer.casefold(),
                item.track_uuids[0].casefold(),
            ),
        )
    )


def short_track_width_island_candidates(
    options: PcbTrackWidthConsistencyMap,
    evidence: PcbGeometrySourceEvidence,
    netlist_sha256: str,
) -> tuple[Candidate, ...]:
    """Create source-bound REVIEW candidates for short narrow-width islands."""
    snapshot = evidence.snapshot
    if snapshot.kicad_version not in SUPPORTED_TRACK_WIDTH_ISLAND_KICAD_VERSIONS:
        return (
            _unavailable_candidate(
                evidence.board_path,
                evidence.board_sha256,
                snapshot.kicad_version,
                snapshot.image,
                "track-width island geometry has only been validated on KiCad 10.0.0 and 10.0.5",
                options,
            ),
        )
    try:
        measurements = short_track_width_island_measurements(snapshot, options)
    except ValueError as exc:
        return (
            _unavailable_candidate(
                evidence.board_path,
                evidence.board_sha256,
                snapshot.kicad_version,
                snapshot.image,
                str(exc),
                options,
            ),
        )
    return tuple(
        _measurement_candidate(item, evidence, netlist_sha256, options) for item in measurements
    )


def unavailable_short_track_width_island_candidate(
    config: ProjectConfig,
    source_hashes: SourceHashInventory,
    issue: str,
    options: PcbTrackWidthConsistencyMap | None,
) -> Candidate:
    """Report incomplete native geometry evidence when the rule is enabled."""
    board_path = Path(config.project).with_suffix(".kicad_pcb").as_posix()
    return _unavailable_candidate(
        board_path,
        source_hashes.get(board_path, "<unavailable>"),
        config.kicad_version,
        config.image,
        issue,
        options,
    )


def _measurement_candidate(
    measurement: PcbTrackWidthIslandMeasurement,
    evidence: PcbGeometrySourceEvidence,
    netlist_sha256: str,
    options: PcbTrackWidthConsistencyMap,
) -> Candidate:
    narrow_mm = measurement.width_nm / 1_000_000
    left_mm, right_mm = (value / 1_000_000 for value in measurement.flanking_widths_nm)
    length_mm = measurement.length_nm / 1_000_000
    return Candidate(
        rule_id=RULE_ID,
        subject=f"{measurement.net} {measurement.layer} narrow track-width island",
        message=(
            f"A {length_mm:.3f} mm run at {narrow_mm:.3f} mm is narrower than both adjacent "
            f"runs ({left_mm:.3f} mm and {right_mm:.3f} mm). Review whether this width change "
            "is intentional; this heuristic does not assess ampacity or impedance."
        ),
        evidence={
            "net": (measurement.net,),
            "layer": (measurement.layer,),
            "track_uuids": measurement.track_uuids,
            "flanking_track_uuids": measurement.flanking_track_uuids,
            "narrow_width_nm": (str(measurement.width_nm),),
            "flanking_widths_nm": tuple(str(item) for item in measurement.flanking_widths_nm),
            "island_length_nm": (str(measurement.length_nm),),
            "max_island_length_um": (str(options.max_island_length_um),),
            "pcb_track_width_consistency_map_sha256": (map_sha256(options),),
            "board_path": (evidence.board_path,),
            "board_sha256": (evidence.board_sha256,),
            "snapshot_path": (evidence.snapshot_relative_path,),
            "snapshot_sha256": (evidence.snapshot_sha256,),
            "probe_sha256": (evidence.probe_sha256,),
            "kicad_version": (evidence.snapshot.kicad_version,),
            "image": (evidence.snapshot.image,),
            "netlist_sha256": (netlist_sha256,),
            "scope": (
                (
                    "reciprocal straight segments on one net and copper layer; branch contacts, "
                    "pad/via junctions, arcs, and incomplete endpoints are not traversed"
                ),
            ),
        },
    )


def _unavailable_candidate(
    board_path: str,
    board_sha256: str,
    kicad_version: str,
    image: str,
    issue: str,
    options: PcbTrackWidthConsistencyMap | None,
) -> Candidate:
    return Candidate(
        rule_id=RULE_ID,
        subject="PCB track-width island geometry",
        message=f"Track-width island review is incomplete: {issue}.",
        evidence={
            "board_path": (board_path,),
            "board_sha256": (board_sha256,),
            "kicad_version": (kicad_version,),
            "image": (image,),
            "pcb_track_width_consistency_map_sha256": (
                map_sha256(options) if options is not None else "<absent>",
            ),
        },
    )
