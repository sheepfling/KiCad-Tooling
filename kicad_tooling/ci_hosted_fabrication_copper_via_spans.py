"""Exact KiCad 10.0.9 acceptance for blind and buried via copper spans."""

from __future__ import annotations

import os
import re
import shutil
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .ci_hosted_fabrication_support import normalized_fabrication_artifact_hashes
from .ci_hosted_kicad10_images import KICAD_10_0_9_IPCD356A_TOOLCHAIN
from .ci_hosted_support import HostedLog, tooling_checkout_root
from .hwrepo.evidence import digest
from .hwrepo.release_fabrication_copper_models import FabricationCopperReview
from .hwrepo.release_fabrication_copper_review import review_fabrication_copper_connectivity

_FIXTURE_NAME = "blind-buried-vias.kicad_pcb"
_FIXTURE_SHA256 = "9dd211a6ff3c4e99007100eaa0c2fd21d098295307180c283803b0bfa89709a8"
_D356_NAME = "blind-buried-vias.d356"
_D356_SHA256 = "3d6c664ba34c032d26ade883cef8d803807a71c72f4d663874d1b047fb57f1d5"
_VIA_FLASH = re.compile(r"^X(?P<x>\d+)Y(?P<y>-?\d+)D03\*$")


@dataclass(frozen=True, slots=True)
class NativeViaSpanEvidence:
    """Repeat-checked native reports for one control and two span-layer faults."""

    fixture_sha256: str
    d356_sha256: str
    native_artifact_sha256: dict[str, str]
    control: FabricationCopperReview
    blind_span_fault: FabricationCopperReview
    buried_span_fault: FabricationCopperReview
    source_unchanged: bool


def fabrication_copper_via_span_fixture_lane(
    root: Path, *, kicad_version: str, image: str, log: HostedLog
) -> NativeViaSpanEvidence:
    """Export one four-layer control twice and remove only two copied via flashes."""
    if (kicad_version, image) != KICAD_10_0_9_IPCD356A_TOOLCHAIN:
        raise ValueError("Via-span review requires the exact pinned KiCad 10.0.9 image")
    fixture_root = tooling_checkout_root() / "tests/fixtures/fabrication-copper-review"
    fixture = fixture_root / _FIXTURE_NAME
    expected_d356 = fixture_root / _D356_NAME
    if digest(fixture) != _FIXTURE_SHA256 or digest(expected_d356) != _D356_SHA256:
        raise ValueError("Synthetic blind/buried via evidence changed from its reviewed digest")

    scratch = Path(tempfile.mkdtemp(prefix="fabrication-copper-via-spans-", dir=log.directory))
    inputs, output = scratch / "input", scratch / "output"
    inputs.mkdir()
    output.mkdir()
    shutil.copyfile(fixture, inputs / "board.kicad_pcb")
    source = inputs / "board.kicad_pcb"
    source_sha256 = digest(source)
    user: tuple[str, ...] = ()
    if sys.platform != "win32":
        user = ("--user", f"{os.getuid()}:{os.getgid()}")
    script = (
        'actual="$(kicad-cli version)"\n'
        f'test "$actual" = "{kicad_version}"\n'
        "for run in first repeat; do\n"
        '  mkdir -p "/output/${run}"\n'
        "  kicad-cli pcb export gerbers --layers F.Cu,In1.Cu,In2.Cu,B.Cu "
        '--no-protel-ext --check-zones --output "/output/${run}" "/fixtures/board.kicad_pcb"\n'
        '  kicad-cli pcb export ipcd356 --output "/output/${run}/board.d356" '
        '"/fixtures/board.kicad_pcb"\n'
        "done\n"
    )
    argv = (
        "docker",
        "run",
        "--rm",
        "--platform",
        "linux/amd64",
        "--network",
        "none",
        "--read-only",
        "--tmpfs",
        "/tmp:rw,nosuid,nodev,size=64m",
        *user,
        "-e",
        "HOME=/tmp/kicad-copper-via-spans",
        "-v",
        f"{inputs}:/fixtures:ro",
        "-v",
        f"{output}:/output:rw",
        "-w",
        "/fixtures",
        "--entrypoint",
        "/bin/sh",
        image,
        "-ec",
        script,
    )
    log.event(
        "fabrication-copper-via-spans/native-export",
        "START",
        kicad_version=kicad_version,
        image=image,
        fixture_sha256=source_sha256,
    )
    log.run("native-export", argv, cwd=root)

    first, repeated = output / "first", output / "repeat"
    first_artifacts = _artifact_hashes(first)
    if first_artifacts != _artifact_hashes(repeated):
        raise ValueError("Native blind/buried via exports were not repeatable")
    d356 = first / "board.d356"
    if d356.read_bytes() != expected_d356.read_bytes():
        raise ValueError("Native IPC-D-356A output changed from the reviewed 10.0.9 fixture")
    d356_sha256 = digest(d356)
    gerbers = tuple(sorted(first.glob("*.gbr")))
    control = _review(gerbers, d356, kicad_version)
    if control.status != "MATCHED" or control.terminal_count != 5:
        raise ValueError(f"Intact via-span control did not match: {control.findings}")

    fault_dir = scratch / "faults"
    fault_dir.mkdir()
    blind_fault = _missing_via_flash(
        gerbers,
        first / "board-F_Cu.gbr",
        fault_dir,
        x="10000000",
        y="-5000000",
        kicad_version=kicad_version,
    )
    buried_fault = _missing_via_flash(
        gerbers,
        first / "board-In2_Cu.gbr",
        fault_dir,
        x="15000000",
        y="-5000000",
        kicad_version=kicad_version,
    )
    _require_missing_span_layer(blind_fault, "F.Cu")
    _require_missing_span_layer(buried_fault, "In2.Cu")
    if digest(d356) != d356_sha256:
        raise ValueError("Via-span Gerber mutations changed the IPC-D-356 reference")
    source_unchanged = digest(source) == source_sha256 == _FIXTURE_SHA256
    if not source_unchanged:
        raise ValueError("Via-span Gerber mutation changed its source board")

    log.event(
        "fabrication-copper-via-spans/review",
        "PASS",
        kicad_version=kicad_version,
        d356_sha256=d356_sha256,
        control=control.status,
        blind_fault=blind_fault.status,
        buried_fault=buried_fault.status,
        source_unchanged=str(source_unchanged).lower(),
    )
    return NativeViaSpanEvidence(
        fixture_sha256=source_sha256,
        d356_sha256=d356_sha256,
        native_artifact_sha256=first_artifacts,
        control=control,
        blind_span_fault=blind_fault,
        buried_span_fault=buried_fault,
        source_unchanged=source_unchanged,
    )


