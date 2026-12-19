"""Required via spans count distinct centers on exact native net transitions."""

import pytest

from kicad_tooling.hwrepo.pcb_connectivity_observations import PcbViaObservation
from kicad_tooling.hwrepo.pcb_required_via_span import (
    PcbRequiredViaSpan,
    PcbRequiredViaSpanMap,
    missing_required_via_spans,
    required_via_span_members,
)
from tests.pcb_placed_microvia_support import synthetic_microvia as _via
from tests.pcb_placed_microvia_support import synthetic_microvia_snapshot as _snapshot

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.required_via_span_missing"),
]


def _requirement() -> PcbRequiredViaSpan:
    return PcbRequiredViaSpan(
        id="return-transition",
        basis="Synthetic return path",
        net="RETURN",
        kind="micro",
        start_layer="F.Cu",
        end_layer="In1.Cu",
        minimum_count=2,
    )


def _mapped_via(number: int) -> PcbViaObservation:
    return _via(number).model_copy(update={"net": "RETURN"})


def test_missing_transition_is_reviewed() -> None:
    req = _requirement()
    via = _mapped_via(1)
    assert missing_required_via_spans(
        _snapshot((via,)), PcbRequiredViaSpanMap(basis="Synthetic", requirements=(req,))
    ) == ((req, (via,)),)


def test_matching_distinct_centers_satisfy_requirement() -> None:
    req = _requirement()
    vias = (_mapped_via(1), _mapped_via(2))
    assert (
        missing_required_via_spans(
            _snapshot(vias), PcbRequiredViaSpanMap(basis="Synthetic", requirements=(req,))
        )
        == ()
    )


def test_other_nets_and_coincident_instances_do_not_count() -> None:
    first = _mapped_via(1)
    coincident = _mapped_via(2).model_copy(update={"x_nm": first.x_nm, "multiplicity": 3})
    other = _mapped_via(3).model_copy(update={"net": "OTHER"})
    case_distinct = _mapped_via(4).model_copy(update={"net": "return"})
    assert (
        len(
            required_via_span_members(
                _snapshot((first, coincident, other, case_distinct)), _requirement()
            )
        )
        == 1
    )


def test_via_order_is_stable() -> None:
    vias = (_mapped_via(1), _mapped_via(2))
    assert required_via_span_members(_snapshot(vias), _requirement()) == required_via_span_members(
        _snapshot(vias[::-1]), _requirement()
    )


def test_duplicate_scopes_are_rejected() -> None:
    req = _requirement()
    with pytest.raises(ValueError, match="unique"):
        PcbRequiredViaSpanMap(basis="Synthetic", requirements=(req, req))
