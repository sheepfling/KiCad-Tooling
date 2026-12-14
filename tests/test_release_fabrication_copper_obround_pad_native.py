"""Exact-version native controls for obround Gerber pad flashes."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted import HostedLog
from kicad_tooling.ci_hosted_fabrication_copper_obround import (
    fabrication_copper_obround_fixture_lane,
    fabrication_copper_rotated_obround_fixture_lane,
)
from kicad_tooling.ci_hosted_fabrication_receipt_models import (
    NativeFabricationCopperObroundPadReceipt,
)
from kicad_tooling.ci_hosted_kicad10_images import KICAD_10_NATIVE_TOOLCHAINS

pytestmark = [
    pytest.mark.release_lint,
    pytest.mark.evidence_lint,
    pytest.mark.pcb_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_FABRICATION_COPPER_OBROUND_PADS") != "1",
        reason="native obround pad review runs in the digest-pinned package lane",
    ),
]


@pytest.mark.parametrize(
    "version,image",
    KICAD_10_NATIVE_TOOLCHAINS,
    ids=tuple(version for version, _image in KICAD_10_NATIVE_TOOLCHAINS),
)
def test_native_obround_pad_control_fault_and_repeatability(version: str, image: str) -> None:
    root = Path(__file__).parents[1]
    log = HostedLog(root, f"native-fabrication-copper-obround-pad-{version}")
    receipt_path = fabrication_copper_obround_fixture_lane(
        root, kicad_version=version, image=image, log=log
    )
    receipt = NativeFabricationCopperObroundPadReceipt.model_validate_json(
        receipt_path.read_bytes()
    )

    assert receipt.schema_version == "1"
    assert receipt.status == "PASS"
    assert receipt.fixture == "pcb-fabrication-gerber-obround-pad.kicad_pcb"
    assert receipt.kicad_version == version
    assert receipt.repeatable is True
    assert receipt.source_unchanged is True
    assert len(receipt.fixture_sha256) == 64
    assert len(receipt.reference_d356_sha256) == 64
    assert len(receipt.mutated_gerber_sha256) == 64
    assert receipt.control.status == "MATCHED"
    assert receipt.control.scope == "positive_x2_circular_primitives_and_obround_pad_flashes"
    assert receipt.control.terminal_count == 6
    assert receipt.missing_pad_fault.status == "REVIEW"
    assert [finding.code for finding in receipt.missing_pad_fault.findings] == [
        "MISSING_TERMINAL_COPPER"
    ]
    assert receipt.missing_pad_fault.findings[0].nets == ("RETURN_A",)


@pytest.mark.parametrize(
    "version,image",
    KICAD_10_NATIVE_TOOLCHAINS,
    ids=tuple(version for version, _image in KICAD_10_NATIVE_TOOLCHAINS),
)
def test_native_rotated_obround_pad_control_fault_and_repeatability(
    version: str, image: str
) -> None:
    root = Path(__file__).parents[1]
    log = HostedLog(root, f"native-fabrication-copper-rotated-obround-pad-{version}")
    receipt_path = fabrication_copper_rotated_obround_fixture_lane(
        root, kicad_version=version, image=image, log=log
    )
    receipt = NativeFabricationCopperObroundPadReceipt.model_validate_json(
        receipt_path.read_bytes()
    )

    assert receipt.schema_version == "1"
    assert receipt.status == "PASS"
    assert receipt.fixture == "pcb-fabrication-gerber-rotated-obround-pad.kicad_pcb"
    assert receipt.kicad_version == version
    assert receipt.repeatable is True
    assert receipt.source_unchanged is True
    assert len(receipt.fixture_sha256) == 64
    assert len(receipt.reference_d356_sha256) == 64
    assert len(receipt.mutated_gerber_sha256) == 64
    assert receipt.control.status == "MATCHED"
    assert receipt.control.scope == "positive_x2_circular_primitives_and_obround_pad_flashes"
    assert receipt.control.terminal_count == 6
    assert receipt.missing_pad_fault.status == "REVIEW"
    assert [finding.code for finding in receipt.missing_pad_fault.findings] == [
        "MISSING_TERMINAL_COPPER"
    ]
    assert receipt.missing_pad_fault.findings[0].nets == ("RETURN_A",)
