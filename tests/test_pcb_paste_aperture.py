"""Rectangular paste aperture bounds and native source binding."""

from dataclasses import replace
from pathlib import Path

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.pcb_paste_aperture_geometry import rectangular_paste_dimensions
from kicad_tooling.hwrepo.pcb_paste_aperture_models import (
    PcbPasteApertureMap,
    PcbPasteApertureRequirement,
)
from kicad_tooling.hwrepo.pcb_paste_aperture_review import RULE_ID, paste_aperture_candidates
from kicad_tooling.hwrepo.pcb_paste_aperture_source import rectangular_paste_source
from tests.pcb_board_settings_support import synthetic_pcb_board_settings_project

FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-paste-aperture"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def policy() -> DesignLintPolicy:
    return DesignLintPolicy(
        pcb_paste_aperture_map=PcbPasteApertureMap(
            basis="Synthetic reviewed stencil dimensions",
            requirements=(
                PcbPasteApertureRequirement(
                    pad="J1.1",
                    footprint="Synthetic:TestPad",
                    minimum_x_nm=880000,
                    maximum_x_nm=880000,
                    minimum_y_nm=1780000,
                    maximum_y_nm=1780000,
                ),
            ),
        )
    )


@pytest.mark.parametrize(
    ("name", "found"), [("boundary", False), ("fault", True), ("override", True)]
)
def test_aperture_range_and_source_binding(tmp_path: Path, name: str, found: bool) -> None:
    root, _, board, config, hashes = synthetic_pcb_board_settings_project(
        tmp_path, (FIXTURES / f"{name}.kicad_pcb").read_text(encoding="utf-8")
    )
    findings = paste_aperture_candidates(root, config, policy(), hashes)
    assert bool(findings) is found
    if found:
        assert findings[0].evidence["source_sha256"] == (digest(board),)
        with pytest.raises(ValueError, match="source-bound projection"):
            replace(findings[0], evidence={})
    board.write_text("changed", encoding="utf-8")
    with pytest.raises(ValueError, match="differ from source-bound"):
        paste_aperture_candidates(root, config, policy(), hashes)


def test_aperture_override_and_rounding() -> None:
    source = (FIXTURES / "override.kicad_pcb").read_text(encoding="utf-8")
    size, margin, ratio = rectangular_paste_source(source, "J1.1", "Synthetic:TestPad")
    assert (margin, ratio) == (0, -50000)
    assert rectangular_paste_dimensions(size, margin, ratio) == (900000, 1800000)
    assert rectangular_paste_dimensions((15, 25), 0, 100000) == (19, 31)


def test_unsupported_aperture_and_invalid_contract() -> None:
    source = (FIXTURES / "boundary.kicad_pcb").read_text(encoding="utf-8")
    with pytest.raises(ValueError, match="footprint identity"):
        rectangular_paste_source(source, "J1.1", "Wrong:Footprint")
    with pytest.raises(ValueError, match="rectangular SMD"):
        rectangular_paste_source(
            source.replace("smd rect", "smd oval"), "J1.1", "Synthetic:TestPad"
        )
    with pytest.raises(ValidationError, match="maximum"):
        PcbPasteApertureRequirement(
            pad="J1.1",
            footprint="Synthetic:TestPad",
            minimum_x_nm=2,
            maximum_x_nm=1,
            minimum_y_nm=1,
            maximum_y_nm=2,
        )


def test_stencil_area_ratio_inclusive_boundary_and_invalid_inputs() -> None:
    from kicad_tooling.hwrepo.pcb_paste_aperture_geometry import stencil_area_ratio_satisfied

    assert stencil_area_ratio_satisfied((200_000, 200_000), 100_000, 500_000)
    assert not stencil_area_ratio_satisfied((200_000, 200_000), 100_000, 500_001)
    assert not stencil_area_ratio_satisfied((0, 200_000), 100_000, 500_000)
    with pytest.raises(ValidationError, match="Stencil area ratio"):
        PcbPasteApertureRequirement(
            pad="J1.1",
            footprint="Synthetic:TestPad",
            minimum_x_nm=1,
            maximum_x_nm=2,
            minimum_y_nm=1,
            maximum_y_nm=2,
            stencil_thickness_nm=100_000,
        )


def test_stencil_area_ratio_finding_when_dimensions_pass(tmp_path: Path) -> None:
    spec = policy().pcb_paste_aperture_map
    assert spec is not None
    requirement = spec.requirements[0].model_copy(
        update={
            "stencil_thickness_nm": 100_000,
            "minimum_area_ratio_ppm": 3_000_000,
            "stencil_basis": "Synthetic reviewed stencil",
        }
    )
    configured = DesignLintPolicy(
        pcb_paste_aperture_map=PcbPasteApertureMap(
            basis=spec.basis,
            requirements=(requirement,),
        )
    )
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(
        tmp_path, (FIXTURES / "boundary.kicad_pcb").read_text(encoding="utf-8")
    )
    findings = paste_aperture_candidates(root, config, configured, hashes)
    assert len(findings) == 1
    assert findings[0].evidence["aperture_size_nm"] == ("880000", "1780000")
    assert findings[0].evidence["wall_area_nm2"] == ("532000000000",)


def test_unrelated_fields_preserve_aperture() -> None:
    source = (FIXTURES / "boundary.kicad_pcb").read_text(encoding="utf-8")
    changed = source.replace('(property "Value" "TestPad")', '(property "Value" "OtherValue")')
    assert changed != source
    assert rectangular_paste_source(
        changed, "J1.1", "Synthetic:TestPad"
    ) == rectangular_paste_source(source, "J1.1", "Synthetic:TestPad")
