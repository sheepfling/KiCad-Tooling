"""Opt-in review of near-right-angle corners outside authored angle maps."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint_pcb_track_angle_geometry_scan import (
    track_angle_geometry_candidates_for_scan,
    track_angle_geometry_scan_required,
)
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_track_angle_unmapped_geometry import (
    RIGHT_ANGLE_RULE_ID,
    unmapped_right_angle_track_corner_candidates,
)
from kicad_tooling.hwrepo.project_models import (
    ComponentIdentity,
    IgnoredChecks,
    ProjectConfig,
    ProjectKind,
    ProjectTestContract,
    SchematicValidationContract,
)
from tests.json_types import JsonObject
from tests.pcb_track_angle_unmapped_support import (
    _SHA,
    _TRACK_A,
    _TRACK_B,
    _angle_map,
    _enabled_policy,
    _evidence,
    _snapshot,
    _track,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id=RIGHT_ANGLE_RULE_ID),
]


def test_unmapped_right_angle_corner_is_source_bound_and_localized(tmp_path: Path) -> None:
    (candidate,) = unmapped_right_angle_track_corner_candidates(
        None,
        _evidence(_snapshot(second_end=(1_000_000, 1_000_000)), tmp_path),
        _SHA,
    )

    assert candidate.rule_id == RIGHT_ANGLE_RULE_ID
    assert candidate.subject == "DATA F.Cu corner at 1000000,0 nm"
    assert candidate.evidence["measured_angle_degrees"] == ("90.000",)
    assert candidate.evidence["track_uuids"] == (_TRACK_A, _TRACK_B)
    assert candidate.evidence["board_sha256"] == (_SHA,)
    assert candidate.evidence["snapshot_sha256"] == (_SHA,)
    assert candidate.evidence["probe_sha256"] == (_SHA,)
    assert candidate.evidence["netlist_sha256"] == (_SHA,)
    assert candidate.evidence["angle_map_sha256"] == ("<absent>",)
    assert candidate.evidence["right_angle_inclusive_band_degrees"] == ("89.000..91.000",)
    assert "acute_threshold_exclusive_degrees" not in candidate.evidence


@pytest.mark.parametrize(
    ("second_end", "expected_angle"),
    [
        ((982_500, 1_000_000), None),
        ((982_545, 1_000_000), "89.000"),
        ((1_000_000, 1_000_000), "90.000"),
        ((1_017_455, 1_000_000), "91.000"),
        ((1_017_500, 1_000_000), None),
        ((2_000_000, 1_000_000), None),
    ],
    ids=(
        "below-lower-bound",
        "lower-bound",
        "center",
        "upper-bound",
        "above-upper-bound",
        "135-degree-control",
    ),
)
def test_right_angle_tolerance_is_inclusive_and_uses_millidegrees(
    tmp_path: Path,
    second_end: tuple[int, int],
    expected_angle: str | None,
) -> None:
    candidates = unmapped_right_angle_track_corner_candidates(
        None,
        _evidence(_snapshot(second_end), tmp_path),
        _SHA,
    )

    if expected_angle is None:
        assert candidates == ()
    else:
        assert len(candidates) == 1
        assert candidates[0].evidence["measured_angle_degrees"] == (expected_angle,)


def test_authored_angle_map_suppresses_near_right_angle_scope_prompt(tmp_path: Path) -> None:
    evidence = _evidence(_snapshot(second_end=(1_000_000, 1_000_000)), tmp_path)

    assert unmapped_right_angle_track_corner_candidates(_angle_map(), evidence, _SHA) == ()
    candidates = unmapped_right_angle_track_corner_candidates(_angle_map("OTHER"), evidence, _SHA)
    assert len(candidates) == 1
    assert candidates[0].rule_id == RIGHT_ANGLE_RULE_ID


def test_arc_and_nonreciprocal_contacts_are_skipped(tmp_path: Path) -> None:
    arc = _evidence(_snapshot(second_end=(1_000_000, 1_000_000), second_kind="arc"), tmp_path)
    assert unmapped_right_angle_track_corner_candidates(None, arc, _SHA) == ()

    first = _track(_TRACK_A, (0, 0), (1_000_000, 0), end_tracks=(_TRACK_B,))
    second = _track(_TRACK_B, (1_000_000, 0), (1_000_000, 1_000_000))
    snapshot = _snapshot((1_000_000, 1_000_000)).model_copy(update={"tracks": (first, second)})
    assert (
        unmapped_right_angle_track_corner_candidates(None, _evidence(snapshot, tmp_path), _SHA)
        == ()
    )


def test_right_angle_review_is_opt_in_and_missing_or_unsupported_evidence_is_incomplete() -> None:
    config = ProjectConfig.model_construct(
        kind=ProjectKind.PCB,
        project="projects/controller/kicad/controller.kicad_pro",
        kicad_version="10.0.5",
        image=f"ghcr.io/kicad/kicad:10.0.5@sha256:{_SHA}",
    )
    hashes: JsonObject = {"projects/controller/kicad/controller.kicad_pcb": _SHA}
    enabled = _enabled_policy(rule_id=RIGHT_ANGLE_RULE_ID)

    assert not track_angle_geometry_scan_required(config, DesignLintPolicy())
    assert track_angle_geometry_scan_required(config, enabled)
    (missing,) = track_angle_geometry_candidates_for_scan(config, enabled, hashes)
    assert missing.rule_id == RIGHT_ANGLE_RULE_ID
    assert missing.evidence["coverage_status"] == ("INCOMPLETE",)

    (unsupported,) = unmapped_right_angle_track_corner_candidates(
        None,
        _evidence(_snapshot(version="10.0.8"), Path(".")),
        _SHA,
    )
    assert unsupported.rule_id == RIGHT_ANGLE_RULE_ID
    assert unsupported.evidence["coverage_status"] == ("INCOMPLETE",)


def test_right_angle_override_can_block_or_be_disabled_per_project() -> None:
    config = ProjectConfig.model_construct(
        kind=ProjectKind.PCB,
        project="projects/controller/kicad/controller.kicad_pro",
        kicad_version="10.0.5",
        image=f"ghcr.io/kicad/kicad:10.0.5@sha256:{_SHA}",
    )
    hashes: JsonObject = {"projects/controller/kicad/controller.kicad_pcb": _SHA}
    disabled = _enabled_policy("off", rule_id=RIGHT_ANGLE_RULE_ID)
    blocking = _enabled_policy("block", rule_id=RIGHT_ANGLE_RULE_ID)

    assert not track_angle_geometry_scan_required(config, disabled)
    assert track_angle_geometry_scan_required(config, blocking)
    (candidate,) = track_angle_geometry_candidates_for_scan(config, blocking, hashes)
    assert candidate.rule_id == RIGHT_ANGLE_RULE_ID


def test_right_angle_override_requires_a_pcb_project() -> None:
    policy = _enabled_policy(rule_id=RIGHT_ANGLE_RULE_ID)
    schematic = SchematicValidationContract(
        kind=ProjectKind.SCHEMATIC,
        expected_ignored_checks=IgnoredChecks(erc=(), drc=()),
    )

    with pytest.raises(
        ValidationError, match="PCB geometry maps require an authoritative PCB project"
    ):
        ProjectConfig(
            schema_version="1",
            kind=ProjectKind.SCHEMATIC,
            assurance_profile="development",
            not_for_manufacture=True,
            project_id="synthetic-schematic",
            component_identity=ComponentIdentity(required=False, part_ids=()),
            toolchain_id="synthetic-kicad-10",
            kicad_version="10.0.5",
            image=f"ghcr.io/kicad/kicad:10.0.5@sha256:{_SHA}",
            project="projects/synthetic/synthetic.kicad_pro",
            source_roots=("projects/synthetic",),
            required_inputs=(),
            validation=schematic,
            design_lint=policy,
        )

    with pytest.raises(
        ValidationError, match="PCB geometry maps require an authoritative PCB project"
    ):
        ProjectTestContract(validation=schematic, design_lint=policy)


def test_right_angle_metamorphic_translation_and_order_preserve_measurement(tmp_path: Path) -> None:
    original = _evidence(_snapshot(second_end=(1_000_000, 1_000_000)), tmp_path)
    tracks = tuple(
        track.model_copy(
            update={
                "start_nm": (track.start_nm[0] + 7_000_000, track.start_nm[1] - 4_000_000),
                "end_nm": (track.end_nm[0] + 7_000_000, track.end_nm[1] - 4_000_000),
            }
        )
        for track in reversed(original.snapshot.tracks)
    )
    translated = original.snapshot.model_copy(update={"tracks": tracks})

    (baseline,) = unmapped_right_angle_track_corner_candidates(None, original, _SHA)
    (changed,) = unmapped_right_angle_track_corner_candidates(
        None, _evidence(translated, tmp_path), _SHA
    )

    assert baseline.evidence["measured_angle_degrees"] == changed.evidence["measured_angle_degrees"]
    assert baseline.evidence["right_angle_inclusive_band_degrees"] == ("89.000..91.000",)
