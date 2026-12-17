"""Review source-bound, project-authored zone thermal bridge minima."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_zone_thermal_gap_models import (
    PcbZoneThermalGapMap,
    PcbZoneThermalGapRequirement,
)
from kicad_tooling.hwrepo.pcb_zone_thermal_gap_review import zone_thermal_gap_candidates
from kicad_tooling.hwrepo.pcb_zone_thermal_gap_source import configured_zone_thermal_gaps
from tests.pcb_board_settings_support import synthetic_pcb_board_settings_project

FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-zone-thermal-gap"
UUID = "12345678-1234-5678-1234-567812345678"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.zone_thermal_gap_below_minimum"),
]


def _policy(uuid=UUID):
    return DesignLintPolicy(
        pcb_zone_thermal_gap_map=PcbZoneThermalGapMap(
            requirements=(
                PcbZoneThermalGapRequirement(
                    zone_uuid=uuid,
                    minimum_gap_nm=500_000,
                    basis="Synthetic reviewed thermal connection",
                ),
            )
        )
    )


@pytest.mark.parametrize(("name", "found"), (("narrow", True), ("boundary", False)))
def test_zone_gap_boundary(tmp_path, name, found):
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(
        tmp_path, (FIXTURES / f"{name}.kicad_pcb").read_text()
    )
    candidates = zone_thermal_gap_candidates(root, config, _policy(), hashes)
    assert bool(candidates) is found
    if found:
        assert candidates[0].evidence["configured_gap_nm"] == ("300000",)


def test_missing_zone_stale_source_and_invalid_requirements(tmp_path):
    text = (FIXTURES / "narrow.kicad_pcb").read_text()
    root, _, board, config, hashes = synthetic_pcb_board_settings_project(tmp_path, text)
    with pytest.raises(ValueError, match="lacks an explicit"):
        zone_thermal_gap_candidates(
            root, config, _policy("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"), hashes
        )
    board.write_text(text.replace("(thermal_gap 0.3)", ""))
    assert configured_zone_thermal_gaps(board.read_text())[UUID] is None
    with pytest.raises(ValueError, match="differ from source-bound"):
        zone_thermal_gap_candidates(root, config, _policy(), hashes)
    requirement = _policy().pcb_zone_thermal_gap_map.requirements[0]
    with pytest.raises(ValidationError):
        PcbZoneThermalGapMap(requirements=(requirement, requirement))


def test_no_authored_requirement_is_quiet(tmp_path):
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(tmp_path, "(kicad_pcb)")
    assert not zone_thermal_gap_candidates(root, config, DesignLintPolicy(), hashes)
