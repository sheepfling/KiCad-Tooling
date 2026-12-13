"""Shared native-lane helpers for the bounded Gerber copper review."""

from __future__ import annotations

import os
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

from .ci_hosted_fabrication_support import normalized_fabrication_artifact_hashes
from .ci_hosted_kicad10_images import KICAD_10_NATIVE_TOOLCHAINS
from .ci_hosted_support import HostedLog
from .hwrepo.contract_coach import pinned_image
from .hwrepo.evidence import digest
from .hwrepo.release_fabrication_copper_models import FabricationCopperReview
from .hwrepo.release_fabrication_copper_review import review_fabrication_copper_connectivity


@dataclass(frozen=True, slots=True)
class NativeFabricationCopperExport:
    """One repeat-checked exact-version native export of a synthetic board."""

    source: Path
    source_sha256: str
    image: str
    output_directory: Path
    artifact_hashes: dict[str, str]
    gerbers: tuple[Path, ...]
    d356: Path


def export_native_copper_fixture(
    root: Path,
    fixture: Path,
    scratch: Path,
    *,
    kicad_version: str,
    image: str,
    log: HostedLog,
    lane: str,
) -> NativeFabricationCopperExport:
    """Export one tooling-owned board twice with an exact pinned KiCad image."""
    if (kicad_version, image) not in KICAD_10_NATIVE_TOOLCHAINS:
        raise ValueError("Native copper review requires a registered exact KiCad 10 image")
    root = root.resolve()
    fixture = fixture.resolve()
    inputs, output = scratch / "input", scratch / "output"
    inputs.mkdir()
    output.mkdir()
    source = inputs / "board.kicad_pcb"
    shutil.copyfile(fixture, source)
    source_sha256 = digest(source)
    pinned = pinned_image(image)
    user: tuple[str, ...] = ()
    if sys.platform != "win32":
        user = ("--user", f"{os.getuid()}:{os.getgid()}")
    script = (
        'actual="$(kicad-cli version)"\n'
        f'test "$actual" = "{kicad_version}"\n'
        "for run in first repeat; do\n"
        '  mkdir -p "/output/${run}"\n'
        "  kicad-cli pcb export gerbers --layers F.Cu,B.Cu --no-protel-ext "
        '--check-zones --output "/output/${run}" "/fixtures/board.kicad_pcb"\n'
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
        f"HOME=/tmp/{lane.replace('/', '-')}",
        "-v",
        f"{inputs}:/fixtures:ro",
        "-v",
        f"{output}:/output:rw",
        "-w",
        "/fixtures",
        "--entrypoint",
        "/bin/sh",
        pinned,
        "-ec",
        script,
    )
    log.event(
        f"{lane}/native-export",
        "START",
        kicad_version=kicad_version,
        image=pinned,
        fixture_sha256=source_sha256,
    )
    log.run("native-export", argv, cwd=root)
    first, repeated = output / "first", output / "repeat"
    artifact_hashes = review_artifact_hashes(first)
    if artifact_hashes != review_artifact_hashes(repeated):
        raise ValueError("Native Gerber and IPC-D-356 outputs were not repeatable")
    gerbers = tuple(sorted(first.glob("*.gbr")))
    d356 = first / "board.d356"
    return NativeFabricationCopperExport(
        source,
        source_sha256,
        pinned,
        first,
        artifact_hashes,
        gerbers,
        d356,
    )


def review_copper_outputs(
    gerbers: tuple[Path, ...], d356: Path, kicad_version: str
) -> FabricationCopperReview:
    """Review one selected native Gerber and IPC-D-356 export set."""
    return review_fabrication_copper_connectivity(
        gerbers,
        d356,
        kicad_version=kicad_version,
        coordinate_origin="absolute",
        expected_copper_layer_count=2,
    )


def review_artifact_hashes(directory: Path) -> dict[str, str]:
    """Hash exactly two copper Gerbers and their IPC-D-356 companion."""
    paths = (*directory.glob("*.gbr"), directory / "board.d356")
    if not (directory / "board.d356").is_file() or len(tuple(directory.glob("*.gbr"))) != 2:
        raise ValueError("Native copper lane needs two Gerbers and one IPC-D-356 file")
    return normalized_fabrication_artifact_hashes(paths)


def replace_gerber(
    gerbers: tuple[Path, ...], original: Path, replacement: Path
) -> tuple[Path, ...]:
    """Substitute one disposable output while preserving all companion paths."""
    return tuple(replacement if path == original else path for path in gerbers)


def require_finding(report: FabricationCopperReview, code: str) -> None:
    """Require a native mutation to produce its expected review finding."""
    if report.status != "REVIEW" or code not in {finding.code for finding in report.findings}:
        raise ValueError(f"Native copper fault did not report {code}: {report.findings}")
