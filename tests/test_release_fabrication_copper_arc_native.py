"""Exact-version native controls for circular Gerber copper strokes."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted import HostedLog
from kicad_tooling.ci_hosted_fabrication_copper_arcs import (
    fabrication_copper_arc_fixture_lane,
)
from kicad_tooling.ci_hosted_fabrication_receipt_models import (
    NativeFabricationCopperArcReceipt,
)
from kicad_tooling.ci_hosted_kicad10_images import KICAD_10_NATIVE_TOOLCHAINS

pytestmark = [
    pytest.mark.release_lint,
    pytest.mark.evidence_lint,
    pytest.mark.pcb_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_FABRICATION_COPPER_ARCS") != "1",
        reason="native copper-arc review runs in the digest-pinned package lane",
    ),
]


@pytest.mark.parametrize(
    "version,image",
    KICAD_10_NATIVE_TOOLCHAINS,
    ids=tuple(version for version, _image in KICAD_10_NATIVE_TOOLCHAINS),
)
def test_native_fabrication_copper_arc_control_fault_and_repeatability(
    version: str, image: str
) -> None:
    root = Path(__file__).parents[1]
    log = HostedLog(root, f"native-fabrication-copper-arcs-{version}")
    receipt_path = fabrication_copper_arc_fixture_lane(
        root, kicad_version=version, image=image, log=log
    )
    receipt = NativeFabricationCopperArcReceipt.model_validate_json(receipt_path.read_bytes())

    assert receipt.schema_version == "1"
    assert receipt.status == "PASS"
    assert receipt.fixture == "pcb-fabrication-gerber-arc.kicad_pcb"
    assert receipt.kicad_version == version
    assert receipt.repeatable is True
    assert receipt.source_unchanged is True
    assert len(receipt.fixture_sha256) == 64
    assert len(receipt.reference_d356_sha256) == 64
    assert len(receipt.mutated_gerber_sha256) == 64
    assert receipt.control.status == "MATCHED"
    assert receipt.control.terminal_count == 6
    assert receipt.arc_removed_fault.status == "REVIEW"
    assert [finding.code for finding in receipt.arc_removed_fault.findings] == [
        "OPEN_NET_COMPONENTS"
    ]
    assert receipt.arc_removed_fault.findings[0].nets == ("RETURN_A",)