def _artifact_hashes(directory: Path) -> dict[str, str]:
    paths = (*directory.glob("*.gbr"), directory / "board.d356")
    if len(tuple(directory.glob("*.gbr"))) != 4 or not (directory / "board.d356").is_file():
        raise ValueError("Via-span fixture needs four copper Gerbers and one IPC-D-356 file")
    return normalized_fabrication_artifact_hashes(paths)


def _review(gerbers: tuple[Path, ...], d356: Path, kicad_version: str) -> FabricationCopperReview:
    return review_fabrication_copper_connectivity(
        gerbers,
        d356,
        kicad_version=kicad_version,
        coordinate_origin="absolute",
        expected_copper_layer_count=4,
    )


def _missing_via_flash(
    gerbers: tuple[Path, ...],
    source_gerber: Path,
    fault_dir: Path,
    *,
    x: str,
    y: str,
    kicad_version: str,
) -> FabricationCopperReview:
    lines = source_gerber.read_text(encoding="ascii").splitlines(keepends=True)
    matching = [
        line
        for line in lines
        if (match := _VIA_FLASH.fullmatch(line.strip())) is not None
        and match.group("x") == x
        and match.group("y") == y
    ]
    if len(matching) != 1:
        raise ValueError(f"Expected one native via flash at ({x}, {y}), found {len(matching)}")
    mutated = "".join(line for line in lines if line != matching[0])
    fault_gerber = fault_dir / f"missing-{source_gerber.name}"
    fault_gerber.write_text(mutated, encoding="ascii")
    fault_inputs = tuple(fault_gerber if path == source_gerber else path for path in gerbers)
    return _review(fault_inputs, source_gerber.parent / "board.d356", kicad_version)


def _require_missing_span_layer(report: FabricationCopperReview, layer: str) -> None:
    if report.status != "REVIEW" or not any(
        finding.code == "MISSING_TERMINAL_COPPER" and finding.layers == (layer,)
        for finding in report.findings
    ):
        raise ValueError(
            f"Via-span fault did not localize missing {layer} copper: {report.findings}"
        )
