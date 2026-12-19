"""Pinned native controls for placed microvia layer widths."""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path

from .ci_hosted_pcb_fixture_support import capture_verified_pcb_snapshot, prepare_pcb_fixture
from .ci_hosted_support import HostedLog, tooling_checkout_root
from .hwrepo.evidence import digest
from .hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot

_FIXTURE_SHA256 = "c2f54139007d75da50577bb3bca0d071e59acc27f41ec668333a2dba6d0f405c"


@dataclass(frozen=True, slots=True)
class PlacedViaNativeResults:
    first: PcbConnectivitySnapshot
    repeat: PcbConnectivitySnapshot


def placed_microvia_native_lane(
    root: Path, *, project: str, image: str, log: HostedLog
) -> PlacedViaNativeResults:
    """Capture and validate repeatable native via inventory for focused tests."""
    context = prepare_pcb_fixture(
        root,
        project=project,
        image=image,
        log=log,
        lane="placed microvia",
        scratch_prefix="placed-microvia",
    )
    fixture = (
        tooling_checkout_root()
        / "tests/fixtures/design_lint/pcb-netclass-microvia-diameter.kicad_pcb"
    )
    if digest(fixture) != _FIXTURE_SHA256:
        raise ValueError("Placed microvia fixture differs from its reviewed digest")
    relative_project = context.scratch.relative_to(context.root) / "microvia.kicad_pro"
    board = context.root / relative_project.with_suffix(".kicad_pcb")
    shutil.copyfile(fixture, board)
    config = context.config.model_copy(update={"project": relative_project.as_posix()})
    snapshots: list[PcbConnectivitySnapshot] = []
    for repeat in ("first", "repeat"):
        snapshot = capture_verified_pcb_snapshot(
            context,
            config,
            context.scratch / f"receipt-{repeat}",
            expected_board_sha256=_FIXTURE_SHA256,
            purpose="placed microvia",
            require_outer_copper=True,
        )
        kinds = sorted(via.kind for via in snapshot.vias)
        if snapshot.schema_version != "18" or kinds != ["blind", "buried", "micro"]:
            raise ValueError("Native placed microvia inventory differs from fixture")

        snapshots.append(snapshot)
    first, repeat = snapshots
    if first != repeat:
        raise ValueError("Repeated placed microvia snapshots differ")
    log.event(
        "placed-microvia/screen",
        "PASS",
        project=project,
        image=image,
        kicad_version=context.config.kicad_version,
        fixture_sha256=_FIXTURE_SHA256,
        repeatable="true",
    )
    return PlacedViaNativeResults(first, repeat)
