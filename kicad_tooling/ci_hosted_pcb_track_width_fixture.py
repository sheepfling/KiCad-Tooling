"""Native exact-boundary and fault controls for mapped PCB track width."""

from __future__ import annotations

import shutil
from pathlib import Path

from .ci_hosted_pcb_fixture_support import (
    HostedPcbFixtureFailure,
    capture_verified_pcb_snapshot,
    prepare_pcb_fixture,
)
from .ci_hosted_support import HostedLog
from .hwrepo.evidence import digest
from .hwrepo.pcb_track_width import pcb_track_width_entries
from .hwrepo.pcb_track_width_models import PcbTrackWidthMap, PcbTrackWidthRequirement


def track_width_fixture_lane(root: Path, *, project: str, image: str, log: HostedLog) -> None:
    """Check exact-net and board-wide width boundaries and fault controls."""
    context = prepare_pcb_fixture(
        root,
        project=project,
        image=image,
        log=log,
        lane="PCB track-width",
        scratch_prefix="pcb-track-width",
    )
    root = context.root
    config = context.config
    source = context.fixture_root / "pcb-decoupling-placement.kicad_pcb"
    relative_project = context.scratch.relative_to(root) / "track-width.kicad_pro"
    board = root / relative_project.with_suffix(".kicad_pcb")
    shutil.copyfile(source, board)
    source_hash = digest(board)
    fixture_config = config.model_copy(update={"project": relative_project.as_posix()})
    boundary_map = PcbTrackWidthMap(
        basis="Synthetic exact-width boundary control",
        requirements=(
            PcbTrackWidthRequirement(
                id="board-boundary",
                basis="Synthetic 250 um boundary fixture",
                net="*",
                minimum_width_um=249,
                maximum_width_loss_nm=1000,
                width_loss_basis="Synthetic etch loss",
                copper_layers=("F.Cu",),
                geometry_kind="segment",
                maximum_width_um=251,
                maximum_width_gain_nm=1000,
                width_gain_basis="Synthetic etch gain",
            ),
        ),
    )
    fault_map = PcbTrackWidthMap(
        basis="Synthetic below-width fault control",
        requirements=(
            PcbTrackWidthRequirement(
                id="board-fault",
                basis="Synthetic 251 um threshold against a 250 um track",
                net="*",
                minimum_width_um=248,
                maximum_width_loss_nm=1001,
                width_loss_basis="Synthetic etch loss",
                maximum_width_um=250,
                maximum_width_gain_nm=1,
                width_gain_basis="Synthetic etch gain",
            ),
        ),
    )
    try:
        retained_snapshot = None
        for repeat in ("first", "repeat"):
            snapshot = capture_verified_pcb_snapshot(
                context,
                fixture_config,
                context.scratch / f"receipt-{repeat}",
                expected_board_sha256=source_hash,
                purpose="PCB track-width fixture",
            )
            track_inventory = {item.net: item for item in snapshot.tracks}
            if (
                set(track_inventory) != {"VDD", "GND", "DATA"}
                or len(snapshot.tracks) != 4
                or any(item.width_nm != 250_000 or item.layer != "F.Cu" for item in snapshot.tracks)
            ):
                raise ValueError(
                    "Native track inventory differs from the synthetic four-segment 250 um fixture"
                )
            boundary = pcb_track_width_entries(boundary_map, snapshot)
            fault = pcb_track_width_entries(fault_map, snapshot)
            if (
                len(boundary) != 1
                or boundary[0].status != "COMPLETE"
                or len(boundary[0].tracks) != len(snapshot.tracks)
                or any(item.below_minimum or item.above_maximum for item in boundary[0].tracks)
                or len(fault) != 1
                or fault[0].status != "COMPLETE"
                or len(fault[0].tracks) != len(snapshot.tracks)
                or not all(item.above_maximum for item in fault[0].tracks)
                or any(item.below_minimum for item in fault[0].tracks)
            ):
                raise ValueError("Native track-width fault/boundary controls changed")
            if retained_snapshot is None:
                retained_snapshot = snapshot
            elif retained_snapshot != snapshot:
                raise ValueError("Repeated native track inventory changed for identical input")
        log.event(
            "pcb-track-width-fixture/screen",
            "PASS",
            project=project,
            kicad_version=config.kicad_version,
            fixture_sha256=source_hash,
            measured_width_nm=250_000,
            boundary_minimum_um=249,
            fault_minimum_um=248,
            boundary_width_loss_nm=1000,
            fault_width_loss_nm=1001,
            requested_layer="F.Cu",
            requested_geometry="segment",
            maximum_width_gain_nm=1000,
            repeatable="true",
            receipt=(context.scratch.relative_to(root) / "receipt-first").as_posix(),
        )
    except Exception as exc:
        log.event(
            "pcb-track-width-fixture/screen",
            "FAIL",
            project=project,
            kicad_version=config.kicad_version,
            fixture_sha256=source_hash,
            error=str(exc),
        )
        raise HostedPcbFixtureFailure(str(exc)) from exc
