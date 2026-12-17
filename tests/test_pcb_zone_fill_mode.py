"""Review source-bound zone fill modes."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_zone_fill_mode_models import (
    PcbZoneFillModeMap,
    PcbZoneFillModeRequirement,
)
from kicad_tooling.hwrepo.pcb_zone_fill_mode_review import zone_fill_mode_candidates
from kicad_tooling.hwrepo.pcb_zone_fill_mode_source import configured_zone_fill_modes
from tests.pcb_board_settings_support import synthetic_pcb_board_settings_project

FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-zone-fill-mode"
UUID = "12345678-1234-5678-1234-567812345678"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.zone_fill_mode_mismatch"),
]


def _policy():
    return DesignLintPolicy(
        pcb_zone_fill_mode_map=PcbZoneFillModeMap(
            requirements=(
                PcbZoneFillModeRequirement(zone_uuid=UUID, mode="hatch", basis="Synthetic"),
            )
        )
    )


@pytest.mark.parametrize("mode", ("polygons", "hatch"))
def test_zone_fill_modes(tmp_path, mode):
    text = (FIXTURES / f"{mode}.kicad_pcb").read_text()
    assert configured_zone_fill_modes(text)[UUID] == mode
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(tmp_path, text)
    assert bool(zone_fill_mode_candidates(root, config, _policy(), hashes)) == (mode != "hatch")


def test_missing_invalid_and_stale_fill_mode(tmp_path):
    text = (FIXTURES / "hatch.kicad_pcb").read_text()
    root, _, board, config, hashes = synthetic_pcb_board_settings_project(tmp_path, text)
    assert configured_zone_fill_modes(text.replace("(mode hatch)", ""))[UUID] == "polygons"
    with pytest.raises(ValueError, match="Unrecognized"):
        configured_zone_fill_modes(text.replace("(mode hatch)", "(mode invalid)"))
    board.write_text(text.replace("(mode hatch)", ""))
    with pytest.raises(ValueError, match="differ from source-bound"):
        zone_fill_mode_candidates(root, config, _policy(), hashes)


def test_unrelated_keepout_without_fill_does_not_block_review(tmp_path):
    text = (FIXTURES / "polygons.kicad_pcb").read_text()
    keepout = """
    (zone (net 0) (net_name "") (layer "F.Cu")
      (uuid "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa")
      (keepout (tracks not_allowed) (vias not_allowed)))
    """
    text = text.rstrip()[:-1] + keepout + ")"
    assert configured_zone_fill_modes(text)["aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"] is None
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(tmp_path, text)
    assert len(zone_fill_mode_candidates(root, config, _policy(), hashes)) == 1
