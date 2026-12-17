"""Native source-bound placement triangle controls."""

from __future__ import annotations

import shutil

from .ci_hosted_pcb_fixture_support import HostedPcbFixtureContext, capture_verified_pcb_snapshot
from .ci_hosted_support import tooling_checkout_root
from .hwrepo.evidence import digest
from .hwrepo.pcb_placement_triangle import (
    PcbPlacementTriangle,
    triangle_observations,
    triangle_violations,
)


def verify_native_placement_triangle(context: HostedPcbFixtureContext) -> None:
    """Check inclusive area and side against the pinned native PCB probe."""
    source = (
        tooling_checkout_root() / "tests/fixtures/design_lint/pcb-thermal-via/control.kicad_pcb"
    )
    expected = "298d9200247413ef33aa799125ab250d722779b26e744d0ffc6097330217b476"
    if digest(source) != expected:
        raise ValueError("Native placement triangle fixture source changed")
    board = context.scratch / "placement-triangle.kicad_pcb"
    shutil.copyfile(source, board)
    config = context.config.model_copy(
        update={"project": board.with_suffix(".kicad_pro").relative_to(context.root).as_posix()}
    )
    snapshot = capture_verified_pcb_snapshot(
        context,
        config,
        context.scratch / "placement-triangle.receipt",
        expected_board_sha256=expected,
        purpose="placement triangle",
    )
    footprints = {item.reference.casefold(): item for item in snapshot.footprints}
    target = footprints["u1"]
    cases = (
        (("C1", "C3"), 10_000_000, ()),
        (("C1", "C3"), 10_000_001, ("board_triangle_area_mismatch",)),
        (("C1", "C2"), 1, ("board_triangle_area_mismatch",)),
        (("C1", "missing"), 1, ("board_triangle_anchor_missing",)),
    )
    for references, minimum, violations in cases:
        triangle = PcbPlacementTriangle(references=references, minimum_twice_area_um2=minimum)
        result = triangle_violations(
            triangle, target.position_nm, target.side, triangle_observations(triangle, footprints)
        )
        if result != violations:
            raise ValueError(f"Native placement triangle comparison changed: {references}")
