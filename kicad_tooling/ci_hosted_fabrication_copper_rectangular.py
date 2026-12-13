"""Exact-version native acceptance for rectangular Gerber pad flashes."""

from __future__ import annotations

import json
from pathlib import Path

from .ci_hosted_fabrication_copper_pad_flash import run_native_pad_flash_trial
from .ci_hosted_fabrication_receipt_models import NativeFabricationCopperRectPadReceipt
from .ci_hosted_support import HostedLog
from .hwrepo.evidence import digest

_FIXTURE_NAME = "pcb-fabrication-gerber-rect-pad.kicad_pcb"
_FIXTURE_SHA256 = "3a58cd43118527ef32b4b2cf90c4001510b94139f4b571a009b64c1fc417f6b6"
_SCOPE = "positive_x2_circular_primitives_and_rectangular_pad_flashes"


def fabrication_copper_rectangular_fixture_lane(
    root: Path, *, kicad_version: str, image: str, log: HostedLog
) -> Path:
    """Regenerate an exact native control and remove one copied Gerber pad flash."""
    trial = run_native_pad_flash_trial(
        root,
        fixture_name=_FIXTURE_NAME,
        fixture_sha256=_FIXTURE_SHA256,
        expected_scope=_SCOPE,
        kicad_version=kicad_version,
        image=image,
        log=log,
        lane="fabrication-copper-rect-pad",
    )
    export = trial.export
    receipt = NativeFabricationCopperRectPadReceipt(
        schema_version="1",
        status="PASS",
        fixture=_FIXTURE_NAME,
        fixture_sha256=export.source_sha256,
        kicad_version=kicad_version,
        image=export.image,
        native_artifacts_sha256=export.artifact_hashes,
        reference_d356_sha256=digest(export.d356),
        source_gerber_sha256={path.name: digest(path) for path in export.gerbers},
        mutated_gerber_sha256=digest(trial.mutated_gerber),
        source_unchanged=True,
        repeatable=True,
        control=trial.control,
        missing_pad_fault=trial.missing_pad_fault,
    )
    receipt_path = log.directory / f"fabrication-copper-rect-pad-{kicad_version}.json"
    receipt_path.write_text(
        json.dumps(receipt.model_dump(mode="json"), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    log.event(
        "fabrication-copper-rect-pad/review",
        "PASS",
        kicad_version=kicad_version,
        receipt=str(receipt_path),
        fixture_sha256=export.source_sha256,
    )
    return receipt_path
