"""Review source-bound zone island removal settings."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_zone_island_removal_models import (
    PcbZoneIslandRemovalMap,
    PcbZoneIslandRemovalRequirement,
)
from kicad_tooling.hwrepo.pcb_zone_island_removal_review import zone_island_removal_candidates
from kicad_tooling.hwrepo.pcb_zone_island_removal_source import configured_zone_island_removals
from tests.pcb_board_settings_support import synthetic_pcb_board_settings_project

FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-zone-island-removal"
UUID = "12345678-1234-5678-1234-567812345678"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.zone_island_removal_mismatch"),
]


def _policy():
    return DesignLintPolicy(
        pcb_zone_island_removal_map=PcbZoneIslandRemovalMap(
            requirements=(
                PcbZoneIslandRemovalRequirement(zone_uuid=UUID, mode="never", basis="Synthetic"),
            )
        )
    )


@pytest.mark.parametrize("mode", ("always", "never", "area"))
def test_zone_island_removal_modes(tmp_path, mode):
    text = (FIXTURES / f"{mode}.kicad_pcb").read_text()
    assert configured_zone_island_removals(text)[UUID] == mode
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(tmp_path, text)
    assert bool(zone_island_removal_candidates(root, config, _policy(), hashes)) == (
        mode != "never"
    )


def test_missing_and_stale_island_mode(tmp_path):
    text = (FIXTURES / "always.kicad_pcb").read_text()
    root, _, board, config, hashes = synthetic_pcb_board_settings_project(tmp_path, text)
    assert (
        configured_zone_island_removals(text.replace("(island_removal_mode 0)", ""))[UUID] is None
    )
    with pytest.raises(ValueError, match="explicitly recognized"):
        configured_zone_island_removals(
            text.replace("(island_removal_mode 0)", "(island_removal_mode 9)")
        )
    board.write_text(text.replace("(island_removal_mode 0)", "(island_removal_mode 1)"))
    with pytest.raises(ValueError, match="differ from source-bound"):
        zone_island_removal_candidates(root, config, _policy(), hashes)


def test_unrelated_keepout_without_fill_does_not_block_review(tmp_path):
    text = (FIXTURES / "always.kicad_pcb").read_text()
    keepout = """
    (zone (net 0) (net_name "") (layer "F.Cu")
      (uuid "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa")
      (keepout (tracks not_allowed) (vias not_allowed)))
    """
    text = text.rstrip()[:-1] + keepout + ")"
    assert configured_zone_island_removals(text)["aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"] is None
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(tmp_path, text)
    assert len(zone_island_removal_candidates(root, config, _policy(), hashes)) == 1
