"""Deterministic test-access probe fit for circular, oval, and rectangular pads."""

from __future__ import annotations

from typing import Literal

import pytest

from kicad_tooling.hwrepo.pcb_connectivity_observations import (
    PcbAccessProbeObservation,
    PcbFootprintPlacementObservation,
    PcbPadConnectivityObservation,
)
from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot
from kicad_tooling.hwrepo.pcb_test_access_models import (
    PcbAccessAnalysis,
    RequiredTestAccess,
)
from kicad_tooling.hwrepo.pcb_test_access_models import (
    TestAccessAnalysis as AccessAnalysis,
)
from kicad_tooling.hwrepo.pcb_test_access_models import (
    TestAccessEndpointRequirement as AccessEndpointRequirement,
)
from kicad_tooling.hwrepo.pcb_test_access_models import (
    TestAccessProbeEnvelope as AccessProbeEnvelope,
)
from kicad_tooling.hwrepo.test_access import pcb_probe_envelope_checks

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.pcb_lint]


def _requirement() -> AccessAnalysis:
    return AccessAnalysis(
        basis="Synthetic probe requests a centered circular tip envelope",
        pcb_accessibility=PcbAccessAnalysis(basis="Synthetic native pad aperture measurement"),
        decisions=(
            RequiredTestAccess(
                mode="required",
                id="pad-fit",
                basis="Synthetic access target requires the authored probe envelope",
                net="ACCESS",
                endpoints=(
                    AccessEndpointRequirement(
                        kind="test_point",
                        reference="TP1",
                        symbol="Synthetic:AccessTarget",
                        footprint="Synthetic:AccessTarget",
                        pin="TP1.1",
                        electrical_type="passive",
                        approach_side="front",
                        probe_envelope=AccessProbeEnvelope(
                            tip_diameter_mm=0.6,
                            clearance_mm=0.1,
                        ),
                    ),
                ),
            ),
        ),
    )


def _snapshot(
    inscribed_diameter_nm: int,
    *,
    shape: Literal["oval", "rectangle"] = "oval",
    schema_version: Literal["16", "17"] = "17",
) -> PcbConnectivitySnapshot:
    return PcbConnectivitySnapshot(
        schema_version=schema_version,
        board_sha256="a" * 64,
        kicad_version="10.0.5",
        image="registry.example/kicad:10.0.5@sha256:" + "b" * 64,
        probe_sha256="c" * 64,
        zones_refilled=True,
        pads=(
            PcbPadConnectivityObservation(
                pad="TP1.1",
                net="ACCESS",
                footprint="Synthetic:AccessTarget",
                dnp=False,
                connected_pads=("TP1.1",),
                connected_zones=(),
                connected_islands=(),
                connected_vias=(),
                positions_nm=((0, 0),),
            ),
        ),
        net_ties=(),
        zones=(),
        vias=(),
        tracks=(),
        copper_layers=("F.Cu", "B.Cu"),
        rule_areas=(),
        footprints=(
            PcbFootprintPlacementObservation(
                reference="TP1",
                footprint="Synthetic:AccessTarget",
                dnp=False,
                value="AccessTarget",
                position_nm=(0, 0),
                orientation_microdegrees=0,
                side="F.Cu",
            ),
        ),
        footprint_outlines=(),
        touch_pad_clearance_observations=(),
        touch_pad_clearance_requests_sha256=None,
        access_probe_observations=(
            PcbAccessProbeObservation(
                endpoint="TP1.1",
                side="front",
                target_net="ACCESS",
                target_exposed=True,
                obstacle=None,
                obstacle_net=None,
                distance_nm=None,
                target_aperture_shape=shape,
                target_aperture_diameter_nm=inscribed_diameter_nm,
            ),
        ),
        access_probe_requests_sha256="d" * 64,
    )


def test_oval_fit_accepts_exact_inscribed_circle_boundary() -> None:
    rows = pcb_probe_envelope_checks(_requirement(), _snapshot(800_000))

    assert len(rows) == 1
    assert rows[0].status == "PASS"
    assert "oval target mask aperture inscribed-circle diameter is 0.8 mm" in rows[0].detail


def test_oval_fit_rejects_one_nanometer_below_required_envelope() -> None:
    rows = pcb_probe_envelope_checks(_requirement(), _snapshot(799_999))

    assert len(rows) == 1
    assert rows[0].status == "FAIL"
    assert "inscribed-circle diameter is 0.799999 mm" in rows[0].detail


def test_oval_fit_requires_positive_native_diameter_evidence() -> None:
    with pytest.raises(ValueError, match="positive fit diameter"):
        PcbAccessProbeObservation(
            endpoint="TP1.1",
            side="front",
            target_net="ACCESS",
            target_exposed=True,
            obstacle=None,
            obstacle_net=None,
            distance_nm=None,
            target_aperture_shape="oval",
            target_aperture_diameter_nm=0,
        )


def test_rectangular_fit_accepts_exact_inscribed_circle_boundary() -> None:
    rows = pcb_probe_envelope_checks(_requirement(), _snapshot(800_000, shape="rectangle"))

    assert len(rows) == 1
    assert rows[0].status == "PASS"
    assert "rectangle target mask aperture inscribed-circle diameter is 0.8 mm" in rows[0].detail


def test_rectangular_fit_rejects_one_nanometer_below_required_envelope() -> None:
    rows = pcb_probe_envelope_checks(_requirement(), _snapshot(799_999, shape="rectangle"))

    assert len(rows) == 1
    assert rows[0].status == "FAIL"
    assert (
        "rectangle target mask aperture inscribed-circle diameter is 0.799999 mm" in rows[0].detail
    )


def test_rectangular_fit_requires_positive_native_diameter_evidence() -> None:
    with pytest.raises(ValueError, match="positive fit diameter"):
        PcbAccessProbeObservation(
            endpoint="TP1.1",
            side="front",
            target_net="ACCESS",
            target_exposed=True,
            obstacle=None,
            obstacle_net=None,
            distance_nm=None,
            target_aperture_shape="rectangle",
            target_aperture_diameter_nm=0,
        )


def test_rectangular_aperture_evidence_requires_snapshot_schema_17() -> None:
    with pytest.raises(ValueError, match="requires native PCB schema v17 or later"):
        _snapshot(800_000, shape="rectangle", schema_version="16")


def test_unsupported_aperture_with_measured_clearance_fault_still_fails() -> None:
    snapshot = _snapshot(800_000)
    observation = snapshot.access_probe_observations[0]
    observation = observation.model_copy(
        update={
            "target_aperture_shape": "unsupported",
            "target_aperture_diameter_nm": None,
            "obstacle": "J1.1",
            "obstacle_net": "OTHER",
            "distance_nm": 399_999,
        }
    )
    snapshot = snapshot.model_copy(update={"access_probe_observations": (observation,)})
    assert pcb_probe_envelope_checks(_requirement(), snapshot)[0].status == "FAIL"
