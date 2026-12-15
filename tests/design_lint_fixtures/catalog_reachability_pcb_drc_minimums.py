"""Source-bound reachability cases for authored PCB DRC fabrication minima."""

from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_project_inspection import inspect_design_lint_summary
from kicad_tooling.hwrepo.pcb_clearance_minimum_models import PcbClearanceMinimumMap
from kicad_tooling.hwrepo.pcb_clearance_minimum_review import clearance_minimum_candidates
from kicad_tooling.hwrepo.pcb_copper_edge_clearance_minimum_models import (
    PcbCopperEdgeClearanceMinimumMap,
)
from kicad_tooling.hwrepo.pcb_copper_edge_clearance_minimum_review import (
    copper_edge_clearance_minimum_candidates,
)
from kicad_tooling.hwrepo.pcb_copper_hole_clearance_minimum_models import (
    PcbCopperHoleClearanceMinimumMap,
)
from kicad_tooling.hwrepo.pcb_copper_hole_clearance_minimum_review import (
    copper_hole_clearance_minimum_candidates,
)
from kicad_tooling.hwrepo.pcb_drill_minimum_models import PcbDrillMinimumMap
from kicad_tooling.hwrepo.pcb_drill_minimum_review import plated_hole_drill_minimum_candidates
from kicad_tooling.hwrepo.pcb_hole_to_hole_clearance_minimum_models import (
    PcbHoleToHoleClearanceMinimumMap,
)
from kicad_tooling.hwrepo.pcb_hole_to_hole_clearance_minimum_review import (
    hole_to_hole_clearance_minimum_candidates,
)
from kicad_tooling.hwrepo.pcb_microvia_drill_minimum_models import PcbMicroviaDrillMinimumMap
from kicad_tooling.hwrepo.pcb_microvia_drill_minimum_review import microvia_drill_minimum_candidates
from kicad_tooling.hwrepo.pcb_silkscreen_text_height_minimum_models import (
    PcbSilkscreenTextHeightMinimumMap,
)
from kicad_tooling.hwrepo.pcb_silkscreen_text_height_minimum_review import (
    silkscreen_text_height_minimum_candidates,
)
from kicad_tooling.hwrepo.pcb_silkscreen_text_thickness_minimum_models import (
    PcbSilkscreenTextThicknessMinimumMap,
)
from kicad_tooling.hwrepo.pcb_silkscreen_text_thickness_minimum_review import (
    silkscreen_text_thickness_minimum_candidates,
)
from kicad_tooling.hwrepo.pcb_solder_mask_web_minimum_models import PcbSolderMaskWebMinimumMap
from kicad_tooling.hwrepo.pcb_solder_mask_web_minimum_review import (
    solder_mask_web_minimum_candidates,
)
from kicad_tooling.hwrepo.pcb_track_width_minimum_review import track_width_minimum_candidates
from kicad_tooling.hwrepo.pcb_track_width_models import PcbTrackWidthMinimumMap
from kicad_tooling.hwrepo.pcb_via_annular_width_models import PcbViaAnnularWidthMap
from kicad_tooling.hwrepo.pcb_via_annular_width_review import via_annular_width_minimum_candidates
from kicad_tooling.hwrepo.pcb_via_diameter_models import PcbViaDiameterMinimumMap
from kicad_tooling.hwrepo.pcb_via_diameter_review import via_diameter_minimum_candidates
from tests.pcb_board_settings_support import synthetic_pcb_board_settings_project
from tests.pcb_drill_minimum_support import synthetic_pcb_settings_project
from tests.test_design_lint_mcp_parity_pcb_silkscreen_clearance_minimum import (
    _project as _silk_clearance_project,
)

FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "fixtures/design_lint"


