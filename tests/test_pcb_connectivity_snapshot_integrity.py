"""Reject internally inconsistent native PCB pad-connectivity evidence."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from tests.design_lint_fixtures.pcb_return_paths import pad, snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.pcb_lint]


def test_connected_pad_component_cannot_mix_native_net_assignments() -> None:
    with pytest.raises(ValidationError, match="connected pads have different nets"):
        snapshot(
            (
                pad("J1.7", "RETURN_A", connected=("J1.7", "J2.7")),
                pad("J2.7", "RETURN_B", connected=("J1.7", "J2.7")),
            )
        )


def test_connected_pad_component_membership_must_be_reciprocal() -> None:
    with pytest.raises(ValidationError, match="membership must be symmetric"):
        snapshot(
            (
                pad("J1.7", connected=("J1.7", "J2.7")),
                pad("J2.7"),
            )
        )


def test_connected_pad_component_accepts_case_insensitive_references() -> None:
    observed = snapshot(
        (
            pad("j1.7", connected=("J1.7", "j2.7")),
            pad("J2.7", connected=("j1.7", "J2.7")),
        )
    )

    assert tuple(item.pad for item in observed.pads) == ("j1.7", "J2.7")


def test_v18_rejects_incomplete_or_contradictory_via_layer_widths() -> None:
    from kicad_tooling.hwrepo.pcb_connectivity_observations import (
        PcbViaLayerWidth,
        PcbViaObservation,
    )
    from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot

    via = PcbViaObservation(
        id="d" * 64,
        net="RETURN",
        x_nm=1,
        y_nm=1,
        start_layer="F.Cu",
        end_layer="B.Cu",
        diameter_nm=800_000,
        drill_nm=300_000,
        kind="through",
        multiplicity=1,
        layer_widths=(PcbViaLayerWidth(layer="F.Cu", diameter_nm=800_000),),
    )
    data = {
        "schema_version": "18",
        "board_sha256": "a" * 64,
        "kicad_version": "10.0.5",
        "image": "synthetic",
        "probe_sha256": "b" * 64,
        "zones_refilled": True,
        "pads": (),
        "net_ties": (),
        "zones": (),
        "vias": (via,),
        "access_probe_observations": (),
        "access_probe_requests_sha256": None,
        "tracks": (),
        "copper_layers": ("F.Cu", "B.Cu"),
        "touch_pad_clearance_observations": (),
        "touch_pad_clearance_requests_sha256": None,
        "rule_areas": (),
        "footprints": (),
        "footprint_outlines": (),
    }
    with pytest.raises(ValidationError, match="complete ordered span"):
        PcbConnectivitySnapshot.model_validate(data)
    complete = via.model_copy(
        update={
            "layer_widths": (*via.layer_widths, PcbViaLayerWidth(layer="B.Cu", diameter_nm=700_000))
        }
    )
    assert PcbConnectivitySnapshot.model_validate({**data, "vias": (complete,)}).vias
    wrong = complete.model_copy(update={"diameter_nm": 900_000})
    with pytest.raises(ValidationError, match="top diameter"):
        PcbConnectivitySnapshot.model_validate({**data, "vias": (wrong,)})
