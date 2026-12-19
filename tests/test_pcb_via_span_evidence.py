"""Reject inconsistent native via span evidence before geometry checks."""

import pytest

from kicad_tooling.hwrepo.pcb_connectivity_observations import (
    PcbViaLayerWidth,
    PcbViaObservation,
)
from kicad_tooling.hwrepo.pcb_via_layer_width_validation import validate_via_layer_widths
from tests.design_lint_fixtures.pcb_return_paths import snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]
STACK = ("F.Cu", "In1.Cu", "In2.Cu", "B.Cu")


@pytest.mark.parametrize(
    ("kind", "first", "last", "valid"),
    [
        ("through", 0, 3, True),
        ("through", 0, 1, False),
        ("blind", 0, 2, True),
        ("blind", 1, 2, False),
        ("buried", 1, 2, True),
        ("buried", 1, 3, False),
    ],
)
def test_native_via_kind_matches_span(kind: str, first: int, last: int, valid: bool) -> None:
    via = PcbViaObservation.model_validate(
        {
            "id": "a" * 64,
            "net": "GND",
            "x_nm": 0,
            "y_nm": 0,
            "start_layer": STACK[first],
            "end_layer": STACK[last],
            "kind": kind,
            "diameter_nm": 600_000,
            "drill_nm": 300_000,
            "multiplicity": 1,
            "layer_widths": tuple(
                PcbViaLayerWidth(layer=layer, diameter_nm=600_000)
                for layer in STACK[first : last + 1]
            ),
        }
    )
    evidence = snapshot(()).model_copy(update={"copper_layers": STACK, "vias": (via,)})
    if valid:
        validate_via_layer_widths(evidence, 18)
    else:
        with pytest.raises(ValueError, match="kind conflicts"):
            validate_via_layer_widths(evidence, 18)


def test_noncanonical_stack_is_not_native_evidence() -> None:
    evidence = snapshot(()).model_copy(update={"copper_layers": ("B.Cu", "F.Cu")})
    with pytest.raises(ValueError, match="ordered canonical"):
        validate_via_layer_widths(evidence, 18)
