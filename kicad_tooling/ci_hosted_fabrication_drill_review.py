"""Run exact KiCad IPC-D-356 and plated-drill review acceptance fixtures."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

from .ci_hosted_kicad10_images import KICAD_10_NATIVE_TOOLCHAINS
from .ci_hosted_support import HostedLog, tooling_checkout_root
from .hwrepo.contract_coach import pinned_image
from .hwrepo.evidence import digest
from .hwrepo.release_fabrication_drill_review import review_plated_drill_locations


def fabrication_drill_review_fixture_lane(
    root: Path, *, kicad_version: str, image: str, log: HostedLog
) -> Path:
    """Regenerate native controls, then omit one drill hit from an output copy."""
    root = root.resolve()
    _validate_toolchain(kicad_version, image)
    fixture = tooling_checkout_root() / (
        "kicad_tooling/hwrepo/fixtures/pcb-return-stitched-planes.kicad_pcb"
    )
    if digest(fixture) != "b744f3760dd38bc4061f1df1c4540e888006ed4ff720f279a9118ee609e9ecc9":
        raise ValueError("Synthetic fabrication board changed from its reviewed digest")
    scratch = Path(tempfile.mkdtemp(prefix="fabrication-drill-review-", dir=log.directory))
    inputs = scratch / "input"
    inputs.mkdir()
    shutil.copyfile(fixture, inputs / "board.kicad_pcb")
    output = scratch / "output"
    output.mkdir()
    user: tuple[str, ...] = ()
    if sys.platform != "win32":
        user = ("--user", f"{os.getuid()}:{os.getgid()}")
    script = (
        'actual="$(kicad-cli version)"\n'
        f'test "$actual" = "{kicad_version}"\n'
        "for run in first repeat; do\n"
        '  mkdir -p "/output/${run}"\n'
        '  kicad-cli pcb export ipcd356 --output "/output/${run}/board.d356" '
        '"/fixtures/board.kicad_pcb"\n'
        "  kicad-cli pcb export drill --format excellon --excellon-separate-th "
        '--drill-origin absolute --excellon-units mm --output "/output/${run}" '
        '"/fixtures/board.kicad_pcb"\n'
        "done\n"
    )
    pinned = pinned_image(image)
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
        "HOME=/tmp/kicad-fabrication-drill-review",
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
        "fabrication-drill-review/native-export",
        "START",
        kicad_version=kicad_version,
        image=pinned,
        fixture_sha256=digest(inputs / "board.kicad_pcb"),
    )
    log.run("native-export", argv, cwd=root)
    first = output / "first"
    repeated = output / "repeat"
    pth_first = _plated_drill_file(first)
    _plated_drill_file(repeated)
    repeatable = _normalized_artifact_hashes(first) == _normalized_artifact_hashes(repeated)
    if not repeatable:
        raise ValueError("Native D356 and Excellon outputs were not repeatable")

    d356 = first / "board.d356"
    control = review_plated_drill_locations(
        d356,
        tuple(first.glob("*.drl")),
        kicad_version=kicad_version,
        coordinate_origin="absolute",
    )
    if control.status != "MATCHED":
        raise ValueError(f"Native intact control did not match: {control.findings}")
    fault_directory = scratch / "fault"
    fault_directory.mkdir()
    fault_drill = fault_directory / pth_first.name
    original = pth_first.read_text(encoding="ascii")
    mutated = original.replace("X10.0Y-5.0\n", "")
    if mutated == original:
        raise ValueError("Native plated drill fixture no longer contains the expected via hit")
    fault_drill.write_text(mutated, encoding="ascii")
    fault = review_plated_drill_locations(
        d356,
        (fault_drill,),
        kicad_version=kicad_version,
        coordinate_origin="absolute",
    )
    if tuple(finding.code for finding in fault.findings) != ("MISSING_PLATED_DRILL",):
        raise ValueError(f"Native omitted-drill fault was not localized: {fault.findings}")

    report: dict[str, Any] = {
        "schema_version": "1",
        "status": "PASS",
        "fixture": "pcb-return-stitched-planes",
        "kicad_version": kicad_version,
        "image": pinned,
        "fixture_sha256": digest(inputs / "board.kicad_pcb"),
        "native_artifacts_sha256": _normalized_artifact_hashes(first),
        "repeatable": repeatable,
        "control": control.model_dump(mode="json"),
        "fault": fault.model_dump(mode="json"),
    }
    receipt = log.directory / "fabrication-drill-review.json"
    receipt.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    log.event(
        "fabrication-drill-review/compare",
        "PASS",
        kicad_version=kicad_version,
        control=control.status,
        fault=fault.findings[0].code,
        repeatable=str(repeatable).lower(),
        receipt=receipt.relative_to(root).as_posix(),
    )
    return receipt


def _validate_toolchain(kicad_version: str, image: str) -> None:
    if (kicad_version, image) not in KICAD_10_NATIVE_TOOLCHAINS:
        raise ValueError("Native fabrication review requires a registered exact KiCad 10 image")


def _plated_drill_file(directory: Path) -> Path:
    matches: list[Path] = []
    for path in directory.glob("*.drl"):
        if any(
            ",Plated," in line and line.rstrip().endswith(",PTH")
            for line in path.read_text(encoding="ascii").splitlines()
        ):
            matches.append(path)
    if len(matches) != 1:
        raise ValueError(f"Expected one plated PTH output, found {len(matches)}")
    return matches[0]


def _normalized_artifact_hashes(directory: Path) -> dict[str, str]:
    hashes: dict[str, str] = {}
    for path in sorted(directory.iterdir()):
        if not path.is_file():
            continue
        content = path.read_bytes()
        if path.suffix == ".drl":
            content = b"\n".join(
                line
                for line in content.splitlines()
                if b"CreationDate" not in line and b"date=" not in line and b" date " not in line
            )
        hashes[path.name] = hashlib.sha256(content).hexdigest()
    return hashes
