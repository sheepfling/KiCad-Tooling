"""Selected placed via annuli use all native copper layers."""

import pytest

from kicad_tooling.hwrepo.pcb_placed_via_diameter import (
    PcbPlacedViaDiameterMap,
    undersized_placed_via_diameters,
)
from tests.pcb_placed_microvia_support import synthetic_microvia as _via
from tests.pcb_placed_microvia_support import synthetic_microvia_snapshot as _snapshot

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.placed_via_diameter_below_minimum"),
]


def _map() -> PcbPlacedViaDiameterMap:
    return PcbPlacedViaDiameterMap(
        basis="Synthetic radial minimum", kinds=("through",), minimum_diameter_nm=400_001
    )


def test_selected_via_diameter_is_reviewed() -> None:
    via = _via(1, kind="through").model_copy(update={"end_layer": "B.Cu"})
    # Build a complete stack for the through span using the existing native observation.
    from kicad_tooling.hwrepo.pcb_connectivity_observations import PcbViaLayerWidth

    widths = tuple(
        PcbViaLayerWidth(layer=layer, diameter_nm=400_000)
        for layer in ("F.Cu", "In1.Cu", "In2.Cu", "B.Cu")
    )
    via = via.model_copy(update={"diameter_nm": 400_000, "layer_widths": widths})
    assert undersized_placed_via_diameters(_snapshot((via,)), _map()) == (via,)


def test_unselected_and_equal_diameters_are_quiet() -> None:
    micro = _via(1)
    assert undersized_placed_via_diameters(_snapshot((micro,)), _map()) == ()
    requirement = PcbPlacedViaDiameterMap(
        basis="Synthetic equal width", kinds=("blind",), minimum_diameter_nm=400_000
    )
    blind = _via(2, kind="blind", inner=400_000)
    assert undersized_placed_via_diameters(_snapshot((blind,)), requirement) == ()


def test_diameter_via_order_is_stable() -> None:
    vias = (_via(1, kind="blind"), _via(2, kind="blind", inner=400_000))
    requirement = PcbPlacedViaDiameterMap(
        basis="Synthetic ordering", kinds=("blind",), minimum_diameter_nm=400_001
    )
    assert undersized_placed_via_diameters(
        _snapshot(vias), requirement
    ) == undersized_placed_via_diameters(_snapshot(vias[::-1]), requirement)


def test_kind_selection_must_be_distinct() -> None:
    with pytest.raises(ValueError, match="nonempty and distinct"):
        PcbPlacedViaDiameterMap(basis="Synthetic", kinds=(), minimum_diameter_nm=1)
    with pytest.raises(ValueError, match="nonempty and distinct"):
        PcbPlacedViaDiameterMap(
            basis="Synthetic", kinds=("through", "through"), minimum_diameter_nm=1
        )
