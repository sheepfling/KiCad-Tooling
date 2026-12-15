"""Exact-version native fault and control for Gerber region contours."""

from __future__ import annotations

import re
import tempfile
from pathlib import Path

from .ci_hosted_fabrication_copper_support import (
    export_native_copper_fixture,
    replace_gerber,
    require_finding,
    review_copper_outputs,
)
from .ci_hosted_support import HostedLog
from .hwrepo.evidence import digest
from .hwrepo.release_fabrication_copper_models import FabricationCopperReview

_REGION = re.compile(r"(?ms)^G36\*\n.*?^G37\*\n")
_SECOND_CONTOUR = (
    "X8000000Y0D02*\n"
    "X20000000Y0D01*\n"
    "X20000000Y-10000000D01*\n"
    "X8000000Y-10000000D01*\n"
    "X8000000Y0D01*\n"
)
_MULTIPLE_CONTOURS = (
    "G36*\n"
    "X0Y0D02*\n"
    "X12000000Y0D01*\n"
    "X12000000Y-10000000D01*\n"
    "X0Y-10000000D01*\n"
    "X0Y0D01*\n" + _SECOND_CONTOUR + "G37*\n"
)


def split_native_region_into_contours(gerber: bytes) -> bytes:
    """Replace one native zone boundary with two overlapping closed contours."""
    text = gerber.decode("ascii")
    matches = tuple(_REGION.finditer(text))
    if len(matches) != 1:
        raise ValueError("Synthetic solid-zone F.Cu export must have one G36/G37 region")
    start, end = matches[0].span()
    return (text[:start] + _MULTIPLE_CONTOURS + text[end:]).encode("ascii")


def remove_second_contour(gerber: bytes) -> bytes:
    """Remove only the second output contour, preserving its D356 reference."""
    text = gerber.decode("ascii")
    if text.count(_SECOND_CONTOUR) != 1:
        raise ValueError("Multiple-contour F.Cu output has no unique second contour")
    return text.replace(_SECOND_CONTOUR, "", 1).encode("ascii")


def fabrication_copper_multi_contour_fixture_lane(
    root: Path,
    *,
    kicad_version: str,
    image: str,
    log: HostedLog,
) -> tuple[FabricationCopperReview, FabricationCopperReview]:
    """Review a native-exported synthetic zone with a multi-contour mutation."""
    root = root.resolve()
    fixture = root / "kicad_tooling/hwrepo/fixtures/pcb-return-copper-zone-solid.kicad_pcb"
    scratch = Path(tempfile.mkdtemp(prefix="multiple-contour-export-", dir=log.directory))
    native = export_native_copper_fixture(
        root,
        fixture,
        scratch,
        kicad_version=kicad_version,
        image=image,
        log=log,
        lane="fabrication-copper-multiple-contours",
    )
    fcu = next((path for path in native.gerbers if "F_Cu" in path.name), None)
    if fcu is None:
        raise ValueError("Native copper output did not contain F.Cu")
    original_gerber = fcu.read_bytes()
    original_d356 = native.d356.read_bytes()
    multi_path = log.directory / "multiple-contours-F_Cu.gbr"
    multi_path.write_bytes(split_native_region_into_contours(original_gerber))
    control = review_copper_outputs(
        replace_gerber(native.gerbers, fcu, multi_path), native.d356, kicad_version
    )
    if control.status != "MATCHED" or control.region_count != 2:
        raise ValueError(f"Native multi-contour control did not match: {control.findings}")
    fault_path = log.directory / "missing-contour-F_Cu.gbr"
    fault_path.write_bytes(remove_second_contour(multi_path.read_bytes()))
    fault = review_copper_outputs(
        replace_gerber(native.gerbers, fcu, fault_path), native.d356, kicad_version
    )
    require_finding(fault, "OPEN_NET_COMPONENTS")
    if control != review_copper_outputs(
        replace_gerber(native.gerbers, fcu, multi_path), native.d356, kicad_version
    ) or fault != review_copper_outputs(
        replace_gerber(native.gerbers, fcu, fault_path), native.d356, kicad_version
    ):
        raise ValueError("Multi-contour native review reports are not repeatable")
    if fcu.read_bytes() != original_gerber or native.d356.read_bytes() != original_d356:
        raise ValueError("Native reference Gerber or IPC-D-356 changed during output mutations")
    if digest(native.source) != native.source_sha256:
        raise ValueError("Synthetic native board changed during output mutations")
    log.event(
        "fabrication-copper-multiple-contours/review",
        "PASS",
        control_status=control.status,
        control_regions=control.region_count,
        fault_status=fault.status,
        fault_codes=",".join(finding.code for finding in fault.findings),
        source_sha256=native.source_sha256,
        d356_sha256=digest(native.d356),
    )
    return control, fault
