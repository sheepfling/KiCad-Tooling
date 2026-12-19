"""Repeated PCB pad numbers must agree on the test-access net."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.pcb_test_access_models import PcbAccessAnalysis
from kicad_tooling.hwrepo.test_access import pcb_accessibility_checks
from tests.test_test_access import access_requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize("second_net", ("RESET_N", "OTHER", None))
def test_repeated_pad_numbers_require_consistent_net_evidence(
    tmp_path: Path, second_net: str | None
) -> None:
    board = tmp_path / "board.kicad_pcb"
    net = {"RESET_N": '(net 1 "RESET_N")', "OTHER": '(net 2 "OTHER")', None: ""}
    board.write_text(
        '(kicad_pcb (version 20250114) (net 0 "") (net 1 "RESET_N") (net 2 "OTHER") '
        '(footprint "Connector:Dsub-9_Male" (layer "F.Cu") (property "Reference" "J1") '
        '(pad "9" smd rect (layers "F.Cu" "F.Mask") (net 1 "RESET_N")) '
        f'(pad "9" smd rect (layers "B.Cu" "B.Mask") {net[second_net]})))',
        encoding="utf-8",
    )
    stage = PcbAccessAnalysis(basis="Synthetic pad identity")
    rows = pcb_accessibility_checks(access_requirement(), stage, board)
    row = next(item for item in rows if item.id == "test-access/pcb-accessibility/reset-access")
    assert row.status == ("PASS" if second_net == "RESET_N" else "FAIL")
    if second_net != "RESET_N":
        assert "PCB pad is on" in row.detail
