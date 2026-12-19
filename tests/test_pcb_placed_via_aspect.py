"""Reviewed native via spans use exact drill aspect comparisons."""

import pytest

from kicad_tooling.hwrepo.pcb_placed_via_aspect import (
    PcbPlacedViaAspectMap,
    PcbPlacedViaAspectRequirement,
    excessive_placed_via_aspects,
)
from tests.pcb_placed_microvia_support import synthetic_microvia as _via
from tests.pcb_placed_microvia_support import synthetic_microvia_snapshot as _snapshot

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.placed_via_aspect_ratio_exceeded"),
]


def _map(depth: int = 1600) -> PcbPlacedViaAspectMap:
    return PcbPlacedViaAspectMap(
        basis="Synthetic fabrication process",
        spans=(
            PcbPlacedViaAspectRequirement(
                kind="micro",
                start_layer="F.Cu",
                end_layer="In1.Cu",
                drill_depth_um=depth,
                maximum_ratio_milli=8000,
            ),
        ),
    )


def test_aspect_exceeds_reviewed_ratio() -> None:
    via = _via(1).model_copy(update={"drill_nm": 199_999})
    assert excessive_placed_via_aspects(_snapshot((via,)), _map()) == (via,)


def test_equal_and_unmapped_spans_are_quiet() -> None:
    via = _via(1)
    unmapped = PcbPlacedViaAspectMap(
        basis="Synthetic other span",
        spans=(
            PcbPlacedViaAspectRequirement(
                kind="buried",
                start_layer="In1.Cu",
                end_layer="In2.Cu",
                drill_depth_um=1601,
                maximum_ratio_milli=8000,
            ),
        ),
    )
    assert excessive_placed_via_aspects(_snapshot((via,)), _map()) == ()
    assert excessive_placed_via_aspects(_snapshot((via,)), unmapped) == ()


def test_aspect_order_is_stable() -> None:
    vias = (_via(1), _via(2))
    assert excessive_placed_via_aspects(
        _snapshot(vias), _map(1601)
    ) == excessive_placed_via_aspects(_snapshot(vias[::-1]), _map(1601))


def test_duplicate_and_missing_spans_are_rejected() -> None:
    span = _map().spans[0]
    with pytest.raises(ValueError, match="nonempty and distinct"):
        PcbPlacedViaAspectMap(basis="Synthetic", spans=(span, span))
    with pytest.raises(ValueError, match="nonempty and distinct"):
        PcbPlacedViaAspectMap(basis="Synthetic", spans=())
    unknown = span.model_copy(update={"end_layer": "In8.Cu"})
    with pytest.raises(ValueError, match="absent"):
        excessive_placed_via_aspects(
            _snapshot((_via(1),)), PcbPlacedViaAspectMap(basis="Synthetic", spans=(unknown,))
        )


def test_incompatible_kind_and_span_are_rejected() -> None:
    span = _map().spans[0].model_copy(update={"kind": "through"})
    with pytest.raises(ValueError, match="kind conflicts"):
        excessive_placed_via_aspects(
            _snapshot((_via(1),)),
            PcbPlacedViaAspectMap(basis="Synthetic incompatible span", spans=(span,)),
        )
    micro = span.model_copy(update={"kind": "micro", "end_layer": "B.Cu"})
    with pytest.raises(ValueError, match="adjacent"):
        excessive_placed_via_aspects(
            _snapshot((_via(1),)),
            PcbPlacedViaAspectMap(basis="Synthetic incompatible microvia span", spans=(micro,)),
        )
