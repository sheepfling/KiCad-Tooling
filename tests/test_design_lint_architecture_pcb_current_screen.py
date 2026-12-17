"""Keep the reviewed current table in its focused PCB owner."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo import (
    pcb_track_cross_section,
    pcb_track_current_screen,
    pcb_track_width_models,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.architecture]

ROOT = Path(__file__).resolve().parents[1] / "kicad_tooling" / "hwrepo"


def test_current_screen_has_small_independent_owner() -> None:
    owner = ROOT / "pcb_track_current_screen.py"
    assert len(owner.read_text(encoding="utf-8").splitlines()) < 500
    assert (
        pcb_track_width_models.PcbTrackCurrentScreen
        is pcb_track_current_screen.PcbTrackCurrentScreen
    )


def test_cross_section_has_small_independent_owner() -> None:
    owner = ROOT / "pcb_track_cross_section.py"
    assert len(owner.read_text(encoding="utf-8").splitlines()) < 500
    assert (
        pcb_track_width_models.PcbTrackCrossSectionScreen
        is pcb_track_cross_section.PcbTrackCrossSectionScreen
    )
