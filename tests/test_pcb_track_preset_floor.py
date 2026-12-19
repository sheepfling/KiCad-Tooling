"""Review explicit track-width presets below the board minimum."""

import json

import pytest

from kicad_tooling.hwrepo.pcb_track_preset_floor import track_presets_below_floor

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.track_preset_below_minimum"),
]


def _document(widths: list[float]) -> str:
    return json.dumps(
        {"board": {"design_settings": {"track_widths": widths, "rules": {"min_track_width": 0.2}}}}
    )


def test_preset_below_floor_is_reviewed() -> None:
    (preset,) = track_presets_below_floor(_document([0.1]))
    assert (preset.width_nm, preset.minimum_nm) == (100_000, 200_000)


def test_equal_above_and_unset_are_controls() -> None:
    assert not track_presets_below_floor(_document([0, 0.2, 0.3]))
    assert not track_presets_below_floor("{}")


def test_preset_order_is_stable() -> None:
    assert track_presets_below_floor(_document([0.1, 0.15, 0.1])) == track_presets_below_floor(
        _document([0.15, 0.1])
    )


@pytest.mark.parametrize("width", [-0.1, 0.0000001])
def test_invalid_width_is_rejected(width: float) -> None:
    with pytest.raises(ValueError):
        track_presets_below_floor(_document([width]))
