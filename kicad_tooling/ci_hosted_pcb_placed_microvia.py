"""Pinned native controls for placed microvia layer widths."""

from __future__ import annotations

import shutil
from pathlib import Path

from .ci_hosted_pcb_fixture_support import capture_verified_pcb_snapshot, prepare_pcb_fixture
from .ci_hosted_support import HostedLog, tooling_checkout_root
from .hwrepo.evidence import digest
from .hwrepo.pcb_placed_microvia_annular import (
    PcbPlacedMicroviaAnnularMap,
    undersized_placed_microvia_annuli,
)
from .hwrepo.pcb_placed_microvia_diameter import (
    PcbPlacedMicroviaDiameterMap,
    undersized_placed_microvias,
)
from .hwrepo.pcb_placed_microvia_drill import (
    PcbPlacedMicroviaDrillMap,
    undersized_placed_microvia_drills,
)
from .hwrepo.pcb_placed_via_annular import PcbPlacedViaAnnularMap, undersized_placed_via_annuli
from .hwrepo.pcb_placed_via_aspect import (
    PcbPlacedViaAspectMap,
    PcbPlacedViaAspectRequirement,
    excessive_placed_via_aspects,
)
from .hwrepo.pcb_placed_via_diameter import PcbPlacedViaDiameterMap, undersized_placed_via_diameters
from .hwrepo.pcb_placed_via_drill import PcbPlacedViaDrillMap, undersized_placed_via_drills

_FIXTURE_SHA256 = "c2f54139007d75da50577bb3bca0d071e59acc27f41ec668333a2dba6d0f405c"


def placed_microvia_native_lane(root: Path, *, project: str, image: str, log: HostedLog) -> None:
    """Check native via classification, layer widths, boundaries and repeatability."""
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
    previous = None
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
        micro = next(via for via in snapshot.vias if via.kind == "micro")
        if (micro.x_nm, micro.y_nm) != (10_000_000, 5_000_000) or tuple(
            (width.layer, width.diameter_nm) for width in micro.layer_widths
        ) != (("F.Cu", 800_000), ("In1.Cu", 800_000)):
            raise ValueError("Native microvia copper layers differ from fixture")
        for minimum, expected in ((800_000, ()), (800_001, (micro,))):
            requirement = PcbPlacedMicroviaDiameterMap(
                basis="Synthetic native diameter boundary", minimum_diameter_nm=minimum
            )
            if undersized_placed_microvias(snapshot, requirement) != expected:
                raise ValueError("Native placed microvia boundary classification changed")
        if micro.drill_nm != 100_000:
            raise ValueError("Native microvia drill differs from fixture")
        for minimum, expected in ((100_000, ()), (100_001, (micro,))):
            requirement = PcbPlacedMicroviaDrillMap(
                basis="Synthetic native drill boundary", minimum_drill_nm=minimum
            )
            if undersized_placed_microvia_drills(snapshot, requirement) != expected:
                raise ValueError("Native placed microvia drill classification changed")
        for minimum, expected in ((350_000, ()), (350_001, (micro,))):
            requirement = PcbPlacedMicroviaAnnularMap(
                basis="Synthetic native annulus boundary", minimum_annular_width_nm=minimum
            )
            if undersized_placed_microvia_annuli(snapshot, requirement) != expected:
                raise ValueError("Native placed microvia annulus classification changed")
        selected = tuple(
            sorted((v for v in snapshot.vias if v.kind != "micro"), key=lambda v: v.id)
        )
        for minimum, expected in ((250_000, ()), (250_001, selected)):
            via_requirement = PcbPlacedViaAnnularMap(
                basis="Synthetic native annulus boundary",
                kinds=("blind", "buried"),
                minimum_annular_width_nm=minimum,
            )
            if undersized_placed_via_annuli(snapshot, via_requirement) != expected:
                raise ValueError("Native placed via annulus classification changed")
        for minimum, expected in ((300_000, ()), (300_001, selected)):
            drill_requirement = PcbPlacedViaDrillMap(
                basis="Synthetic native drill boundary",
                kinds=("blind", "buried"),
                minimum_drill_nm=minimum,
            )
            if undersized_placed_via_drills(snapshot, drill_requirement) != expected:
                raise ValueError("Native placed via drill classification changed")
        for minimum, expected in ((800_000, ()), (800_001, selected)):
            diameter_requirement = PcbPlacedViaDiameterMap(
                basis="Synthetic native diameter boundary",
                kinds=("blind", "buried"),
                minimum_diameter_nm=minimum,
            )
            if undersized_placed_via_diameters(snapshot, diameter_requirement) != expected:
                raise ValueError("Native placed via diameter classification changed")
        blind = next(v for v in snapshot.vias if v.kind == "blind")
        for depth, expected in ((2400, ()), (2401, (blind,))):
            aspect = PcbPlacedViaAspectMap(
                basis="Synthetic native aspect boundary",
                spans=(
                    PcbPlacedViaAspectRequirement(
                        kind="blind",
                        start_layer="In2.Cu",
                        end_layer="B.Cu",
                        drill_depth_um=depth,
                        maximum_ratio_milli=8000,
                    ),
                ),
            )
            if excessive_placed_via_aspects(snapshot, aspect) != expected:
                raise ValueError("Native placed via aspect classification changed")
        if previous is not None and previous != snapshot:
            raise ValueError("Repeated placed microvia snapshots differ")
        previous = snapshot
    log.event(
        "placed-microvia/screen",
        "PASS",
        project=project,
        image=image,
        kicad_version=context.config.kicad_version,
        fixture_sha256=_FIXTURE_SHA256,
        repeatable="true",
        boundary_nm=800_000,
        fault_nm=800_001,
    )