def pcb_drc_minimum_rule_ids() -> set[str]:
    """Emit project-authored fabrication-minimum findings from hashed settings."""
    cases = (
        (
            "pcb-clearance-minimum",
            PcbClearanceMinimumMap(
                basis="Synthetic reviewed copper-clearance fabrication capability",
                minimum_clearance_nm=300_000,
            ),
            "pcb_clearance_minimum_map",
            clearance_minimum_candidates,
        ),
        (
            "pcb-track-width-minimum",
            PcbTrackWidthMinimumMap(
                basis="Synthetic reviewed track-width capability",
                minimum_track_width_nm=300_000,
            ),
            "pcb_track_width_minimum_map",
            track_width_minimum_candidates,
        ),
        (
            "pcb-copper-edge-clearance-minimum",
            PcbCopperEdgeClearanceMinimumMap(
                basis="Synthetic reviewed copper-to-edge fabrication capability",
                minimum_copper_edge_clearance_nm=300_000,
            ),
            "pcb_copper_edge_clearance_minimum_map",
            copper_edge_clearance_minimum_candidates,
        ),
        (
            "pcb-copper-hole-clearance-minimum",
            PcbCopperHoleClearanceMinimumMap(
                basis="Synthetic reviewed copper-to-hole fabrication capability",
                minimum_copper_hole_clearance_nm=300_000,
            ),
            "pcb_copper_hole_clearance_minimum_map",
            copper_hole_clearance_minimum_candidates,
        ),
        (
            "pcb-hole-to-hole-clearance-minimum",
            PcbHoleToHoleClearanceMinimumMap(
                basis="Synthetic reviewed hole-to-hole fabrication capability",
                minimum_hole_to_hole_clearance_nm=400_000,
            ),
            "pcb_hole_to_hole_clearance_minimum_map",
            hole_to_hole_clearance_minimum_candidates,
        ),
        (
            "pcb-drill-minimum",
            PcbDrillMinimumMap(
                basis="Synthetic reviewed PTH capability", minimum_plated_hole_drill_nm=200_000
            ),
            "pcb_drill_minimum_map",
            plated_hole_drill_minimum_candidates,
        ),
        (
            "pcb-microvia-drill-minimum",
            PcbMicroviaDrillMinimumMap(
                basis="Synthetic reviewed microvia capability", minimum_microvia_drill_nm=200_000
            ),
            "pcb_microvia_drill_minimum_map",
            microvia_drill_minimum_candidates,
        ),
        (
            "pcb-via-annular-width-minimum",
            PcbViaAnnularWidthMap(
                basis="Synthetic reviewed via annular capability",
                minimum_via_annular_width_nm=200_000,
            ),
            "pcb_via_annular_width_map",
            via_annular_width_minimum_candidates,
        ),
        (
            "pcb-via-diameter-minimum",
            PcbViaDiameterMinimumMap(
                basis="Synthetic reviewed via-diameter capability",
                minimum_via_diameter_nm=500_000,
            ),
            "pcb_via_diameter_minimum_map",
            via_diameter_minimum_candidates,
        ),
        (
            "pcb-silkscreen-text-height-minimum",
            PcbSilkscreenTextHeightMinimumMap(
                basis="Synthetic reviewed manufacturer text-height requirement",
                minimum_silkscreen_text_height_nm=300_000,
            ),
            "pcb_silkscreen_text_height_minimum_map",
            silkscreen_text_height_minimum_candidates,
        ),
        (
            "pcb-silkscreen-text-thickness-minimum",
            PcbSilkscreenTextThicknessMinimumMap(
                basis="Synthetic reviewed manufacturer text-thickness requirement",
                minimum_silkscreen_text_thickness_nm=100_000,
            ),
            "pcb_silkscreen_text_thickness_minimum_map",
            silkscreen_text_thickness_minimum_candidates,
        ),
    )
    emitted: set[str] = set()
    with TemporaryDirectory(prefix="design-lint-pcb-drc-minimums-") as temporary:
        root = Path(temporary)
        for name, requirement, policy_field, scan in cases:
            settings_name = (
                "weaker.kicad_pro"
                if name == "pcb-hole-to-hole-clearance-minimum"
                else "underconfigured.kicad_pro"
            )
            settings = (FIXTURE_ROOT / name / settings_name).read_text(encoding="utf-8")
            project_root, _project, config, source_hashes = synthetic_pcb_settings_project(
                root / name,
                settings,
            )
            policy = DesignLintPolicy(**{policy_field: requirement})
            emitted.update(
                item.rule_id for item in scan(project_root, config, policy, source_hashes)
            )
    with TemporaryDirectory(prefix="design-lint-pcb-drc-board-minimums-") as temporary:
        board = FIXTURE_ROOT / "pcb-solder-mask-web-minimum" / "underconfigured.kicad_pcb"
        root, _project, _source, config, source_hashes = synthetic_pcb_board_settings_project(
            Path(temporary),
            board.read_text(encoding="utf-8"),
        )
        policy = DesignLintPolicy(
            pcb_solder_mask_web_minimum_map=PcbSolderMaskWebMinimumMap(
                basis="Synthetic reviewed solder-mask web capability",
                minimum_solder_mask_web_width_nm=400_000,
            )
        )
        emitted.update(
            item.rule_id
            for item in solder_mask_web_minimum_candidates(root, config, policy, source_hashes)
        )
    with TemporaryDirectory(prefix="design-lint-pcb-silk-clearance-rule-") as temporary:
        root, native_summary = _silk_clearance_project(Path(temporary), "fault.kicad_dru")
        report = inspect_design_lint_summary(root, "controller", native_summary)
        emitted.update(item.rule_id for item in report.findings)
    return emitted
