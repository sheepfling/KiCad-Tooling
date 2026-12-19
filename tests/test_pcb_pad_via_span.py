"""Pad-connected via spans require exact native identity and connectivity."""

from typing import Literal

import pytest

from kicad_tooling.hwrepo.pcb_connectivity_observations import (
    PcbFootprintPlacementObservation,
    PcbPadConnectivityObservation,
    PcbViaObservation,
)
from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot
from kicad_tooling.hwrepo.pcb_pad_via_span import (
    PcbPadViaSpan,
    PcbPadViaSpanMap,
    pad_via_span_observation,
)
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


def test_connected_via_distance_includes_boundary() -> None:
    snapshot, via = _source(True)
    pad = snapshot.pads[0].model_copy(update={"positions_nm": ((-9, 0),)})
    snapshot = snapshot.model_copy(update={"pads": (pad,)})
    distance = abs(via.x_nm - snapshot.pads[0].positions_nm[0][0])
    assert distance > 1
    for limit, expected in ((distance, (via,)), (distance - 1, ())):
        req = _requirement().model_copy(update={"maximum_center_distance_nm": limit})
        _, vias, valid = pad_via_span_observation(snapshot, req)
        assert valid and vias == expected


def test_distance_requires_one_physical_pad_center() -> None:
    snapshot, _ = _source(True)
    pad = snapshot.pads[0].model_copy(
        update={"physical_count": 2, "positions_nm": ((1, 0), (2, 0))}
    )
    snapshot = snapshot.model_copy(update={"pads": (pad,)})
    req = _requirement().model_copy(update={"maximum_center_distance_nm": 10})
    _, vias, valid = pad_via_span_observation(snapshot, req)
    assert not valid and vias == ()


def test_missing_pad_does_not_hide_invalid_span_or_schema() -> None:
    snapshot, _ = _source(True)
    missing = _requirement().model_copy(update={"pad": "J2.1", "end_layer": "In2.Cu"})
    with pytest.raises(ValueError, match="adjacent"):
        pad_via_span_observation(snapshot, missing)
    old = snapshot.model_copy(update={"schema_version": "17"})
    with pytest.raises(ValueError, match="schema 18"):
        pad_via_span_observation(old, _requirement().model_copy(update={"pad": "J2.1"}))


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


def test_policy_can_review_block_disable_and_ignore_missing_transition() -> None:
    from kicad_tooling.hwrepo.design_lint import evaluate
    from kicad_tooling.hwrepo.design_lint_finding_models import (
        DesignLintIgnore,
        DesignLintRuleOverride,
    )
    from kicad_tooling.hwrepo.design_lint_pcb_pad_via_span import pad_via_span_candidates
    from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
    from kicad_tooling.hwrepo.models import NetlistContract
    from tests.design_lint_fixtures import coach
    from tests.pcb_thermal_via_support import source_evidence

    snapshot, _ = _source(False)
    candidates = pad_via_span_candidates(
        source_evidence(snapshot),
        PcbPadViaSpanMap(basis="Synthetic", requirements=(_requirement(),)),
    )

    def finding(policy: DesignLintPolicy):
        report = evaluate(
            "synthetic-pad-via",
            coach(NetlistContract(components={}, nets={})),
            policy,
            pcb_native_drc_candidates=candidates,
        )
        return next(
            item for item in report.findings if item.rule_id == "pcb.pad_via_span_incomplete"
        )

    default = finding(DesignLintPolicy())
    assert default.mode == "review" and default.disposition == "OPEN"
    modes: tuple[tuple[Literal["block", "off"], str], ...] = (
        ("block", "OPEN"),
        ("off", "RULE_OFF"),
    )
    for mode, disposition in modes:
        policy = DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id="pcb.pad_via_span_incomplete", mode=mode, reason="Synthetic policy"
                ),
            )
        )
        result = finding(policy)
        assert result.mode == mode and result.disposition == disposition
    ignored = finding(
        DesignLintPolicy(
            ignores=(
                DesignLintIgnore(
                    rule_id="pcb.pad_via_span_incomplete",
                    fingerprint=default.fingerprint,
                    reason="Synthetic reviewed exception",
                ),
            )
        )
    )
    assert ignored.disposition == "IGNORED"
