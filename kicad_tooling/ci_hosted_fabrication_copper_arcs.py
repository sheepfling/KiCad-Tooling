"""Run exact KiCad controls for circular Gerber copper strokes."""

from __future__ import annotations

import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

from .ci_hosted_fabrication_copper_support import (
    replace_gerber,
    require_finding,
    review_artifact_hashes,
    review_copper_outputs,
)
from .ci_hosted_fabrication_receipt_models import NativeFabricationCopperArcReceipt
from .ci_hosted_kicad10_images import KICAD_10_NATIVE_TOOLCHAINS
from .ci_hosted_support import HostedLog, tooling_checkout_root
from .hwrepo.contract_coach import pinned_image
from .hwrepo.evidence import digest

_FIXTURE_NAME = "pcb-fabrication-gerber-arc.kicad_pcb"
_FIXTURE_SHA256 = "fc98bb3aabb757967233c517244e496c5749e264fc1734e79ca35539b3853bfc"
_ARC_DRAW = re.compile(r"X[+-]?\d+Y[+-]?\d+I[+-]?\d+J[+-]?\d+D01\*")


def fabrication_copper_arc_fixture_lane(
    root: Path, *, kicad_version: str, image: str, log: HostedLog
) -> Path:
    """Export twice, then remove only the circular stroke from a copied Gerber."""
    root = root.resolve()
    if (kicad_version, image) not in KICAD_10_NATIVE_TOOLCHAINS:
        raise ValueError("Native copper-arc review requires a registered exact KiCad 10 image")

    fixture = tooling_checkout_root() / "kicad_tooling/hwrepo/fixtures" / _FIXTURE_NAME
    if digest(fixture) != _FIXTURE_SHA256:
        raise ValueError("Synthetic copper-arc board changed from its reviewed digest")

    scratch = Path(tempfile.mkdtemp(prefix="fabrication-copper-arcs-", dir=log.directory))
    inputs, output = scratch / "input", scratch / "output"
    inputs.mkdir()
    output.mkdir()
    source = inputs / "board.kicad_pcb"
    shutil.copyfile(fixture, source)
    source_sha256 = digest(source)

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
        "HOME=/tmp/kicad-fabrication-copper-arcs",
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
        "fabrication-copper-arcs/native-export",
        "START",
        kicad_version=kicad_version,
        image=pinned,
        fixture_sha256=source_sha256,
    )
    log.run("native-export", argv, cwd=root)

    first, repeated = output / "first", output / "repeat"
    first_hashes = review_artifact_hashes(first)
    if first_hashes != review_artifact_hashes(repeated):
        raise ValueError("Native Gerber and IPC-D-356 outputs were not repeatable")

    d356 = first / "board.d356"
    gerbers = tuple(sorted(first.glob("*.gbr")))
    control = review_copper_outputs(gerbers, d356, kicad_version)
    if control.status != "MATCHED":
        raise ValueError(f"Native intact copper-arc control did not match: {control.findings}")

    fcu = next((path for path in gerbers if "F_Cu" in path.name), None)
    if fcu is None:
        raise ValueError("Native copper-arc output did not contain F.Cu")
    original = fcu.read_text(encoding="ascii")
    arc_lines = [
        line for line in original.splitlines(keepends=True) if _ARC_DRAW.fullmatch(line.strip())
    ]
    if len(arc_lines) != 1:
        raise ValueError(f"Expected one native circular draw command, found {len(arc_lines)}")

    fault_directory = scratch / "faults"
    fault_directory.mkdir()
    fault_gerber = fault_directory / fcu.name
    fault_gerber.write_text(original.replace(arc_lines[0], "", 1), encoding="ascii")
    arc_removed = review_copper_outputs(
        replace_gerber(gerbers, fcu, fault_gerber), d356, kicad_version
    )
    require_finding(arc_removed, "OPEN_NET_COMPONENTS")

    source_unchanged = digest(source) == source_sha256 == digest(fixture)
    if not source_unchanged:
        raise ValueError("Native copper-arc mutation changed its source board")
    receipt = NativeFabricationCopperArcReceipt(
        schema_version="1",
        status="PASS",
        fixture=_FIXTURE_NAME,
        fixture_sha256=source_sha256,
        kicad_version=kicad_version,
        image=pinned,
        native_artifacts_sha256=first_hashes,
        reference_d356_sha256=digest(d356),
        source_gerber_sha256={path.name: digest(path) for path in gerbers},
        mutated_gerber_sha256=digest(fault_gerber),
        source_unchanged=True,
        repeatable=True,
        control=control,
        arc_removed_fault=arc_removed,
    )
    receipt_path = log.directory / f"fabrication-copper-arcs-{kicad_version}.json"
    receipt_path.write_text(
        json.dumps(receipt.model_dump(mode="json"), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    log.event(
        "fabrication-copper-arcs/review",
        "PASS",
        kicad_version=kicad_version,
        receipt=str(receipt_path),
        fixture_sha256=source_sha256,
    )
    return receipt_path
