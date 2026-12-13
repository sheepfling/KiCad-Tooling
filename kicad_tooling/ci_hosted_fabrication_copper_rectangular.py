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
_ROTATED_FIXTURE_NAME = "pcb-fabrication-gerber-rotated-rect-pad.kicad_pcb"
_ROTATED_FIXTURE_SHA256 = "437d691e77402a54c37c2077b12f908ebdaf6af42189e54e34185139d317791a"
_SCOPE = "positive_x2_circular_primitives_and_rectangular_pad_flashes"


def fabrication_copper_rectangular_fixture_lane(
    root: Path, *, kicad_version: str, image: str, log: HostedLog
) -> Path:
    """Regenerate an exact native control and remove one copied Gerber pad flash."""
    return _rectangular_pad_fixture_lane(
        root,
        fixture_name=_FIXTURE_NAME,
        fixture_sha256=_FIXTURE_SHA256,
        lane="fabrication-copper-rect-pad",
        kicad_version=kicad_version,
        image=image,
        log=log,
    )


def fabrication_copper_rotated_rectangular_fixture_lane(
    root: Path, *, kicad_version: str, image: str, log: HostedLog
) -> Path:
    """Regenerate a rotated native control and remove its copied Gerber pad flash."""
    return _rectangular_pad_fixture_lane(
        root,
        fixture_name=_ROTATED_FIXTURE_NAME,
        fixture_sha256=_ROTATED_FIXTURE_SHA256,
        lane="fabrication-copper-rotated-rect-pad",
        kicad_version=kicad_version,
        image=image,
        log=log,
    )


def _rectangular_pad_fixture_lane(
    root: Path,
    *,
    fixture_name: str,
    fixture_sha256: str,
    lane: str,
    kicad_version: str,
    image: str,
    log: HostedLog,
) -> Path:
    trial = run_native_pad_flash_trial(
        root,
        fixture_name=fixture_name,
        fixture_sha256=fixture_sha256,
        expected_scope=_SCOPE,
        kicad_version=kicad_version,
        image=image,
        log=log,
        lane=lane,
    )
    export = trial.export
    receipt = NativeFabricationCopperRectPadReceipt(
        schema_version="1",
        status="PASS",
        fixture=fixture_name,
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
    receipt_path = log.directory / f"{lane}-{kicad_version}.json"
    receipt_path.write_text(
        json.dumps(receipt.model_dump(mode="json"), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    log.event(
        f"{lane}/review",
        "PASS",
        kicad_version=kicad_version,
        receipt=str(receipt_path),
        fixture_sha256=export.source_sha256,
    )
    return receipt_path
