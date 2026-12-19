"""Board-only coverage for saved fabrication settings and via limits."""

from importlib import import_module
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_board_thickness_models import PcbBoardThicknessMap
from kicad_tooling.hwrepo.pcb_board_thickness_review import board_thickness_candidates
from kicad_tooling.hwrepo.pcb_copper_stack_models import PcbCopperStackMap
from kicad_tooling.hwrepo.pcb_copper_stack_review import copper_stack_candidates
from kicad_tooling.hwrepo.pcb_paste_aperture_models import (
    PcbPasteApertureMap,
    PcbPasteApertureRequirement,
)
from kicad_tooling.hwrepo.pcb_paste_aperture_review import paste_aperture_candidates
from kicad_tooling.hwrepo.project_models import ProjectKind
from tests.pcb_board_settings_support import synthetic_pcb_board_settings_project
from tests.pcb_drill_minimum_support import synthetic_pcb_settings_project

FIXTURES = Path(__file__).parent / "fixtures/design_lint"
pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


@pytest.mark.parametrize("name", ("via_diameter", "via_annular_width"))
def test_via_minimum_applies_to_board_only(tmp_path: Path, name: str) -> None:
    model = import_module(f"kicad_tooling.hwrepo.pcb_{name}_models")
    review = import_module(f"kicad_tooling.hwrepo.pcb_{name}_review")
    cls = getattr(
        model, "PcbViaDiameterMinimumMap" if name == "via_diameter" else "PcbViaAnnularWidthMap"
    )
    requirement = cls(basis="Synthetic fabrication limit", **{f"minimum_{name}_nm": 999_000})
    field = (
        "pcb_via_diameter_minimum_map" if name == "via_diameter" else "pcb_via_annular_width_map"
    )
    policy = DesignLintPolicy.model_validate({field: requirement})
    path = FIXTURES / f"pcb-{name.replace('_', '-')}-minimum/underconfigured.kicad_pro"
    root, _, config, hashes = synthetic_pcb_settings_project(
        tmp_path, path.read_text(encoding="utf-8"), kind=ProjectKind.PCB_ONLY
    )
    scan = getattr(review, f"{name}_minimum_candidates")
    assert scan(root, config, policy, hashes)


def test_board_thickness_applies_to_board_only(tmp_path: Path) -> None:
    board = (FIXTURES / "pcb-board-thickness/thin.kicad_pcb").read_text(encoding="utf-8")
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(
        tmp_path, board, kind=ProjectKind.PCB_ONLY
    )
    policy = DesignLintPolicy(
        pcb_board_thickness_map=PcbBoardThicknessMap(
            basis="Synthetic enclosure fit",
            minimum_thickness_nm=1_500_000,
            maximum_thickness_nm=1_700_000,
        )
    )
    assert board_thickness_candidates(root, config, policy, hashes)


def test_copper_stack_applies_to_board_only(tmp_path: Path) -> None:
    board = (FIXTURES / "pcb-copper-stack/two.kicad_pcb").read_text(encoding="utf-8")
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(
        tmp_path, board, kind=ProjectKind.PCB_ONLY
    )
    policy = DesignLintPolicy(
        pcb_copper_stack_map=PcbCopperStackMap(
            basis="Synthetic layer requirement", copper_layers=("F.Cu", "In1.Cu", "In2.Cu", "B.Cu")
        )
    )
    assert copper_stack_candidates(root, config, policy, hashes)


def test_paste_aperture_applies_to_board_only(tmp_path: Path) -> None:
    board = (FIXTURES / "pcb-paste-aperture/fault.kicad_pcb").read_text(encoding="utf-8")
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(
        tmp_path, board, kind=ProjectKind.PCB_ONLY
    )
    policy = DesignLintPolicy(
        pcb_paste_aperture_map=PcbPasteApertureMap(
            basis="Synthetic stencil limits",
            requirements=(
                PcbPasteApertureRequirement(
                    pad="J1.1",
                    footprint="Synthetic:TestPad",
                    minimum_x_nm=880_000,
                    maximum_x_nm=880_000,
                    minimum_y_nm=1_780_000,
                    maximum_y_nm=1_780_000,
                ),
            ),
        )
    )
    assert paste_aperture_candidates(root, config, policy, hashes)


@pytest.mark.parametrize("name", ("mask_expansion", "paste_margin", "paste_ratio"))
def test_board_ranges_apply_to_board_only(tmp_path: Path, name: str) -> None:
    model = import_module(f"kicad_tooling.hwrepo.pcb_{name}_models")
    review = import_module(f"kicad_tooling.hwrepo.pcb_{name}_review")
    cls = getattr(model, "Pcb" + "".join(part.title() for part in name.split("_")) + "Map")
    unit = {
        "mask_expansion": "expansion_nm",
        "paste_margin": "margin_nm",
        "paste_ratio": "ratio_ppm",
    }[name]
    requirement = cls(
        basis="Synthetic reviewed range", **{f"minimum_{unit}": 1, f"maximum_{unit}": 2}
    )
    policy = DesignLintPolicy.model_validate({f"pcb_{name}_map": requirement})
    board = (FIXTURES / f"pcb-{name.replace('_', '-')}/excess.kicad_pcb").read_text(
        encoding="utf-8"
    )
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(
        tmp_path, board, kind=ProjectKind.PCB_ONLY
    )
    assert getattr(review, f"{name}_candidates")(root, config, policy, hashes)
