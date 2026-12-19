"""Keep differential-pair preset dimensions independently parseable."""

import json

import pytest

from kicad_tooling.hwrepo.pcb_diff_pair_preset_gap_floor import diff_pair_preset_gaps_below_floor
from kicad_tooling.hwrepo.pcb_diff_pair_preset_width_floor import (
    diff_pair_preset_widths_below_floor,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]


def _document(width: object, gap: object) -> str:
    return json.dumps(
        {
            "board": {
                "design_settings": {
                    "diff_pair_dimensions": [{"width": width, "gap": gap}],
                    "rules": {"min_track_width": 0.2, "min_clearance": 0.2},
                }
            }
        }
    )


def test_invalid_gap_does_not_hide_width() -> None:
    document = _document(0.1, "invalid")
    assert diff_pair_preset_widths_below_floor(document)
    with pytest.raises(ValueError):
        diff_pair_preset_gaps_below_floor(document)


def test_invalid_width_does_not_hide_gap() -> None:
    document = _document("invalid", 0.1)
    assert diff_pair_preset_gaps_below_floor(document)
    with pytest.raises(ValueError):
        diff_pair_preset_widths_below_floor(document)
