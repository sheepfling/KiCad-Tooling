"""Review explicit per-zone pad connection modes."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_zone_pad_connection_models import (
    PcbZonePadConnectionMap,
    PcbZonePadConnectionRequirement,
)
from kicad_tooling.hwrepo.pcb_zone_pad_connection_review import zone_pad_connection_candidates
from kicad_tooling.hwrepo.pcb_zone_pad_connection_source import configured_zone_pad_connections
from tests.pcb_board_settings_support import synthetic_pcb_board_settings_project

FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-zone-pad-connection"
UUID = "12345678-1234-5678-1234-567812345678"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.zone_pad_connection_mismatch"),
]


def _policy():
    return DesignLintPolicy(
        pcb_zone_pad_connection_map=PcbZonePadConnectionMap(
            requirements=(
                PcbZonePadConnectionRequirement(zone_uuid=UUID, mode="thermal", basis="Synthetic"),
            )
        )
    )


@pytest.mark.parametrize(
    ("name", "mode"),
    (("solid", "solid"), ("thermal", "thermal"), ("none", "none"), ("tht", "tht_thermal")),
)
def test_zone_pad_connection_modes(tmp_path, name, mode):
    text = (FIXTURES / f"{name}.kicad_pcb").read_text()
    assert configured_zone_pad_connections(text)[UUID] == mode
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(tmp_path, text)
    candidates = zone_pad_connection_candidates(root, config, _policy(), hashes)
    assert bool(candidates) == (mode != "thermal")


def test_missing_and_stale_zone(tmp_path):
    text = (FIXTURES / "solid.kicad_pcb").read_text()
    root, _, board, config, hashes = synthetic_pcb_board_settings_project(tmp_path, text)
    board.write_text(text.replace("(connect_pads yes (clearance 0.3))", ""))
    assert configured_zone_pad_connections(board.read_text())[UUID] is None
    with pytest.raises(ValueError, match="differ from source-bound"):
        zone_pad_connection_candidates(root, config, _policy(), hashes)
