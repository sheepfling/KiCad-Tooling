"""Check compatibility of scoped finished widths and native nominal floors."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_track_width_models import (
    PcbTrackWidthMap,
    PcbTrackWidthMinimumMap,
    PcbTrackWidthRequirement,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


def test_native_floor_and_finished_ceiling_must_have_a_feasible_width() -> None:
    tracks = PcbTrackWidthMap(
        basis="Synthetic",
        requirements=(
            PcbTrackWidthRequirement(
                id="signal",
                basis="Synthetic",
                net="SIGNAL",
                minimum_width_um=200,
                maximum_width_um=400,
                maximum_width_gain_nm=25_001,
                width_gain_basis="Synthetic",
            ),
        ),
    )
    for floor in (300_000, 374_999):
        assert DesignLintPolicy(
            pcb_track_width_map=tracks,
            pcb_track_width_minimum_map=PcbTrackWidthMinimumMap(
                basis="Synthetic", minimum_track_width_nm=floor
            ),
        )
    with pytest.raises(ValidationError, match="cannot satisfy the board-wide"):
        DesignLintPolicy(
            pcb_track_width_map=tracks,
            pcb_track_width_minimum_map=PcbTrackWidthMinimumMap(
                basis="Synthetic", minimum_track_width_nm=375_000
            ),
        )
