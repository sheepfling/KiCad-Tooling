"""Source-bound PCB and schematic settings reachability cases."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from typing import cast

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.pcb_board_thickness_models import PcbBoardThicknessMap
from kicad_tooling.hwrepo.pcb_board_thickness_review import board_thickness_candidates
from kicad_tooling.hwrepo.pcb_connection_width_minimum_models import PcbConnectionWidthMinimumMap
from kicad_tooling.hwrepo.pcb_connection_width_minimum_review import (
    connection_width_minimum_candidates,
)
from kicad_tooling.hwrepo.pcb_copper_stack_models import PcbCopperStackMap
from kicad_tooling.hwrepo.pcb_copper_stack_review import copper_stack_candidates
from kicad_tooling.hwrepo.pcb_thermal_spoke_minimum_models import PcbThermalSpokeMinimumMap
from kicad_tooling.hwrepo.pcb_thermal_spoke_minimum_review import thermal_spoke_minimum_candidates
from kicad_tooling.hwrepo.pcb_zone_clearance_models import (
    PcbZoneClearanceMap,
    PcbZoneClearanceRequirement,
)
from kicad_tooling.hwrepo.pcb_zone_clearance_review import zone_clearance_candidates
from kicad_tooling.hwrepo.pcb_zone_fill_mode_models import (
    PcbZoneFillModeMap,
    PcbZoneFillModeRequirement,
)
from kicad_tooling.hwrepo.pcb_zone_fill_mode_review import zone_fill_mode_candidates
from kicad_tooling.hwrepo.pcb_zone_hatch_border_models import (
    PcbZoneHatchBorderMap,
    PcbZoneHatchBorderRequirement,
)
from kicad_tooling.hwrepo.pcb_zone_hatch_border_review import zone_hatch_border_candidates
from kicad_tooling.hwrepo.pcb_zone_hatch_gap_models import (
    PcbZoneHatchGapMap,
    PcbZoneHatchGapRequirement,
)
from kicad_tooling.hwrepo.pcb_zone_hatch_gap_review import zone_hatch_gap_candidates
from kicad_tooling.hwrepo.pcb_zone_hatch_hole_area_models import (
    PcbZoneHatchHoleAreaMap,
    PcbZoneHatchHoleAreaRequirement,
)
from kicad_tooling.hwrepo.pcb_zone_hatch_hole_area_review import zone_hatch_hole_area_candidates
from kicad_tooling.hwrepo.pcb_zone_hatch_orientation_models import (
    PcbZoneHatchOrientationMap,
    PcbZoneHatchOrientationRequirement,
)
from kicad_tooling.hwrepo.pcb_zone_hatch_orientation_review import zone_hatch_orientation_candidates
from kicad_tooling.hwrepo.pcb_zone_hatch_smoothing_models import (
    PcbZoneHatchSmoothingMap,
    PcbZoneHatchSmoothingRequirement,
)
from kicad_tooling.hwrepo.pcb_zone_hatch_smoothing_review import zone_hatch_smoothing_candidates
from kicad_tooling.hwrepo.pcb_zone_hatch_smoothing_value_models import (
    PcbZoneHatchSmoothingValueMap,
    PcbZoneHatchSmoothingValueRequirement,
)
from kicad_tooling.hwrepo.pcb_zone_hatch_smoothing_value_review import (
    zone_hatch_smoothing_value_candidates,
)
from kicad_tooling.hwrepo.pcb_zone_hatch_thickness_models import (
    PcbZoneHatchThicknessMap,
    PcbZoneHatchThicknessRequirement,
)
from kicad_tooling.hwrepo.pcb_zone_hatch_thickness_review import zone_hatch_thickness_candidates
from kicad_tooling.hwrepo.pcb_zone_island_area_models import (
    PcbZoneIslandAreaMap,
    PcbZoneIslandAreaRequirement,
)
from kicad_tooling.hwrepo.pcb_zone_island_area_review import zone_island_area_candidates
from kicad_tooling.hwrepo.pcb_zone_island_removal_models import (
    PcbZoneIslandRemovalMap,
    PcbZoneIslandRemovalRequirement,
)
from kicad_tooling.hwrepo.pcb_zone_island_removal_review import zone_island_removal_candidates
from kicad_tooling.hwrepo.pcb_zone_pad_connection_models import (
    PcbZonePadConnectionMap,
    PcbZonePadConnectionRequirement,
)
from kicad_tooling.hwrepo.pcb_zone_pad_connection_review import zone_pad_connection_candidates
from kicad_tooling.hwrepo.pcb_zone_priority_models import (
    PcbZonePriorityMap,
    PcbZonePriorityRequirement,
)
from kicad_tooling.hwrepo.pcb_zone_priority_review import zone_priority_candidates
from kicad_tooling.hwrepo.pcb_zone_thermal_gap_models import (
    PcbZoneThermalGapMap,
    PcbZoneThermalGapRequirement,
)
from kicad_tooling.hwrepo.pcb_zone_thermal_gap_review import zone_thermal_gap_candidates
from kicad_tooling.hwrepo.pcb_zone_thermal_width_models import (
    PcbZoneThermalWidthMap,
    PcbZoneThermalWidthRequirement,
)
from kicad_tooling.hwrepo.pcb_zone_thermal_width_review import zone_thermal_width_candidates
from kicad_tooling.hwrepo.pcb_zone_thickness_models import (
    PcbZoneThicknessMap,
    PcbZoneThicknessRequirement,
)
from kicad_tooling.hwrepo.pcb_zone_thickness_review import zone_thickness_candidates
from kicad_tooling.hwrepo.project_models import ProjectConfig, ProjectKind
from kicad_tooling.hwrepo.schematic_erc_exclusions import schematic_erc_exclusion_candidates
from kicad_tooling.hwrepo.schematic_erc_pin_matrix import core_pin_matrix_relaxation_candidates
from kicad_tooling.hwrepo.schematic_erc_severity_review import (
    ignored_core_erc_check_candidates,
    warning_core_erc_check_candidates,
)
from tests.pcb_board_settings_support import synthetic_pcb_board_settings_project
from tests.pcb_drill_minimum_support import synthetic_pcb_settings_project

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures/design_lint"


def settings_rule_ids() -> set[str]:
    """Run source-bound settings checks against synthetic files."""
    result: set[str] = set()
    with TemporaryDirectory(prefix="lint-catalog-settings-") as temporary:
        root = Path(temporary)
        for name, source, policy, scan in (
            (
                "thickness",
                "pcb-board-thickness/thin.kicad_pcb",
                DesignLintPolicy(
                    pcb_board_thickness_map=PcbBoardThicknessMap(
                        basis="Synthetic",
                        minimum_thickness_nm=1_500_000,
                        maximum_thickness_nm=1_700_000,
                    )
                ),
                board_thickness_candidates,
            ),
            (
                "zone-thickness",
                "pcb-zone-thickness/narrow.kicad_pcb",
                DesignLintPolicy(
                    pcb_zone_thickness_map=PcbZoneThicknessMap(
                        requirements=(
                            PcbZoneThicknessRequirement(
                                zone_uuid="12345678-1234-5678-1234-567812345678",
                                minimum_thickness_nm=500_000,
                                basis="Synthetic",
                            ),
                        )
                    )
                ),
                zone_thickness_candidates,
            ),
            (
                "zone-hatch-hole-area",
                "pcb-zone-hatch-hole-area/small.kicad_pcb",
                DesignLintPolicy(
                    pcb_zone_hatch_hole_area_map=PcbZoneHatchHoleAreaMap(
                        requirements=(
                            PcbZoneHatchHoleAreaRequirement(
                                zone_uuid="12345678-1234-5678-1234-567812345678",
                                minimum_area_nm2=500_000_000_000,
                                basis="Synthetic",
                            ),
                        )
                    )
                ),
                zone_hatch_hole_area_candidates,
            ),
            (
                "zone-island-area",
                "pcb-zone-island-area/small.kicad_pcb",
                DesignLintPolicy(
                    pcb_zone_island_area_map=PcbZoneIslandAreaMap(
                        requirements=(
                            PcbZoneIslandAreaRequirement(
                                zone_uuid="12345678-1234-5678-1234-567812345678",
                                minimum_area_nm2=500_000_000_000,
                                basis="Synthetic",
                            ),
                        )
                    )
                ),
                zone_island_area_candidates,
            ),
            (
                "zone-fill-mode",
                "pcb-zone-fill-mode/polygons.kicad_pcb",
                DesignLintPolicy(
                    pcb_zone_fill_mode_map=PcbZoneFillModeMap(
                        requirements=(
                            PcbZoneFillModeRequirement(
                                zone_uuid="12345678-1234-5678-1234-567812345678",
                                mode="hatch",
                                basis="Synthetic",
                            ),
                        )
                    )
                ),
                zone_fill_mode_candidates,
            ),
            (
                "zone-island-removal",
                "pcb-zone-island-removal/always.kicad_pcb",
                DesignLintPolicy(
                    pcb_zone_island_removal_map=PcbZoneIslandRemovalMap(
                        requirements=(
                            PcbZoneIslandRemovalRequirement(
                                zone_uuid="12345678-1234-5678-1234-567812345678",
                                mode="never",
                                basis="Synthetic",
                            ),
                        )
                    )
                ),
                zone_island_removal_candidates,
            ),
            (
                "zone-priority",
                "pcb-zone-priority/low.kicad_pcb",
                DesignLintPolicy(
                    pcb_zone_priority_map=PcbZonePriorityMap(
                        requirements=(
                            PcbZonePriorityRequirement(
                                zone_uuid="12345678-1234-5678-1234-567812345678",
                                priority=2,
                                basis="Synthetic",
                            ),
                        )
                    )
                ),
                zone_priority_candidates,
            ),
            (
                "zone-pad-connection",
                "pcb-zone-pad-connection/solid.kicad_pcb",
                DesignLintPolicy(
                    pcb_zone_pad_connection_map=PcbZonePadConnectionMap(
                        requirements=(
                            PcbZonePadConnectionRequirement(
                                zone_uuid="12345678-1234-5678-1234-567812345678",
                                mode="thermal",
                                basis="Synthetic",
                            ),
                        )
                    )
                ),
                zone_pad_connection_candidates,
            ),
            (
                "zone-clearance",
                "pcb-zone-clearance/narrow.kicad_pcb",
                DesignLintPolicy(
                    pcb_zone_clearance_map=PcbZoneClearanceMap(
                        requirements=(
                            PcbZoneClearanceRequirement(
                                zone_uuid="12345678-1234-5678-1234-567812345678",
                                minimum_clearance_nm=500_000,
                                basis="Synthetic",
                            ),
                        )
                    )
                ),
                zone_clearance_candidates,
            ),
            (
                "zone-hatch-orientation",
                "pcb-zone-hatch-orientation/narrow.kicad_pcb",
                DesignLintPolicy(
                    pcb_zone_hatch_orientation_map=PcbZoneHatchOrientationMap(
                        requirements=(
                            PcbZoneHatchOrientationRequirement(
                                zone_uuid="12345678-1234-5678-1234-567812345678",
                                orientation_udeg=90_000_000,
                                basis="Synthetic",
                            ),
                        )
                    )
                ),
                zone_hatch_orientation_candidates,
            ),
            (
                "zone-hatch-smoothing-value",
                "pcb-zone-hatch-smoothing-value/narrow.kicad_pcb",
                DesignLintPolicy(
                    pcb_zone_hatch_smoothing_value_map=PcbZoneHatchSmoothingValueMap(
                        requirements=(
                            PcbZoneHatchSmoothingValueRequirement(
                                zone_uuid="12345678-1234-5678-1234-567812345678",
                                algorithm=90_000_000,
                                basis="Synthetic",
                            ),
                        )
                    )
                ),
                zone_hatch_smoothing_value_candidates,
            ),
            (
                "zone-hatch-smoothing",
                "pcb-zone-hatch-smoothing/narrow.kicad_pcb",
                DesignLintPolicy(
                    pcb_zone_hatch_smoothing_map=PcbZoneHatchSmoothingMap(
                        requirements=(
                            PcbZoneHatchSmoothingRequirement(
                                zone_uuid="12345678-1234-5678-1234-567812345678",
                                algorithm=90_000_000,
                                basis="Synthetic",
                            ),
                        )
                    )
                ),
                zone_hatch_smoothing_candidates,
            ),
            (
                "zone-hatch-border",
                "pcb-zone-hatch-border/narrow.kicad_pcb",
                DesignLintPolicy(
                    pcb_zone_hatch_border_map=PcbZoneHatchBorderMap(
                        requirements=(
                            PcbZoneHatchBorderRequirement(
                                zone_uuid="12345678-1234-5678-1234-567812345678",
                                algorithm=90_000_000,
                                basis="Synthetic",
                            ),
                        )
                    )
                ),
                zone_hatch_border_candidates,
            ),
            (
                "zone-hatch-thickness",
                "pcb-zone-hatch-thickness/narrow.kicad_pcb",
                DesignLintPolicy(
                    pcb_zone_hatch_thickness_map=PcbZoneHatchThicknessMap(
                        requirements=(
                            PcbZoneHatchThicknessRequirement(
                                zone_uuid="12345678-1234-5678-1234-567812345678",
                                minimum_thickness_nm=500_000,
                                basis="Synthetic",
                            ),
                        )
                    )
                ),
                zone_hatch_thickness_candidates,
            ),
            (
                "zone-hatch-gap",
                "pcb-zone-hatch-gap/narrow.kicad_pcb",
                DesignLintPolicy(
                    pcb_zone_hatch_gap_map=PcbZoneHatchGapMap(
                        requirements=(
                            PcbZoneHatchGapRequirement(
                                zone_uuid="12345678-1234-5678-1234-567812345678",
                                minimum_gap_nm=500_000,
                                basis="Synthetic",
                            ),
                        )
                    )
                ),
                zone_hatch_gap_candidates,
            ),
            (
                "zone-gap",
                "pcb-zone-thermal-gap/narrow.kicad_pcb",
                DesignLintPolicy(
                    pcb_zone_thermal_gap_map=PcbZoneThermalGapMap(
                        requirements=(
                            PcbZoneThermalGapRequirement(
                                zone_uuid="12345678-1234-5678-1234-567812345678",
                                minimum_gap_nm=500_000,
                                basis="Synthetic",
                            ),
                        )
                    )
                ),
                zone_thermal_gap_candidates,
            ),
            (
                "zone-width",
                "pcb-zone-thermal-width/narrow.kicad_pcb",
                DesignLintPolicy(
                    pcb_zone_thermal_width_map=PcbZoneThermalWidthMap(
                        requirements=(
                            PcbZoneThermalWidthRequirement(
                                zone_uuid="12345678-1234-5678-1234-567812345678",
                                minimum_width_nm=500_000,
                                basis="Synthetic",
                            ),
                        )
                    )
                ),
                zone_thermal_width_candidates,
            ),
            (
                "stack",
                "pcb-copper-stack/two.kicad_pcb",
                DesignLintPolicy(
                    pcb_copper_stack_map=PcbCopperStackMap(
                        basis="Synthetic", copper_layers=("F.Cu", "In1.Cu", "In2.Cu", "B.Cu")
                    )
                ),
                copper_stack_candidates,
            ),
        ):
            project, _, _, config, hashes = synthetic_pcb_board_settings_project(
                root / name, (FIXTURES / source).read_text(encoding="utf-8")
            )
            result.update(item.rule_id for item in scan(project, config, policy, hashes))
        for name, source, policy, scan in (
            (
                "spokes",
                "pcb-thermal-spoke-minimum/underconfigured.kicad_pro",
                DesignLintPolicy(
                    pcb_thermal_spoke_minimum_map=PcbThermalSpokeMinimumMap(
                        basis="Synthetic", minimum_resolved_spokes=3
                    )
                ),
                thermal_spoke_minimum_candidates,
            ),
            (
                "width",
                "pcb-connection-width-minimum/underconfigured.kicad_pro",
                DesignLintPolicy(
                    pcb_connection_width_minimum_map=PcbConnectionWidthMinimumMap(
                        basis="Synthetic", minimum_connection_width_nm=400_000
                    )
                ),
                connection_width_minimum_candidates,
            ),
        ):
            project, _, config, hashes = synthetic_pcb_settings_project(
                root / name, (FIXTURES / source).read_text(encoding="utf-8")
            )
            result.update(item.rule_id for item in scan(project, config, policy, hashes))
        relative = "synthetic.kicad_pro"
        project = root / relative
        matrix = [[0] * 12 for _ in range(12)]
        matrix[8][8] = 1
        project.write_text(
            json.dumps(
                {
                    "erc": {
                        "rule_severities": {
                            "power_pin_not_driven": "ignore",
                            "pin_not_connected": "warning",
                        },
                        "erc_exclusions": ["pin_not_connected|10|20|id|aux"],
                        "pin_map": matrix,
                    }
                }
            ),
            encoding="utf-8",
        )
        config = cast(
            ProjectConfig,
            SimpleNamespace(kind=ProjectKind.SCHEMATIC, project=relative, kicad_version="10.0.5"),
        )
        hashes = {relative: digest(project)}
        for scan in (
            ignored_core_erc_check_candidates,
            warning_core_erc_check_candidates,
            schematic_erc_exclusion_candidates,
            core_pin_matrix_relaxation_candidates,
        ):
            result.update(item.rule_id for item in scan(root, config, hashes))
    return result
