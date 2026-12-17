"""Review source-bound, project-authored zone hatch smoothing value settings."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_zone_hatch_smoothing_value_models import (
    PcbZoneHatchSmoothingValueMap,
    PcbZoneHatchSmoothingValueRequirement,
)
from kicad_tooling.hwrepo.pcb_zone_hatch_smoothing_value_review import (
    zone_hatch_smoothing_value_candidates,
)
from kicad_tooling.hwrepo.pcb_zone_hatch_smoothing_value_source import (
    configured_zone_hatch_smoothing_values,
)
from tests.pcb_board_settings_support import synthetic_pcb_board_settings_project

FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-zone-hatch-smoothing-value"
UUID = "12345678-1234-5678-1234-567812345678"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.zone_hatch_smoothing_value_mismatch"),
]


def _policy(uuid=UUID):
    return DesignLintPolicy(
        pcb_zone_hatch_smoothing_value_map=PcbZoneHatchSmoothingValueMap(
            requirements=(
                PcbZoneHatchSmoothingValueRequirement(
                    zone_uuid=uuid,
                    value_ppm=750_000,
                    basis="Synthetic reviewed hatch smoothing value",
                ),
            )
        )
    )


@pytest.mark.parametrize(("name", "found"), (("narrow", True), ("boundary", False)))
def test_zone_hatch_smoothing_value_boundary(tmp_path, name, found):
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(
        tmp_path, (FIXTURES / f"{name}.kicad_pcb").read_text()
    )
    candidates = zone_hatch_smoothing_value_candidates(root, config, _policy(), hashes)
    assert bool(candidates) is found
    if found:
        assert candidates[0].evidence["configured_ppm"] == ("250000",)


def test_missing_hatch_zone_stale_source_and_invalid_requirements(tmp_path):
    text = (FIXTURES / "narrow.kicad_pcb").read_text()
    root, _, board, config, hashes = synthetic_pcb_board_settings_project(tmp_path, text)
    with pytest.raises(ValueError, match="lacks an explicit"):
        zone_hatch_smoothing_value_candidates(
            root, config, _policy("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"), hashes
        )
    board.write_text(text.replace("(hatch_smoothing_value 0.25)", ""))
    assert configured_zone_hatch_smoothing_values(board.read_text())[UUID] is None
    with pytest.raises(ValueError, match="differ from source-bound"):
        zone_hatch_smoothing_value_candidates(root, config, _policy(), hashes)
    requirement = _policy().pcb_zone_hatch_smoothing_value_map.requirements[0]
    with pytest.raises(ValidationError):
        PcbZoneHatchSmoothingValueMap(requirements=(requirement, requirement))


def test_no_authored_requirement_is_quiet(tmp_path):
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(tmp_path, "(kicad_pcb)")
    assert not zone_hatch_smoothing_value_candidates(root, config, DesignLintPolicy(), hashes)


def test_polygon_fill_does_not_establish_hatch_smoothing_level(tmp_path):
    text = (FIXTURES / "narrow.kicad_pcb").read_text().replace("(mode hatch)", "")
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(tmp_path, text)
    assert configured_zone_hatch_smoothing_values(text)[UUID] is None
    with pytest.raises(ValueError, match="lacks an explicit hatch smoothing value"):
        zone_hatch_smoothing_value_candidates(root, config, _policy(), hashes)


def test_invalid_smoothing_value_is_rejected():
    text = (FIXTURES / "narrow.kicad_pcb").read_text()
    with pytest.raises(ValueError, match="Invalid hatch smoothing value"):
        configured_zone_hatch_smoothing_values(
            text.replace("(hatch_smoothing_value 0.25)", "(hatch_smoothing_value invalid)")
        )
