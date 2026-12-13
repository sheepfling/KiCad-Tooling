"""Exact-version native acceptance for rectangular Gerber pad flashes."""

from __future__ import annotations

import json
import re
import tempfile
from pathlib import Path

from .ci_hosted_fabrication_copper_support import (
    export_native_copper_fixture,
    replace_gerber,
    require_finding,
    review_copper_outputs,
)
from .ci_hosted_fabrication_receipt_models import NativeFabricationCopperRectPadReceipt
from .ci_hosted_kicad10_images import KICAD_10_NATIVE_TOOLCHAINS
from .ci_hosted_support import HostedLog, tooling_checkout_root
from .hwrepo.evidence import digest

_FIXTURE_NAME = "pcb-fabrication-gerber-rect-pad.kicad_pcb"
_FIXTURE_SHA256 = "3a58cd43118527ef32b4b2cf90c4001510b94139f4b571a009b64c1fc417f6b6"
_PAD_FLASH = re.compile(r"(?m)(%TO\.P,J1,1\*%\n%TO\.N,RETURN_A\*%\n)X[^\n]*D03\*\n")


def fabrication_copper_rectangular_fixture_lane(
    root: Path, *, kicad_version: str, image: str, log: HostedLog
) -> Path:
    """Regenerate an exact native control and remove one copied Gerber pad flash."""
    root = root.resolve()
    if (kicad_version, image) not in KICAD_10_NATIVE_TOOLCHAINS:
        raise ValueError("Native copper review requires a registered exact KiCad 10 image")

    fixture = tooling_checkout_root() / "kicad_tooling/hwrepo/fixtures" / _FIXTURE_NAME
    if digest(fixture) != _FIXTURE_SHA256:
        raise ValueError("Synthetic rectangular-pad board changed from its reviewed digest")

    scratch = Path(tempfile.mkdtemp(prefix="fabrication-copper-rect-pad-", dir=log.directory))
    export = export_native_copper_fixture(
        root,
        fixture,
        scratch,
        kicad_version=kicad_version,
        image=image,
        log=log,
        lane="fabrication-copper-rect-pad",
    )
    control = review_copper_outputs(export.gerbers, export.d356, kicad_version)
    if control.status != "MATCHED" or control.terminal_count != 6:
        raise ValueError(f"Native rectangular-pad control did not match: {control.findings}")
    if control.scope != "positive_x2_circular_primitives_and_rectangular_pad_flashes":
        raise ValueError(f"Native rectangular-pad scope changed unexpectedly: {control.scope}")

    fcu = next((path for path in export.gerbers if "F_Cu" in path.name), None)
    if fcu is None:
        raise ValueError("Native rectangular-pad output did not contain F.Cu")
    original = fcu.read_text(encoding="ascii")
    fault_text, count = _PAD_FLASH.subn(r"\1", original, count=1)
    if count != 1:
        raise ValueError("Native F.Cu output no longer contains the reviewed J1 rectangular pad")

    fault_path = scratch / "faults" / fcu.name
    fault_path.parent.mkdir()
    fault_path.write_text(fault_text, encoding="ascii")
    missing_pad = review_copper_outputs(
        replace_gerber(export.gerbers, fcu, fault_path), export.d356, kicad_version
    )
    require_finding(missing_pad, "MISSING_TERMINAL_COPPER")
    if missing_pad.findings[0].nets != ("RETURN_A",):
        raise ValueError(f"Rectangular-pad mutation was not localized: {missing_pad.findings}")

    source_unchanged = digest(export.source) == export.source_sha256 == digest(fixture)
    if not source_unchanged:
        raise ValueError("Native rectangular-pad mutation changed its source board")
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
        mutated_gerber_sha256=digest(fault_path),
        source_unchanged=True,
        repeatable=True,
        control=control,
        missing_pad_fault=missing_pad,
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
