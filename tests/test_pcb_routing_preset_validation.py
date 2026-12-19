"""Keep independent routing preset evidence scoped to its own family."""

import json

import pytest

from kicad_tooling.hwrepo.pcb_routing_presets import (
    explicit_diff_pair_width_presets,
    explicit_track_width_presets,
    explicit_via_presets,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]


def _document(**settings: object) -> str:
    return json.dumps({"board": {"design_settings": settings}})


def test_unrelated_malformed_presets_do_not_hide_valid_evidence() -> None:
    document = _document(
        track_widths=[0.2],
        via_dimensions=[{"diameter": "invalid", "drill": 0.3}],
        diff_pair_dimensions=[{"width": 0.25}],
    )
    assert explicit_track_width_presets(document) == (0.2,)
    assert explicit_diff_pair_width_presets(document) == (0.25,)
    with pytest.raises(ValueError):
        explicit_via_presets(document)


def test_each_family_rejects_its_own_invalid_data() -> None:
    document = _document(
        track_widths=["invalid"],
        via_dimensions=[{"diameter": 0.6, "drill": 0.3}],
        diff_pair_dimensions=[{"width": "invalid"}],
    )
    assert explicit_via_presets(document) == ((0.6, 0.3),)
    with pytest.raises(ValueError):
        explicit_track_width_presets(document)
    with pytest.raises(ValueError):
        explicit_diff_pair_width_presets(document)


def test_duplicate_keys_are_rejected_even_outside_selected_family() -> None:
    document = '{"board":{"design_settings":{"track_widths":[0.2],"via_dimensions":[],"via_dimensions":[]}}}'
    with pytest.raises(ValueError, match="Duplicate JSON key"):
        explicit_track_width_presets(document)
