"""Exact-version native extraction for a synthetic package-body via screen."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.models import (
    ComponentIdentity,
    IgnoredChecks,
    PcbValidationContract,
    ProjectConfig,
    ProjectKind,
)
from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot
from kicad_tooling.hwrepo.pcb_return_path_capture import (
    capture_native_pcb_connectivity,
    expected_probe_sha256,
)
from kicad_tooling.hwrepo.pcb_via_under_body import pcb_via_under_body_candidates

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.native_kicad,
    pytest.mark.pcb_lint,
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_PCB_FIXTURES") != "1",
        reason="native PCB fixtures run in the digest-pinned package acceptance lane",
    ),
]

_FIXTURE = Path(__file__).parent / "fixtures/design_lint/pcb-via-under-body.kicad_pcb"


def _rotated_hull_control_fixture() -> bytes:
    source = _FIXTURE.read_text(encoding="utf-8")
    replacements = (
        (
            '(footprint "Synthetic:QFN-16" (layer "F.Cu") (at 20 20 0)',
            '(footprint "Synthetic:QFN-16" (layer "F.Cu") (at 20 20 45)',
        ),
        ("(via (at 23 20)", "(via (at 22.4 22.4)"),
    )
    for before, after in replacements:
        if source.count(before) != 1:
            raise AssertionError(f"Expected one synthetic fixture token: {before}")
        source = source.replace(before, after, 1)
    return source.encode("utf-8")


def _native_snapshot(
    tmp_path: Path,
    *,
    case: str,
    expected_version: str,
    image: str,
    board_bytes: bytes,
) -> PcbConnectivitySnapshot:
    root = tmp_path / case
    board_relative = "projects/synthetic/kicad/board.kicad_pcb"
    board = root / board_relative
    board.parent.mkdir(parents=True)
    board.write_bytes(board_bytes)
    (root / "projects/synthetic/kicad/board.kicad_pro").write_text("{}\n", encoding="utf-8")
    config = ProjectConfig(
        schema_version="1",
        kind=ProjectKind.PCB,
        assurance_profile="training",
        not_for_manufacture=True,
        project_id=f"synthetic-via-under-body-{case}",
        component_identity=ComponentIdentity(required=False, part_ids=()),
        toolchain_id=f"kicad-{expected_version}",
        kicad_version=expected_version,
        image=image,
        project="projects/synthetic/kicad/board.kicad_pro",
        source_roots=("projects/synthetic",),
        required_inputs=(board_relative,),
        validation=PcbValidationContract(
            kind=ProjectKind.PCB,
            components={},
            nets={},
            expected_ignored_checks=IgnoredChecks(erc=(), drc=()),
        ),
    )
    command, snapshot = capture_native_pcb_connectivity(
        root, config, root / "build/tests/native-via-under-body" / case / expected_version
    )
    assert command.returncode == 0, command.stderr or command.error
    assert snapshot is not None
    assert snapshot.kicad_version == expected_version
    assert snapshot.schema_version == "17"
    assert snapshot.probe_sha256 == expected_probe_sha256()
    assert snapshot.board_sha256
    return snapshot


@pytest.mark.design_lint_rule(rule_id="pcb.via_under_body")
@pytest.mark.parametrize(
    ("expected_version", "image"),
    (
        (
            "10.0.0",
            (
                "ghcr.io/kicad/kicad:10.0.0@sha256:"
                "9549d3a08e0822f9434a9eda0782c812451ab4a733c73535f9e8beed42039bc3"
            ),
        ),
        (
            "10.0.5",
            (
                "ghcr.io/kicad/kicad:10.0.5@sha256:"
                "fdcfa0e8d41f640d16edfb28e027fe8862ab31af9e45dcacbc662cec5c916e4c"
            ),
        ),
    ),
)
def test_native_qfn_body_overlap_fault_and_clear_control(
    tmp_path: Path, expected_version: str, image: str
) -> None:
    snapshot = _native_snapshot(
        tmp_path,
        case="unrotated",
        expected_version=expected_version,
        image=image,
        board_bytes=_FIXTURE.read_bytes(),
    )
    assert len(snapshot.footprint_outlines) == 2
    fab = next(item for item in snapshot.footprint_outlines if item.source == "fab")
    assert fab.reference == "U1"
    assert fab.outlines_nm == (
        (
            (17_975_000, 17_989_645),
            (17_975_000, 22_010_355),
            (17_989_645, 22_025_000),
            (22_010_355, 22_025_000),
            (22_025_000, 22_010_355),
            (22_025_000, 17_989_645),
            (22_010_355, 17_975_000),
            (17_989_645, 17_975_000),
        ),
    )

    candidates = pcb_via_under_body_candidates(
        snapshot,
        board_sha256=snapshot.board_sha256,
        snapshot_sha256="c" * 64,
    )

    assert len(candidates) == 1
    assert candidates[0].subject == f"U1:via:{candidates[0].evidence['via_id'][0]}"
    assert candidates[0].evidence["via_position_nm"] == ("20000000,20000000",)
    assert candidates[0].evidence["outline_source"] == ("fab",)

    rotated = _native_snapshot(
        tmp_path,
        case="rotated-control",
        expected_version=expected_version,
        image=image,
        board_bytes=_rotated_hull_control_fixture(),
    )
    rotated_fab = next(item for item in rotated.footprint_outlines if item.source == "fab")
    rotated_points = tuple(point for ring in rotated_fab.outlines_nm for point in ring)
    assert min(point[0] for point in rotated_points) < 17_200_000
    assert max(point[0] for point in rotated_points) > 22_800_000
    assert (
        min(point[0] for point in rotated_points)
        < 22_400_000
        < max(point[0] for point in rotated_points)
    )
    assert (
        min(point[1] for point in rotated_points)
        < 22_400_000
        < max(point[1] for point in rotated_points)
    )
    (rotated_candidate,) = pcb_via_under_body_candidates(
        rotated,
        board_sha256=rotated.board_sha256,
        snapshot_sha256="c" * 64,
    )
    assert rotated_candidate.evidence["via_position_nm"] == ("20000000,20000000",)
    diagonal_control = next(
        via for via in rotated.vias if (via.x_nm, via.y_nm) == (22_400_000, 22_400_000)
    )
    assert diagonal_control.id != rotated_candidate.evidence["via_id"][0]
