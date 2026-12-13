"""Exact-version native acceptance for rounded-rectangle Gerber pad flashes."""

from __future__ import annotations

import json
from pathlib import Path

from .ci_hosted_fabrication_copper_pad_flash import run_native_pad_flash_trial
from .ci_hosted_fabrication_receipt_models import NativeFabricationCopperRoundRectPadReceipt
from .ci_hosted_support import HostedLog
from .hwrepo.evidence import digest

_FIXTURE_NAME = "pcb-fabrication-gerber-roundrect-pad.kicad_pcb"
_FIXTURE_SHA256 = "2932021b6e955dd1143f1a30102048c921806ce3ca7e54c726ac9592ba1a21a8"
_SCOPE = "positive_x2_circular_primitives_and_roundrect_pad_flashes"


def fabrication_copper_roundrect_fixture_lane(
    root: Path, *, kicad_version: str, image: str, log: HostedLog
) -> Path:
    """Regenerate a native control and remove one copied Gerber pad flash."""
    trial = run_native_pad_flash_trial(
        root,
        fixture_name=_FIXTURE_NAME,
        fixture_sha256=_FIXTURE_SHA256,
        expected_scope=_SCOPE,
        kicad_version=kicad_version,
        image=image,
        log=log,
        lane="fabrication-copper-roundrect-pad",
    )
    export = trial.export
    receipt = NativeFabricationCopperRoundRectPadReceipt(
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
    receipt_path = log.directory / f"fabrication-copper-roundrect-pad-{kicad_version}.json"
    receipt_path.write_text(
        json.dumps(receipt.model_dump(mode="json"), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    log.event(
        "fabrication-copper-roundrect-pad/review",
        "PASS",
        kicad_version=kicad_version,
        receipt=str(receipt_path),
        fixture_sha256=export.source_sha256,
    )
    return receipt_path
