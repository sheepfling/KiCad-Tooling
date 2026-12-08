"""Deterministic regressions for the configurable PCB width-island heuristic."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.command_evidence_models import CommandEvidence
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_pcb_coverage_common import PcbGeometrySourceEvidence
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_connectivity_observations import PcbTrackObservation
from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot
from kicad_tooling.hwrepo.pcb_track_width_consistency_models import (
    PcbTrackWidthConsistencyMap,
)
from kicad_tooling.hwrepo.pcb_track_width_islands import (
    RULE_ID,
    short_track_width_island_candidates,
    short_track_width_island_measurements,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]

_SHA = "a" * 64


def _uuid(index: int) -> str:
    return f"00000000-0000-0000-0000-{index:012d}"


def _track(
    index: int,
    start_x_nm: int,
    end_x_nm: int,
    width_nm: int,
    *,
    start_tracks: tuple[str, ...] = (),
    end_tracks: tuple[str, ...] = (),
    net: str = "DATA",
    layer: str = "F.Cu",
    geometry_kind: str = "segment",
    start_y_nm: int = 10_000_000,
    end_y_nm: int = 10_000_000,
) -> PcbTrackObservation:
    return PcbTrackObservation(
        uuid=_uuid(index),
        net=net,
        layer=layer,
        width_nm=width_nm,
        start_nm=(start_x_nm, start_y_nm),
        end_nm=(end_x_nm, end_y_nm),
        geometry_kind=geometry_kind,  # type: ignore[arg-type]
        start_pads=(),
        end_pads=(),
        start_vias=(),
        end_vias=(),
        start_tracks=start_tracks,
        end_tracks=end_tracks,
    )


def _chain(
    lengths_mm: tuple[int, ...] = (10, 3, 10),
    widths_nm: tuple[int, ...] = (400_000, 200_000, 400_000),
) -> tuple[PcbTrackObservation, ...]:
    return _chain_lengths_nm(tuple(length * 1_000_000 for length in lengths_mm), widths_nm)


def _chain_lengths_nm(
    lengths_nm: tuple[int, ...],
    widths_nm: tuple[int, ...] = (400_000, 200_000, 400_000),
) -> tuple[PcbTrackObservation, ...]:
    if len(lengths_nm) != len(widths_nm):
        raise ValueError("Synthetic track chain needs one width per segment")
    points = [0]
    for length_nm in lengths_nm:
        points.append(points[-1] + length_nm)
    tracks = []
    for index, width_nm in enumerate(widths_nm, start=1):
        tracks.append(
            _track(
                index,
                points[index - 1],
                points[index],
                width_nm,
                start_tracks=(_uuid(index - 1),) if index > 1 else (),
                end_tracks=(_uuid(index + 1),) if index < len(widths_nm) else (),
            )
        )
    return tuple(tracks)


def _snapshot(*tracks: PcbTrackObservation, version: str = "10.0.5") -> PcbConnectivitySnapshot:
    return PcbConnectivitySnapshot(
        schema_version="8",
        board_sha256=_SHA,
        kicad_version=version,
        image=f"ghcr.io/kicad/kicad:{version}@sha256:{_SHA}",
        probe_sha256="b" * 64,
        zones_refilled=True,
        pads=(),
        net_ties=(),
        zones=(),
        vias=(),
        access_probe_observations=(),
        access_probe_requests_sha256=None,
        tracks=tracks,
        copper_layers=("F.Cu", "B.Cu"),
    )


def _options(max_island_length_um: int = 3000) -> PcbTrackWidthConsistencyMap:
    return PcbTrackWidthConsistencyMap(
        basis="Synthetic project-selected width-island review threshold",
        max_island_length_um=max_island_length_um,
    )


def _evidence(snapshot: PcbConnectivitySnapshot, root: Path) -> PcbGeometrySourceEvidence:
    return PcbGeometrySourceEvidence(
        board_path="projects/synthetic/kicad/synthetic.kicad_pcb",
        board_sha256=_SHA,
        snapshot_relative_path="build/design-lint/pcb-geometry/snapshot.json",
        snapshot_path=root / "snapshot.json",
        snapshot_sha256="c" * 64,
        probe_sha256=snapshot.probe_sha256,
        snapshot=snapshot,
        command=CommandEvidence(
            argv=("docker", "run", "ghcr.io/kicad/kicad:10.0.5"),
            started_utc="synthetic source-bound fixture",
            returncode=0,
        ),
        command_path=root / "native.command.json",
        command_sha256="d" * 64,
    )


def _policy(mode: str = "review") -> DesignLintPolicy:
    return DesignLintPolicy(
        pcb_track_width_consistency_map=_options(),
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode=mode,  # type: ignore[arg-type]
                reason="Synthetic width-island review scope",
            ),
        ),
    )


def test_short_narrow_island_reports_native_track_and_source_evidence(tmp_path: Path) -> None:
    snapshot = _snapshot(*_chain())

    measurements = short_track_width_island_measurements(snapshot, _options())
    candidates = short_track_width_island_candidates(
        _options(), _evidence(snapshot, tmp_path), _SHA
    )

    assert len(measurements) == 1
    measurement = measurements[0]
    assert measurement.track_uuids == (_uuid(2),)
    assert measurement.flanking_track_uuids == (_uuid(1), _uuid(3))
    assert measurement.width_nm == 200_000
    assert measurement.flanking_widths_nm == (400_000, 400_000)
    assert measurement.length_nm == 3_000_000
    assert len(candidates) == 1
    candidate = candidates[0]
    assert candidate.rule_id == RULE_ID
    assert candidate.evidence["board_sha256"] == (_SHA,)
    assert candidate.evidence["snapshot_sha256"] == ("c" * 64,)
    assert candidate.evidence["probe_sha256"] == ("b" * 64,)
    assert candidate.evidence["netlist_sha256"] == (_SHA,)
    assert candidate.evidence["track_uuids"] == (_uuid(2),)
    assert "does not assess ampacity or impedance" in candidate.message


def test_threshold_is_inclusive_and_project_specific() -> None:
    at_boundary = _snapshot(*_chain((10, 3, 10)))
    over_boundary = _snapshot(*_chain_lengths_nm((10_000_000, 3_000_001, 10_000_000)))

    assert len(short_track_width_island_measurements(at_boundary, _options(3000))) == 1
    assert short_track_width_island_measurements(over_boundary, _options(3000)) == ()
    assert short_track_width_island_measurements(at_boundary, _options(2999)) == ()
    assert len(short_track_width_island_measurements(at_boundary, _options(3001))) == 1


def test_multiple_equal_width_segments_form_one_measured_island() -> None:
    tracks = (
        _track(1, 0, 10_000_000, 400_000, end_tracks=(_uuid(2),)),
        _track(
            2, 10_000_000, 11_000_000, 200_000, start_tracks=(_uuid(1),), end_tracks=(_uuid(3),)
        ),
        _track(
            3, 11_000_000, 13_000_000, 200_000, start_tracks=(_uuid(2),), end_tracks=(_uuid(4),)
        ),
        _track(4, 13_000_000, 23_000_000, 400_000, start_tracks=(_uuid(3),)),
    )

    (measurement,) = short_track_width_island_measurements(_snapshot(*tracks), _options())

    assert measurement.track_uuids == (_uuid(2), _uuid(3))
    assert measurement.length_nm == 3_000_000


def test_equal_width_and_end_only_narrow_runs_are_valid_controls() -> None:
    uniform = _snapshot(*_chain(widths_nm=(250_000, 250_000, 250_000)))
    end_only = _snapshot(*_chain(lengths_mm=(3, 10), widths_nm=(200_000, 400_000)))

    assert short_track_width_island_measurements(uniform, _options()) == ()
    assert short_track_width_island_measurements(end_only, _options()) == ()


def test_nonreciprocal_and_cross_layer_contacts_are_not_guessed() -> None:
    tracks = _chain()
    nonreciprocal = _snapshot(
        tracks[0], tracks[1].model_copy(update={"start_tracks": ()}), tracks[2]
    )
    cross_layer = _snapshot(tracks[0], tracks[1].model_copy(update={"layer": "B.Cu"}), tracks[2])

    assert short_track_width_island_measurements(nonreciprocal, _options()) == ()
    assert short_track_width_island_measurements(cross_layer, _options()) == ()


def test_branch_at_the_width_island_endpoint_splits_the_simple_chain() -> None:
    branch = (
        _track(1, 0, 10_000_000, 400_000, end_tracks=(_uuid(2), _uuid(4))),
        _track(
            2,
            10_000_000,
            13_000_000,
            200_000,
            start_tracks=(_uuid(1), _uuid(4)),
            end_tracks=(_uuid(3),),
        ),
        _track(3, 13_000_000, 23_000_000, 400_000, start_tracks=(_uuid(2),)),
        _track(
            4,
            10_000_000,
            10_000_000,
            400_000,
            start_tracks=(_uuid(1), _uuid(2)),
            start_y_nm=10_000_000,
            end_y_nm=4_000_000,
        ),
    )

    assert short_track_width_island_measurements(_snapshot(*branch), _options()) == ()


def test_result_order_is_stable_when_snapshot_track_order_changes(tmp_path: Path) -> None:
    original = _snapshot(*_chain())
    reordered = original.model_copy(update={"tracks": tuple(reversed(original.tracks))})

    first = short_track_width_island_candidates(_options(), _evidence(original, tmp_path), _SHA)
    second = short_track_width_island_candidates(_options(), _evidence(reordered, tmp_path), _SHA)

    assert first == second


def test_missing_project_threshold_cannot_enable_the_rule() -> None:
    with pytest.raises(ValidationError, match="pcb_track_width_consistency_map"):
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="review",
                    reason="Explicit synthetic opt-in",
                ),
            )
        )


def test_project_can_select_review_or_leave_the_heuristic_off() -> None:
    from kicad_tooling.hwrepo.design_lint_pcb_track_width_island_scan import (
        track_width_island_mode,
    )

    assert track_width_island_mode(_policy("review")) == "review"
    assert track_width_island_mode(_policy("block")) == "block"
    assert track_width_island_mode(_policy("off")) == "off"


def test_enabled_scan_reports_unavailable_native_capture(tmp_path: Path) -> None:
    from kicad_tooling.hwrepo.design_lint_pcb_track_width_island_scan import (
        track_width_island_candidates_for_scan,
    )
    from kicad_tooling.hwrepo.electrical import selected_config
    from kicad_tooling.hwrepo.project_source_hashes import hash_project_sources
    from tests.synthetic_design_lint_project import synthetic_design_lint_project

    root, _native = synthetic_design_lint_project(tmp_path, _policy("review"))
    config = selected_config(root, "controller")
    source_hashes = hash_project_sources(root, config.source_roots)
    (candidate,) = track_width_island_candidates_for_scan(
        config,
        _policy("review"),
        source_hashes,
        issue="synthetic native capture unavailable",
    )

    assert candidate.rule_id == RULE_ID
    assert "incomplete" in candidate.message.casefold()
    assert candidate.evidence["board_sha256"] == (
        source_hashes["projects/controller/kicad/controller.kicad_pcb"],
    )


def test_unsupported_native_version_returns_incomplete_evidence(tmp_path: Path) -> None:
    unsupported = _snapshot(*_chain(), version="10.0.8")

    (candidate,) = short_track_width_island_candidates(
        _options(), _evidence(unsupported, tmp_path), _SHA
    )

    assert candidate.rule_id == RULE_ID
    assert "only been validated" in candidate.message
