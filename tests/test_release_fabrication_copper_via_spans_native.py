"""Exact KiCad 10.0.9 fault/control coverage for IPC-D-356A via spans."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted import HostedLog
from kicad_tooling.ci_hosted_fabrication_copper_via_spans import (
    fabrication_copper_via_span_fixture_lane,
)
from kicad_tooling.ci_hosted_kicad10_images import KICAD_10_0_9_IPCD356A_TOOLCHAIN

pytestmark = [
    pytest.mark.release_lint,
    pytest.mark.evidence_lint,
    pytest.mark.pcb_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_FABRICATION_COPPER_VIA_SPANS") != "1",
        reason="native blind/buried via-span review runs in the digest-pinned package lane",
    ),
]


def test_native_blind_and_buried_via_spans_control_fault_and_repeatability() -> None:
    version, image = KICAD_10_0_9_IPCD356A_TOOLCHAIN
    root = Path(__file__).parents[1]
    log = HostedLog(root, "native-fabrication-copper-via-spans")
    evidence = fabrication_copper_via_span_fixture_lane(
        root,
        kicad_version=version,
        image=image,
        log=log,
    )

    assert len(evidence.fixture_sha256) == 64
    assert len(evidence.d356_sha256) == 64
    assert set(evidence.native_artifact_sha256) == {
        "board-F_Cu.gbr",
        "board-In1_Cu.gbr",
        "board-In2_Cu.gbr",
        "board-B_Cu.gbr",
        "board.d356",
    }
    assert evidence.source_unchanged is True
    assert evidence.control.status == "MATCHED"
    assert evidence.control.kicad_version == "10.0.9"
    assert evidence.control.layer_names == ("F.Cu", "In1.Cu", "In2.Cu", "B.Cu")
    assert evidence.control.terminal_count == 5
    assert evidence.blind_span_fault.status == "REVIEW"
    assert [(finding.code, finding.layers) for finding in evidence.blind_span_fault.findings] == [
        ("MISSING_TERMINAL_COPPER", ("F.Cu",))
    ]
    assert evidence.buried_span_fault.status == "REVIEW"
    assert [(finding.code, finding.layers) for finding in evidence.buried_span_fault.findings] == [
        ("MISSING_TERMINAL_COPPER", ("In2.Cu",))
    ]
