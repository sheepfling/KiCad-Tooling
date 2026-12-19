"""Placed microvia copper-width review uses every native layer."""

import pytest

from kicad_tooling.hwrepo.pcb_placed_microvia_drill import (
    PcbPlacedMicroviaDrillMap,
    undersized_placed_microvia_drills,
)
from tests.pcb_placed_microvia_support import synthetic_microvia as _via
from tests.pcb_placed_microvia_support import synthetic_microvia_snapshot as _snapshot

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.placed_microvia_drill_below_minimum"),
]


def _map() -> PcbPlacedMicroviaDrillMap:
    return PcbPlacedMicroviaDrillMap(basis="Synthetic fabrication limit", minimum_drill_nm=200_001)


def test_microvia_drill_below_is_reviewed() -> None:
    via = _via(1)
    assert undersized_placed_microvia_drills(_snapshot((via,)), _map()) == (via,)


def test_other_vias_and_equal_drill_are_quiet() -> None:
    from kicad_tooling.hwrepo.pcb_connectivity_observations import PcbViaLayerWidth

    buried = _via(2).model_copy(
        update={
            "kind": "buried",
            "start_layer": "In1.Cu",
            "end_layer": "In2.Cu",
            "layer_widths": (
                PcbViaLayerWidth(layer="In1.Cu", diameter_nm=600_000),
                PcbViaLayerWidth(layer="In2.Cu", diameter_nm=400_000),
            ),
        }
    )
    vias = (_via(1, kind="blind"), buried, _via(3).model_copy(update={"drill_nm": 200_001}))
    assert undersized_placed_microvia_drills(_snapshot(vias), _map()) == ()


def test_drill_via_order_is_stable() -> None:
    vias = (_via(1), _via(2))
    assert undersized_placed_microvia_drills(
        _snapshot(vias), _map()
    ) == undersized_placed_microvia_drills(_snapshot(vias[::-1]), _map())


def test_legacy_snapshot_cannot_establish_layer_widths() -> None:
    legacy = _snapshot(()).model_copy(update={"schema_version": "17"})
    with pytest.raises(ValueError, match="schema 18"):
        undersized_placed_microvia_drills(legacy, _map())


def test_evidence_rejects_forged_via_and_projection() -> None:
    from dataclasses import replace

    from kicad_tooling.hwrepo.design_lint_pcb_placed_microvia_drill import (
        PlacedMicroviaDrillEvidence,
        PlacedMicroviaDrillScan,
        placed_microvia_drill_candidates,
    )
    from tests.pcb_thermal_via_support import source_evidence

    via = _via(1)
    source = source_evidence(_snapshot((via,)))
    scan = PlacedMicroviaDrillScan(source, _map())
    with pytest.raises(ValueError, match="match source evidence"):
        PlacedMicroviaDrillEvidence(scan, _via(2))
    (candidate,) = placed_microvia_drill_candidates(source, _map())
    with pytest.raises(ValueError, match="match source evidence"):
        replace(candidate, evidence={"via_id": ("0" * 64,)})
