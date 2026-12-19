"""Pad-connected via spans require exact native identity and connectivity."""

import pytest

from kicad_tooling.hwrepo.pcb_connectivity_observations import (
    PcbFootprintPlacementObservation,
    PcbPadConnectivityObservation,
    PcbViaObservation,
)
from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot
from kicad_tooling.hwrepo.pcb_pad_via_span import PcbPadViaSpan, pad_via_span_observation
from tests.pcb_placed_microvia_support import synthetic_microvia as _via
from tests.pcb_placed_microvia_support import synthetic_microvia_snapshot as _snapshot

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.pad_via_span_incomplete"),
]


def _requirement() -> PcbPadViaSpan:
    return PcbPadViaSpan(
        id="return-transition",
        basis="Synthetic pad return",
        net="RETURN",
        kind="micro",
        start_layer="F.Cu",
        end_layer="In1.Cu",
        minimum_count=1,
        pad="J1.1",
        footprint="Synthetic:Pad",
    )


def _source(connected: bool) -> tuple[PcbConnectivitySnapshot, PcbViaObservation]:
    via = _via(1).model_copy(update={"net": "RETURN"})
    pad = PcbPadConnectivityObservation(
        pad="J1.1",
        net="RETURN",
        footprint="Synthetic:Pad",
        dnp=False,
        connected_pads=("J1.1",),
        connected_zones=(),
        connected_islands=(),
        connected_vias=(via.id,) if connected else (),
        positions_nm=((1, 0),),
        physical_count=1,
    )
    data = _snapshot((via,)).model_dump()
    data["pads"] = (pad,)
    data["footprints"] = (
        PcbFootprintPlacementObservation(
            reference="J1",
            value="Synthetic Pad",
            footprint="Synthetic:Pad",
            dnp=False,
            position_nm=(1, 0),
            orientation_microdegrees=0,
            side="F.Cu",
        ),
    )
    return PcbConnectivitySnapshot.model_validate(data), via


def test_unconnected_vias_do_not_satisfy_pad() -> None:
    snapshot, _ = _source(False)
    _, vias, valid = pad_via_span_observation(snapshot, _requirement())
    assert valid and vias == ()


def test_connected_matching_pad_satisfies_requirement() -> None:
    snapshot, via = _source(True)
    _, vias, valid = pad_via_span_observation(snapshot, _requirement())
    assert valid and vias == (via,)
    _, vias, valid = pad_via_span_observation(
        snapshot, _requirement().model_copy(update={"footprint": "Other:Pad"})
    )
    assert not valid and vias == ()


def test_pad_via_order_is_stable() -> None:
    snapshot, _ = _source(True)
    assert pad_via_span_observation(snapshot, _requirement()) == pad_via_span_observation(
        snapshot, _requirement()
    )


def test_conflicting_pad_identity_is_rejected() -> None:
    from kicad_tooling.hwrepo.pcb_pad_via_span import PcbPadViaSpanMap

    first = _requirement()
    second = first.model_copy(
        update={
            "id": "second",
            "kind": "buried",
            "start_layer": "In1.Cu",
            "end_layer": "In2.Cu",
            "net": "OTHER",
        }
    )
    with pytest.raises(ValueError, match="disagree on footprint or net"):
        PcbPadViaSpanMap(basis="Synthetic conflict", requirements=(first, second))
