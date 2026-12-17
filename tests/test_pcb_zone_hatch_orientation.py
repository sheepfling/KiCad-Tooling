"""Review source-bound, project-authored zone hatch orientation settings."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_zone_hatch_orientation_models import (
    PcbZoneHatchOrientationMap,
    PcbZoneHatchOrientationRequirement,
)
from kicad_tooling.hwrepo.pcb_zone_hatch_orientation_review import zone_hatch_orientation_candidates
from kicad_tooling.hwrepo.pcb_zone_hatch_orientation_source import (
    configured_zone_hatch_orientations,
)
from tests.pcb_board_settings_support import synthetic_pcb_board_settings_project

FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-zone-hatch-orientation"
UUID = "12345678-1234-5678-1234-567812345678"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.zone_hatch_orientation_mismatch"),
]


def _policy(uuid=UUID):
    return DesignLintPolicy(
        pcb_zone_hatch_orientation_map=PcbZoneHatchOrientationMap(
            requirements=(
                PcbZoneHatchOrientationRequirement(
                    zone_uuid=uuid,
                    orientation_udeg=90_000_000,
                    basis="Synthetic reviewed hatch orientation",
                ),
            )
        )
    )


@pytest.mark.parametrize(("name", "found"), (("narrow", True), ("boundary", False)))
def test_zone_hatch_orientation_boundary(tmp_path, name, found):
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(
        tmp_path, (FIXTURES / f"{name}.kicad_pcb").read_text()
    )
    candidates = zone_hatch_orientation_candidates(root, config, _policy(), hashes)
    assert bool(candidates) is found
    if found:
        assert candidates[0].evidence["configured_orientation_udeg"] == ("37000000",)


def test_missing_hatch_zone_stale_source_and_invalid_requirements(tmp_path):
    text = (FIXTURES / "narrow.kicad_pcb").read_text()
    root, _, board, config, hashes = synthetic_pcb_board_settings_project(tmp_path, text)
    with pytest.raises(ValueError, match="lacks an explicit"):
        zone_hatch_orientation_candidates(
            root, config, _policy("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"), hashes
        )
    board.write_text(text.replace("(hatch_orientation 37)", ""))
    assert configured_zone_hatch_orientations(board.read_text())[UUID] is None
    with pytest.raises(ValueError, match="differ from source-bound"):
        zone_hatch_orientation_candidates(root, config, _policy(), hashes)
    requirement = _policy().pcb_zone_hatch_orientation_map.requirements[0]
    with pytest.raises(ValidationError):
        PcbZoneHatchOrientationMap(requirements=(requirement, requirement))


def test_no_authored_requirement_is_quiet(tmp_path):
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(tmp_path, "(kicad_pcb)")
    assert not zone_hatch_orientation_candidates(root, config, DesignLintPolicy(), hashes)


def test_polygon_fill_does_not_establish_hatch_orientation(tmp_path):
    text = (FIXTURES / "narrow.kicad_pcb").read_text().replace("(mode hatch)", "")
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(tmp_path, text)
    assert configured_zone_hatch_orientations(text)[UUID] is None
    with pytest.raises(ValueError, match="lacks an explicit hatch orientation"):
        zone_hatch_orientation_candidates(root, config, _policy(), hashes)


@pytest.mark.parametrize(
    ("angle", "expected"), (("0", 0), ("-90", 270_000_000), ("397", 37_000_000))
)
def test_equivalent_angles_are_normalized(angle, expected):
    from kicad_tooling.hwrepo.pcb_zone_hatch_orientation_source import hatch_angle_microdegrees

    assert hatch_angle_microdegrees(angle) == expected


@pytest.mark.parametrize("angle", ("NaN", "Infinity", "0.0000001", "invalid"))
def test_invalid_angles_are_rejected(angle):
    from kicad_tooling.hwrepo.pcb_zone_hatch_orientation_source import hatch_angle_microdegrees

    with pytest.raises(ValueError):
        hatch_angle_microdegrees(angle)
