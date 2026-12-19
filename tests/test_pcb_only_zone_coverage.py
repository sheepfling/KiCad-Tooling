"""Board-only projects retain source-bound zone setting checks."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_zone_clearance_models import (
    PcbZoneClearanceMap,
    PcbZoneClearanceRequirement,
)
from kicad_tooling.hwrepo.pcb_zone_clearance_review import zone_clearance_candidates
from kicad_tooling.hwrepo.pcb_zone_pad_connection_models import (
    PcbZonePadConnectionMap,
    PcbZonePadConnectionRequirement,
)
from kicad_tooling.hwrepo.pcb_zone_pad_connection_review import zone_pad_connection_candidates
from kicad_tooling.hwrepo.pcb_zone_thermal_width_models import (
    PcbZoneThermalWidthMap,
    PcbZoneThermalWidthRequirement,
)
from kicad_tooling.hwrepo.pcb_zone_thermal_width_review import zone_thermal_width_candidates
from kicad_tooling.hwrepo.project_models import ProjectKind
from tests.pcb_board_settings_support import synthetic_pcb_board_settings_project

FIXTURES = Path(__file__).parent / "fixtures/design_lint"
UUID = "12345678-1234-5678-1234-567812345678"
pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


@pytest.mark.parametrize("theme", ("clearance", "thermal_width", "pad_connection"))
def test_zone_requirement_applies_to_board_only(tmp_path: Path, theme: str) -> None:
    if theme == "clearance":
        policy = DesignLintPolicy(
            pcb_zone_clearance_map=PcbZoneClearanceMap(
                requirements=(
                    PcbZoneClearanceRequirement(
                        zone_uuid=UUID, minimum_clearance_nm=500_000, basis="Synthetic"
                    ),
                )
            )
        )
        scan = zone_clearance_candidates
        fixture = "narrow"
    elif theme == "thermal_width":
        policy = DesignLintPolicy(
            pcb_zone_thermal_width_map=PcbZoneThermalWidthMap(
                requirements=(
                    PcbZoneThermalWidthRequirement(
                        zone_uuid=UUID, minimum_width_nm=500_000, basis="Synthetic"
                    ),
                )
            )
        )
        scan = zone_thermal_width_candidates
        fixture = "narrow"
    else:
        policy = DesignLintPolicy(
            pcb_zone_pad_connection_map=PcbZonePadConnectionMap(
                requirements=(
                    PcbZonePadConnectionRequirement(
                        zone_uuid=UUID, mode="solid", basis="Synthetic"
                    ),
                )
            )
        )
        scan = zone_pad_connection_candidates
        fixture = "none"
    board = (FIXTURES / f"pcb-zone-{theme.replace('_', '-')}/{fixture}.kicad_pcb").read_text(
        encoding="utf-8"
    )
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(
        tmp_path, board, kind=ProjectKind.PCB_ONLY
    )
    assert scan(root, config, policy, hashes)
