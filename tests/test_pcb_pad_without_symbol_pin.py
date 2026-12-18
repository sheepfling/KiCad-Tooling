"""Review assigned board pads absent from native symbol inventories."""

import pytest

from kicad_tooling.hwrepo.design_lint_pcb_pad_net_candidates import pcb_pad_net_candidates
from kicad_tooling.hwrepo.pcb_component_inventory import (
    evaluate_native_component_inventory_coverage,
)
from kicad_tooling.hwrepo.pcb_pad_net_comparison import compare_schematic_pcb_pad_nets
from tests.design_lint_fixtures.pcb_component_inventory import (
    BOARD_SHA256,
    NETLIST_SHA256,
    PROBE_SHA256,
    SNAPSHOT_SHA256,
    netlist,
    snapshot,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]
FOOTPRINT = "Synthetic:Header"


@pytest.mark.parametrize(
    ("inventory", "board_net", "footprint", "expected"),
    (
        (("1",), "OTHER", FOOTPRINT, True),
        (("1", "2"), "OTHER", FOOTPRINT, False),
        (None, "OTHER", FOOTPRINT, False),
        (("1",), None, FOOTPRINT, False),
        (("1",), "OTHER", "Synthetic:Other", False),
        (("1", "1"), "OTHER", FOOTPRINT, False),
    ),
)
def test_board_pad_without_symbol_pin(
    inventory: tuple[str, ...] | None, board_net: str | None, footprint: str, expected: bool
) -> None:
    observed = netlist(
        components={"J1": FOOTPRINT},
        nets={"RAIL": ("J1.1",)},
        component_pin_numbers={"J1": inventory} if inventory else {},
    )
    board = snapshot(
        "J1",
        footprint_by_reference={"J1": footprint},
        pad_net_by_reference={"J1.1": "RAIL", "J1.2": board_net},
    )
    mismatches = compare_schematic_pcb_pad_nets(observed, board)
    assert bool(mismatches) is expected
    if expected:
        assert mismatches[0].mismatch == "board_pad_without_schematic_pin"
        assert mismatches[0].pin == "2" and mismatches[0].board_net == "OTHER"
        coverage = evaluate_native_component_inventory_coverage(
            observed,
            board,
            mode="off",
            pad_net_mode="review",
            netlist_sha256=NETLIST_SHA256,
            board_path="synthetic/board.kicad_pcb",
            board_sha256=BOARD_SHA256,
            snapshot_path="build/snapshot.json",
            snapshot_sha256=SNAPSHOT_SHA256,
            probe_sha256=PROBE_SHA256,
        )
        (candidate,) = pcb_pad_net_candidates(coverage)
        assert candidate.evidence["mismatch"] == ("board_pad_without_schematic_pin",)
