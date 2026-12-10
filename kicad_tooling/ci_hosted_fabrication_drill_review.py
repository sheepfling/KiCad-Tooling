"""Run exact KiCad IPC-D-356 plated and non-plated drill review fixtures."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
from decimal import Decimal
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
        "tests/fixtures/fabrication-drill-review/board-with-npth.kicad_pcb"
    )
    if digest(fixture) != "0a2f24ed698c3078d42abbf28c3d7003eb532ad58fd890d5483e8697bc3ab2a9":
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
    pth_first = _drill_file(first, "Plated", "PTH")
    npth_first = _drill_file(first, "NonPlated", "NPTH")
    _drill_file(repeated, "Plated", "PTH")
    _drill_file(repeated, "NonPlated", "NPTH")
    repeatable = _normalized_artifact_hashes(first) == _normalized_artifact_hashes(repeated)
    if not repeatable:
        raise ValueError("Native D356 and Excellon outputs were not repeatable")

    d356 = first / "board.d356"
    control = review_plated_drill_locations(
        d356,
        (pth_first, npth_first),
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
    plated_fault = review_plated_drill_locations(
        d356,
        (fault_drill, npth_first),
        kicad_version=kicad_version,
        coordinate_origin="absolute",
    )
    if tuple(finding.code for finding in plated_fault.findings) != ("MISSING_PLATED_DRILL",):
        raise ValueError(
            f"Native omitted plated-drill fault was not localized: {plated_fault.findings}"
        )
    fault_npth = fault_directory / npth_first.name
    original_npth = npth_first.read_text(encoding="ascii")
    mutated_npth = original_npth.replace("X30.0Y-20.0\n", "")
    if mutated_npth == original_npth:
        raise ValueError("Native NPTH fixture no longer contains the expected mechanical hole")
    fault_npth.write_text(mutated_npth, encoding="ascii")
    unplated_fault = review_plated_drill_locations(
        d356,
        (pth_first, fault_npth),
        kicad_version=kicad_version,
        coordinate_origin="absolute",
    )
    if tuple(finding.code for finding in unplated_fault.findings) != ("MISSING_UNPLATED_DRILL",):
        raise ValueError(
            f"Native omitted non-plated-drill fault was not localized: {unplated_fault.findings}"
        )

    unexpected_pth = fault_directory / f"unexpected-{pth_first.name}"
    unexpected_pth_text = original.replace("M30\n", "X20.0Y20.0\nM30\n", 1)
    if unexpected_pth_text == original:
        raise ValueError("Native plated drill fixture has no supported M30 terminator")
    unexpected_pth.write_text(unexpected_pth_text, encoding="ascii")
    unexpected_plated_fault = review_plated_drill_locations(
        d356,
        (unexpected_pth, npth_first),
        kicad_version=kicad_version,
        coordinate_origin="absolute",
    )
    if tuple(finding.code for finding in unexpected_plated_fault.findings) != (
        "UNEXPECTED_PLATED_DRILL",
    ):
        raise ValueError(
            "Native unexpected plated-drill fault was not localized: "
            f"{unexpected_plated_fault.findings}"
        )

    unexpected_npth = fault_directory / f"unexpected-{npth_first.name}"
    unexpected_npth_text = original_npth.replace("M30\n", "X40.0Y40.0\nM30\n", 1)
    if unexpected_npth_text == original_npth:
        raise ValueError("Native NPTH drill fixture has no supported M30 terminator")
    unexpected_npth.write_text(unexpected_npth_text, encoding="ascii")
    unexpected_unplated_fault = review_plated_drill_locations(
        d356,
        (pth_first, unexpected_npth),
        kicad_version=kicad_version,
        coordinate_origin="absolute",
    )
    if tuple(finding.code for finding in unexpected_unplated_fault.findings) != (
        "UNEXPECTED_UNPLATED_DRILL",
    ):
        raise ValueError(
            "Native unexpected non-plated-drill fault was not localized: "
            f"{unexpected_unplated_fault.findings}"
        )

    wrong_size_pth = fault_directory / f"wrong-size-{pth_first.name}"
    wrong_size_pth.write_text(_replace_first_tool_diameter(original, "0.600"), encoding="ascii")
    plated_size_fault = review_plated_drill_locations(
        d356,
        (wrong_size_pth, npth_first),
        kicad_version=kicad_version,
        coordinate_origin="absolute",
    )
    if tuple(finding.code for finding in plated_size_fault.findings) != ("DRILL_SIZE_MISMATCH",):
        raise ValueError(
            f"Native plated drill-size fault was not localized: {plated_size_fault.findings}"
        )

    wrong_size_npth = fault_directory / f"wrong-size-{npth_first.name}"
    wrong_size_npth.write_text(
        _replace_first_tool_diameter(original_npth, "0.800"), encoding="ascii"
    )
    unplated_size_fault = review_plated_drill_locations(
        d356,
        (pth_first, wrong_size_npth),
        kicad_version=kicad_version,
        coordinate_origin="absolute",
    )
    if tuple(finding.code for finding in unplated_size_fault.findings) != ("DRILL_SIZE_MISMATCH",):
        raise ValueError(
            f"Native NPTH drill-size fault was not localized: {unplated_size_fault.findings}"
        )

    mirrored_pth = fault_directory / f"mirrored-{pth_first.name}"
    mirrored_npth = fault_directory / f"mirrored-{npth_first.name}"
    mirrored_pth.write_text(_mirror_excellon_x(original), encoding="ascii")
    mirrored_npth.write_text(_mirror_excellon_x(original_npth), encoding="ascii")
    mirrored_fault = review_plated_drill_locations(
        d356,
        (mirrored_pth, mirrored_npth),
        kicad_version=kicad_version,
        coordinate_origin="absolute",
    )
    if tuple(finding.code for finding in mirrored_fault.findings) != (
        "MISSING_PLATED_DRILL",
        "UNEXPECTED_PLATED_DRILL",
        "MISSING_UNPLATED_DRILL",
        "UNEXPECTED_UNPLATED_DRILL",
    ):
        raise ValueError(
            f"Native mirrored drill fault was not localized: {mirrored_fault.findings}"
        )

    report: dict[str, Any] = {
        "schema_version": "4",
        "status": "PASS",
        "fixture": "fabrication-drill-review-board-with-npth",
        "kicad_version": kicad_version,
        "image": pinned,
        "fixture_sha256": digest(inputs / "board.kicad_pcb"),
        "native_artifacts_sha256": _normalized_artifact_hashes(first),
        "repeatable": repeatable,
        "control": control.model_dump(mode="json"),
        "plated_fault": plated_fault.model_dump(mode="json"),
        "unplated_fault": unplated_fault.model_dump(mode="json"),
        "unexpected_plated_fault": unexpected_plated_fault.model_dump(mode="json"),
        "unexpected_unplated_fault": unexpected_unplated_fault.model_dump(mode="json"),
        "plated_size_fault": plated_size_fault.model_dump(mode="json"),
        "unplated_size_fault": unplated_size_fault.model_dump(mode="json"),
        "mirrored_fault": mirrored_fault.model_dump(mode="json"),
    }
    receipt = log.directory / "fabrication-drill-review.json"
    receipt.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    log.event(
        "fabrication-drill-review/compare",
        "PASS",
        kicad_version=kicad_version,
        control=control.status,
        plated_fault=plated_fault.findings[0].code,
        unplated_fault=unplated_fault.findings[0].code,
        unexpected_plated_fault=unexpected_plated_fault.findings[0].code,
        unexpected_unplated_fault=unexpected_unplated_fault.findings[0].code,
        plated_size_fault=plated_size_fault.findings[0].code,
        unplated_size_fault=unplated_size_fault.findings[0].code,
        mirrored_fault=",".join(finding.code for finding in mirrored_fault.findings),
        repeatable=str(repeatable).lower(),
        receipt=receipt.relative_to(root).as_posix(),
    )
    return receipt


def _validate_toolchain(kicad_version: str, image: str) -> None:
    if (kicad_version, image) not in KICAD_10_NATIVE_TOOLCHAINS:
        raise ValueError("Native fabrication review requires a registered exact KiCad 10 image")


def _drill_file(directory: Path, plating: str, hole_type: str) -> Path:
    matches: list[Path] = []
    for path in directory.glob("*.drl"):
        if any(
            f",{plating}," in line and line.rstrip().endswith(f",{hole_type}")
            for line in path.read_text(encoding="ascii").splitlines()
        ):
            matches.append(path)
    if len(matches) != 1:
        raise ValueError(f"Expected one {plating} {hole_type} output, found {len(matches)}")
    return matches[0]


def _replace_first_tool_diameter(contents: str, diameter: str) -> str:
    lines = contents.splitlines()
    for index, line in enumerate(lines):
        match = re.fullmatch(r"T(?P<tool>\d+)C\d+(?:\.\d+)?", line)
        if match is None:
            continue
        lines[index] = f"T{match.group('tool')}C{diameter}"
        return "\n".join(lines) + "\n"
    raise ValueError("Native drill output has no supported Excellon tool definition")


def _mirror_excellon_x(contents: str) -> str:
    lines = contents.splitlines()
    changed = False
    for index, line in enumerate(lines):
        match = re.fullmatch(
            r"X(?P<sign>[+-]?)(?P<x>\d+(?:\.\d*)?)Y(?P<y>[+-]?\d+(?:\.\d*)?)",
            line,
        )
        if match is None or Decimal(match.group("x")) == 0:
            continue
        sign = "" if match.group("sign") == "-" else "-"
        lines[index] = f"X{sign}{match.group('x')}Y{match.group('y')}"
        changed = True
    if not changed:
        raise ValueError("Native drill output had no nonzero X coordinates to mirror")
    return "\n".join(lines) + "\n"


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
