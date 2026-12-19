"""Saved thermal dimensions require an applicable pad connection mode."""

import pytest

from kicad_tooling.hwrepo.pcb_zone_thermal_source import configured_zone_thermal_settings

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]
ZONE = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"


@pytest.mark.parametrize(
    ("connection", "expected"),
    [("", 300_000), ("thru_hole_only", 300_000), ("yes", None), ("no", None)],
)
def test_thermal_dimensions_are_not_evidence_for_nonthermal_zones(
    connection: str, expected: int | None
) -> None:
    board = (
        f"(kicad_pcb (zone (uuid {ZONE}) (connect_pads {connection} (clearance 0.2)) "
        "(fill yes (thermal_gap 0.3))))"
    )
    assert configured_zone_thermal_settings(board, "thermal_gap")[ZONE] == expected
