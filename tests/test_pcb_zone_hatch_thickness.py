"""Review source-bound, project-authored zone hatch thickness minima."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_zone_hatch_thickness_models import (
    PcbZoneHatchThicknessMap,
    PcbZoneHatchThicknessRequirement,
)
from kicad_tooling.hwrepo.pcb_zone_hatch_thickness_review import zone_hatch_thickness_candidates
from kicad_tooling.hwrepo.pcb_zone_hatch_thickness_source import configured_zone_hatch_thicknesses
from tests.pcb_board_settings_support import synthetic_pcb_board_settings_project

FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-zone-hatch-thickness"
UUID = "12345678-1234-5678-1234-567812345678"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.zone_hatch_thickness_below_minimum"),
]


def _policy(uuid=UUID):
    return DesignLintPolicy(
        pcb_zone_hatch_thickness_map=PcbZoneHatchThicknessMap(
            requirements=(
                PcbZoneHatchThicknessRequirement(
                    zone_uuid=uuid,
                    minimum_thickness_nm=500_000,
                    basis="Synthetic reviewed hatch thickness",
                ),
            )
        )
    )


@pytest.mark.parametrize(("name", "found"), (("narrow", True), ("boundary", False)))
def test_zone_hatch_thickness_boundary(tmp_path, name, found):
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(
        tmp_path, (FIXTURES / f"{name}.kicad_pcb").read_text()
    )
    candidates = zone_hatch_thickness_candidates(root, config, _policy(), hashes)
    assert bool(candidates) is found
    if found:
        assert candidates[0].evidence["configured_thickness_nm"] == ("300000",)


def test_missing_hatch_zone_stale_source_and_invalid_requirements(tmp_path):
    text = (FIXTURES / "narrow.kicad_pcb").read_text()
    root, _, board, config, hashes = synthetic_pcb_board_settings_project(tmp_path, text)
    with pytest.raises(ValueError, match="lacks an explicit"):
        zone_hatch_thickness_candidates(
            root, config, _policy("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"), hashes
        )
    board.write_text(text.replace("(hatch_thickness 0.3)", ""))
    assert configured_zone_hatch_thicknesses(board.read_text())[UUID] is None
    with pytest.raises(ValueError, match="differ from source-bound"):
        zone_hatch_thickness_candidates(root, config, _policy(), hashes)
    requirement = _policy().pcb_zone_hatch_thickness_map.requirements[0]
    with pytest.raises(ValidationError):
        PcbZoneHatchThicknessMap(requirements=(requirement, requirement))


def test_no_authored_requirement_is_quiet(tmp_path):
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(tmp_path, "(kicad_pcb)")
    assert not zone_hatch_thickness_candidates(root, config, DesignLintPolicy(), hashes)


def test_polygon_fill_does_not_establish_hatch_thickness(tmp_path):
    text = (FIXTURES / "narrow.kicad_pcb").read_text().replace("(mode hatch)", "")
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(tmp_path, text)
    assert configured_zone_hatch_thicknesses(text)[UUID] is None
    with pytest.raises(ValueError, match="lacks an explicit hatch thickness"):
        zone_hatch_thickness_candidates(root, config, _policy(), hashes)
