"""Review source-bound, project-authored zone hatch smoothing level settings."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_zone_hatch_smoothing_models import (
    PcbZoneHatchSmoothingMap,
    PcbZoneHatchSmoothingRequirement,
)
from kicad_tooling.hwrepo.pcb_zone_hatch_smoothing_review import zone_hatch_smoothing_candidates
from kicad_tooling.hwrepo.pcb_zone_hatch_smoothing_source import (
    configured_zone_hatch_smoothing_levels,
)
from tests.pcb_board_settings_support import synthetic_pcb_board_settings_project

FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-zone-hatch-smoothing"
UUID = "12345678-1234-5678-1234-567812345678"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.zone_hatch_smoothing_level_mismatch"),
]


def _policy(uuid=UUID):
    return DesignLintPolicy(
        pcb_zone_hatch_smoothing_map=PcbZoneHatchSmoothingMap(
            requirements=(
                PcbZoneHatchSmoothingRequirement(
                    zone_uuid=uuid,
                    level=2,
                    basis="Synthetic reviewed hatch smoothing level",
                ),
            )
        )
    )


@pytest.mark.parametrize(("name", "found"), (("narrow", True), ("boundary", False)))
def test_zone_hatch_smoothing_boundary(tmp_path, name, found):
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(
        tmp_path, (FIXTURES / f"{name}.kicad_pcb").read_text()
    )
    candidates = zone_hatch_smoothing_candidates(root, config, _policy(), hashes)
    assert bool(candidates) is found
    if found:
        assert candidates[0].evidence["configured_level"] == ("1",)


def test_missing_hatch_zone_stale_source_and_invalid_requirements(tmp_path):
    text = (FIXTURES / "narrow.kicad_pcb").read_text()
    root, _, board, config, hashes = synthetic_pcb_board_settings_project(tmp_path, text)
    with pytest.raises(ValueError, match="lacks an explicit"):
        zone_hatch_smoothing_candidates(
            root, config, _policy("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"), hashes
        )
    board.write_text(text.replace("(hatch_smoothing_level 1)", ""))
    assert configured_zone_hatch_smoothing_levels(board.read_text())[UUID] is None
    with pytest.raises(ValueError, match="differ from source-bound"):
        zone_hatch_smoothing_candidates(root, config, _policy(), hashes)
    requirement = _policy().pcb_zone_hatch_smoothing_map.requirements[0]
    with pytest.raises(ValidationError):
        PcbZoneHatchSmoothingMap(requirements=(requirement, requirement))


def test_no_authored_requirement_is_quiet(tmp_path):
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(tmp_path, "(kicad_pcb)")
    assert not zone_hatch_smoothing_candidates(root, config, DesignLintPolicy(), hashes)


def test_polygon_fill_does_not_establish_hatch_smoothing_level(tmp_path):
    text = (FIXTURES / "narrow.kicad_pcb").read_text().replace("(mode hatch)", "")
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(tmp_path, text)
    assert configured_zone_hatch_smoothing_levels(text)[UUID] is None
    with pytest.raises(ValueError, match="lacks an explicit hatch smoothing level"):
        zone_hatch_smoothing_candidates(root, config, _policy(), hashes)


def test_unknown_smoothing_level_is_rejected():
    text = (FIXTURES / "narrow.kicad_pcb").read_text()
    with pytest.raises(ValueError, match="Invalid zone hatch smoothing level"):
        configured_zone_hatch_smoothing_levels(
            text.replace("(hatch_smoothing_level 1)", "(hatch_smoothing_level invalid)")
        )
