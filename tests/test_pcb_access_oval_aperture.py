"""Deterministic test-access probe fit for oval PCB pads."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.pcb_connectivity_observations import (
    PcbAccessProbeObservation,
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
                id="oval-fit",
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


def _snapshot(inscribed_diameter_nm: int) -> PcbConnectivitySnapshot:
    return PcbConnectivitySnapshot(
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
            ),
        ),
        net_ties=(),
        zones=(),
        vias=(),
        access_probe_observations=(
            PcbAccessProbeObservation(
                endpoint="TP1.1",
                side="front",
                target_net="ACCESS",
                target_exposed=True,
                obstacle=None,
                obstacle_net=None,
                distance_nm=None,
                target_aperture_shape="oval",
                target_aperture_diameter_nm=inscribed_diameter_nm,
            ),
        ),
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
