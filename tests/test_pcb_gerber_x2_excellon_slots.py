"""Controls for unsupported slotted plated drill evidence."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.pcb_gerber_x2_errors import IncompleteGerberEvidence
from kicad_tooling.hwrepo.pcb_gerber_x2_excellon import read_full_stack_plated_drill
from kicad_tooling.hwrepo.pcb_gerber_x2_release_inputs import PcbGerberX2ReleaseInputs
from kicad_tooling.hwrepo.pcb_gerber_x2_topology import evaluate_pcb_gerber_x2_topology
from tests.pcb_gerber_x2_support import release_inputs_from_fixture

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]

FIXTURE_ROOT = Path(__file__).parent / "fixtures" / "pcb-gerber-topology"
COPPER_FILES = (
    ("F.Cu", FIXTURE_ROOT / "synthetic-F_Cu.gbr"),
    ("B.Cu", FIXTURE_ROOT / "synthetic-B_Cu.gbr"),
)


def _release_inputs(plated: Path | None = None) -> PcbGerberX2ReleaseInputs:
    return release_inputs_from_fixture(
        FIXTURE_ROOT,
        COPPER_FILES,
        plated or FIXTURE_ROOT / "synthetic-PTH.drl",
    )


def _slotted_drill(tmp_path: Path) -> Path:
    source = (FIXTURE_ROOT / "synthetic-PTH.drl").read_text(encoding="ascii")
    marker = "M30\n"
    if source.count(marker) != 1:
        raise AssertionError("Synthetic drill control has an unexpected terminator")
    routed_slot = "M15\nG00X32.0Y-20.0\nG01X34.0Y-20.0\nM16\n"
    result = tmp_path / "synthetic-PTH-routed-slot.drl"
    result.write_text(source.replace(marker, routed_slot + marker), encoding="ascii")
    return result


@pytest.mark.design_lint_rule(rule_id="pcb.export_plated_span")
def test_round_full_stack_drill_control_is_accepted() -> None:
    evidence = read_full_stack_plated_drill(FIXTURE_ROOT / "synthetic-PTH.drl", 2)

    assert evidence.file_function == ("Plated", "1", "2", "PTH")
    assert len(evidence.hits) == 4


@pytest.mark.design_lint_rule(rule_id="pcb.export_plated_span")
def test_routed_plated_slot_blocks_topology_evaluation(tmp_path: Path) -> None:
    inputs = _release_inputs(_slotted_drill(tmp_path))

    with pytest.raises(IncompleteGerberEvidence, match="Slotted plated drills are unsupported"):
        evaluate_pcb_gerber_x2_topology(inputs)
