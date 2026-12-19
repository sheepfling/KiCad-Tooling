"""Board-only projects retain authored PCB settings coverage."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_solder_mask_web_minimum_models import PcbSolderMaskWebMinimumMap
from kicad_tooling.hwrepo.pcb_solder_mask_web_minimum_review import (
    solder_mask_web_minimum_candidates,
)
from kicad_tooling.hwrepo.project_models import ProjectKind
from tests.pcb_board_settings_support import synthetic_pcb_board_settings_project
from tests.pcb_drill_minimum_support import synthetic_pcb_settings_project

FIXTURES = Path(__file__).parent / "fixtures/design_lint"
pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


@pytest.mark.parametrize(
    ("name", "field", "required", "fixture"),
    [
        ("clearance", "minimum_clearance_nm", 999_000, "clearance"),
        ("connection_width", "minimum_connection_width_nm", 999_000, "connection-width"),
        (
            "copper_edge_clearance",
            "minimum_copper_edge_clearance_nm",
            999_000,
            "copper-edge-clearance",
        ),
        (
            "copper_hole_clearance",
            "minimum_copper_hole_clearance_nm",
            999_000,
            "copper-hole-clearance",
        ),
        ("drill", "minimum_plated_hole_drill_nm", 999_000, "drill"),
        (
            "hole_to_hole_clearance",
            "minimum_hole_to_hole_clearance_nm",
            999_000,
            "hole-to-hole-clearance",
        ),
        ("microvia_drill", "minimum_microvia_drill_nm", 999_000, "microvia-drill"),
        (
            "silkscreen_text_height",
            "minimum_silkscreen_text_height_nm",
            999_000,
            "silkscreen-text-height",
        ),
        (
            "silkscreen_text_thickness",
            "minimum_silkscreen_text_thickness_nm",
            999_000,
            "silkscreen-text-thickness",
        ),
        ("thermal_spoke", "minimum_resolved_spokes", 4, "thermal-spoke"),
    ],
)
def test_project_setting_minimum_applies_to_board_only(
    tmp_path: Path, name: str, field: str, required: int, fixture: str
) -> None:
    from importlib import import_module

    module = import_module(f"kicad_tooling.hwrepo.pcb_{name}_minimum_review")
    model = import_module(f"kicad_tooling.hwrepo.pcb_{name}_minimum_models")
    class_name = "Pcb" + "".join(part.title() for part in name.split("_")) + "MinimumMap"
    requirement = getattr(model, class_name)(basis="Synthetic reviewed limit", **{field: required})
    policy_field = "pcb_" + ("drill" if name == "drill" else name) + "_minimum_map"
    policy = DesignLintPolicy.model_validate({policy_field: requirement})
    scan_name = "plated_hole_drill" if name == "drill" else name
    scan = getattr(module, f"{scan_name}_minimum_candidates")
    setting = (
        "weaker.kicad_pro" if name == "hole_to_hole_clearance" else "underconfigured.kicad_pro"
    )
    path = FIXTURES / f"pcb-{fixture}-minimum" / setting
    root, _, config, hashes = synthetic_pcb_settings_project(
        tmp_path, path.read_text(encoding="utf-8"), kind=ProjectKind.PCB_ONLY
    )
    assert scan(root, config, policy, hashes), scan_name


def test_board_file_minimum_applies_to_board_only(tmp_path: Path) -> None:
    board = (FIXTURES / "pcb-solder-mask-web-minimum/underconfigured.kicad_pcb").read_text(
        encoding="utf-8"
    )
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(
        tmp_path, board, kind=ProjectKind.PCB_ONLY
    )
    policy = DesignLintPolicy(
        pcb_solder_mask_web_minimum_map=PcbSolderMaskWebMinimumMap(
            basis="Synthetic reviewed mask limit", minimum_solder_mask_web_width_nm=999_000
        )
    )
    assert solder_mask_web_minimum_candidates(root, config, policy, hashes)
