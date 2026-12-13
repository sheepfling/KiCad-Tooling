"""Shared exact-native control and missing-pad fault for Gerber pad flashes."""

from __future__ import annotations

import re
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .ci_hosted_fabrication_copper_support import (
    NativeFabricationCopperExport,
    export_native_copper_fixture,
    replace_gerber,
    require_finding,
    review_copper_outputs,
)
from .ci_hosted_kicad10_images import KICAD_10_NATIVE_TOOLCHAINS
from .ci_hosted_support import HostedLog, tooling_checkout_root
from .hwrepo.evidence import digest
from .hwrepo.release_fabrication_copper_models import FabricationCopperReview

_PAD_FLASH = re.compile(r"(?m)(%TO\.P,J1,1\*%\n%TO\.N,RETURN_A\*%\n)X[^\n]*D03\*\n")


@dataclass(frozen=True, slots=True)
class NativeFabricationCopperPadFlashTrial:
    """Exact native exports and one output-only missing-pad fault."""

    export: NativeFabricationCopperExport
    control: FabricationCopperReview
    missing_pad_fault: FabricationCopperReview
    mutated_gerber: Path


def run_native_pad_flash_trial(
    root: Path,
    *,
    fixture_name: str,
    fixture_sha256: str,
    expected_scope: str,
    kicad_version: str,
    image: str,
    log: HostedLog,
    lane: str,
) -> NativeFabricationCopperPadFlashTrial:
    """Export one tooling fixture twice, then remove J1 pad copper from a copy."""
    root = root.resolve()
    if (kicad_version, image) not in KICAD_10_NATIVE_TOOLCHAINS:
        raise ValueError("Native copper review requires a registered exact KiCad 10 image")

    fixture = tooling_checkout_root() / "kicad_tooling/hwrepo/fixtures" / fixture_name
    if digest(fixture) != fixture_sha256:
        raise ValueError(
            f"Synthetic pad-flash board changed from its reviewed digest: {fixture_name}"
        )

    scratch = Path(tempfile.mkdtemp(prefix=f"{lane}-", dir=log.directory))
    export = export_native_copper_fixture(
        root,
        fixture,
        scratch,
        kicad_version=kicad_version,
        image=image,
        log=log,
        lane=lane,
    )
    control = review_copper_outputs(export.gerbers, export.d356, kicad_version)
    if control.status != "MATCHED" or control.terminal_count != 6:
        raise ValueError(f"Native pad-flash control did not match: {control.findings}")
    if control.scope != expected_scope:
        raise ValueError(f"Native pad-flash scope changed unexpectedly: {control.scope}")

    fcu = next((path for path in export.gerbers if "F_Cu" in path.name), None)
    if fcu is None:
        raise ValueError("Native pad-flash output did not contain F.Cu")
    original = fcu.read_text(encoding="ascii")
    fault_text, count = _PAD_FLASH.subn(r"\1", original, count=1)
    if count != 1:
        raise ValueError("Native F.Cu output no longer contains the reviewed J1 pad")

    fault_path = scratch / "faults" / fcu.name
    fault_path.parent.mkdir()
    fault_path.write_text(fault_text, encoding="ascii")
    missing_pad = review_copper_outputs(
        replace_gerber(export.gerbers, fcu, fault_path), export.d356, kicad_version
    )
    require_finding(missing_pad, "MISSING_TERMINAL_COPPER")
    if missing_pad.findings[0].nets != ("RETURN_A",):
        raise ValueError(f"Pad-flash mutation was not localized: {missing_pad.findings}")
    if digest(export.source) != export.source_sha256 or export.source_sha256 != digest(fixture):
        raise ValueError("Native pad-flash mutation changed its source board")

    return NativeFabricationCopperPadFlashTrial(export, control, missing_pad, fault_path)
