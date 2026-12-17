"""Review explicit area-mode island thresholds."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_zone_island_area_models import (
    PcbZoneIslandAreaMap,
    PcbZoneIslandAreaRequirement,
)
from kicad_tooling.hwrepo.pcb_zone_island_area_review import zone_island_area_candidates
from kicad_tooling.hwrepo.pcb_zone_island_area_source import configured_zone_island_areas
from tests.pcb_board_settings_support import synthetic_pcb_board_settings_project

FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-zone-island-area"
UUID = "12345678-1234-5678-1234-567812345678"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.zone_island_area_below_minimum"),
]


def _policy():
    return DesignLintPolicy(
        pcb_zone_island_area_map=PcbZoneIslandAreaMap(
            requirements=(
                PcbZoneIslandAreaRequirement(
                    zone_uuid=UUID, minimum_area_nm2=500_000_000_000, basis="Synthetic"
                ),
            )
        )
    )


@pytest.mark.parametrize(("name", "found"), (("small", True), ("boundary", False)))
def test_zone_island_area_boundary(tmp_path, name, found):
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(
        tmp_path, (FIXTURES / f"{name}.kicad_pcb").read_text()
    )
    assert bool(zone_island_area_candidates(root, config, _policy(), hashes)) is found


def test_inactive_and_invalid_area_settings(tmp_path):
    text = (FIXTURES / "small.kicad_pcb").read_text()
    assert (
        configured_zone_island_areas(
            text.replace("(island_removal_mode 2)", "(island_removal_mode 1)")
        )[UUID]
        is None
    )
    with pytest.raises(ValueError, match="square nanometers"):
        configured_zone_island_areas(text.replace("(island_area_min 0.3)", "(island_area_min -1)"))
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(tmp_path, text)
    with pytest.raises(ValueError, match="do not support KiCad"):
        from types import SimpleNamespace

        zone_island_area_candidates(
            root, SimpleNamespace(kind=config.kind, kicad_version="10.0.99"), _policy(), hashes
        )
