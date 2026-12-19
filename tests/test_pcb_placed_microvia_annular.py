"""Placed microvia copper-width review uses every native layer."""

import pytest

from kicad_tooling.hwrepo.pcb_placed_microvia_annular import (
    PcbPlacedMicroviaAnnularMap,
    undersized_placed_microvia_annuli,
)
from tests.pcb_placed_microvia_support import synthetic_microvia as _via
from tests.pcb_placed_microvia_support import synthetic_microvia_snapshot as _snapshot

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.placed_microvia_annular_below_minimum"),
]


def _map() -> PcbPlacedMicroviaAnnularMap:
    return PcbPlacedMicroviaAnnularMap(
        basis="Synthetic fabrication limit", minimum_annular_width_nm=100_001
    )


def test_microvia_annular_below_on_inner_layer_is_reviewed() -> None:
    via = _via(1)
    assert undersized_placed_microvia_annuli(_snapshot((via,)), _map()) == (via,)


def test_other_vias_and_equal_annulus_are_quiet() -> None:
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
    vias = (_via(1, kind="blind"), buried, _via(3, inner=400_002))
    assert undersized_placed_microvia_annuli(_snapshot(vias), _map()) == ()


def test_via_order_is_stable() -> None:
    vias = (_via(1), _via(2))
    assert undersized_placed_microvia_annuli(
        _snapshot(vias), _map()
    ) == undersized_placed_microvia_annuli(_snapshot(vias[::-1]), _map())


def test_legacy_snapshot_cannot_establish_layer_widths() -> None:
    legacy = _snapshot(()).model_copy(update={"schema_version": "17"})
    with pytest.raises(ValueError, match="schema 18"):
        undersized_placed_microvia_annuli(legacy, _map())


def test_evidence_rejects_forged_via_and_projection() -> None:
    from dataclasses import replace

    from kicad_tooling.hwrepo.design_lint_pcb_placed_microvia_annular import (
        PlacedMicroviaAnnularEvidence,
        PlacedMicroviaAnnularScan,
        placed_microvia_annular_candidates,
    )
    from tests.pcb_thermal_via_support import source_evidence

    via = _via(1)
    source = source_evidence(_snapshot((via,)))
    scan = PlacedMicroviaAnnularScan(source, _map())
    with pytest.raises(ValueError, match="match source evidence"):
        PlacedMicroviaAnnularEvidence(scan, _via(2))
    (candidate,) = placed_microvia_annular_candidates(source, _map())
    with pytest.raises(ValueError, match="match source evidence"):
        replace(candidate, evidence={"via_id": ("0" * 64,)})
