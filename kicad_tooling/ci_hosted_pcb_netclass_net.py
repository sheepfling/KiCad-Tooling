"""Pinned native acceptance for explicit net-class assignment names."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from .ci_hosted_support import HostedLog, normalized_netlist_bytes, tooling_checkout_root
from .hwrepo.contract_coach import pinned_image, run_command
from .hwrepo.design_lint_connectivity_snapshot import capture_connectivity_snapshot
from .hwrepo.electrical import selected_config
from .hwrepo.evidence import digest
from .hwrepo.native_report_parsing import read_netlist
from .hwrepo.pcb_netclass_net_review import netclass_net_candidates

_FIXTURE_SHA256 = "7d086f4f838504fa3cefc906f7f9e415240b10d89e95c9063c19780922915f16"


def pcb_netclass_net_native_lane(root: Path, *, project: str, image: str, log: HostedLog) -> None:
    """Export a synthetic schematic twice and compare exact project assignments."""
    root = root.resolve()
    config = selected_config(root, project)
    if config.image != image or config.kicad_version not in {"10.0.0", "10.0.5"}:
        raise ValueError("Net-class fixture requires its reviewed toolchain")
    fixture = (
        tooling_checkout_root()
        / "tests/fixtures/design_lint/serial-peer-connector-reference-native/serial-connector-control.kicad_sch"
    )
    if digest(fixture) != _FIXTURE_SHA256:
        raise ValueError("Net-class schematic fixture differs from its reviewed digest")
    scratch = Path(tempfile.mkdtemp(prefix="netclass-net-", dir=log.directory.resolve()))
    inputs, output = scratch / "input", scratch / "output"
    inputs.mkdir()
    output.mkdir()
    staged = inputs / "fixture.kicad_sch"
    shutil.copyfile(fixture, staged)
    if digest(staged) != _FIXTURE_SHA256:
        raise ValueError("Net-class schematic changed during staging")
    user = ("--user", f"{os.getuid()}:{os.getgid()}") if sys.platform != "win32" else ()
    script = (
        'mkdir -p "$HOME"\n'
        f'test "$(kicad-cli version)" = "{config.kicad_version}"\n'
        "for run in first repeat; do\n"
        "  kicad-cli sch export netlist --format kicadxml "
        '--output "/output/${run}.xml" /fixtures/fixture.kicad_sch\n'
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
        "HOME=/tmp/kicad-netclass-net",
        "-v",
        f"{inputs}:/fixtures:ro",
        "-v",
        f"{output}:/output:rw",
        "-w",
        "/fixtures",
        "--entrypoint",
        "/bin/sh",
        pinned_image(image),
        "-ec",
        script,
    )
    log.event("netclass-net/native-export", "START", project=project, image=image)
    command = run_command(root, argv, timeout=600)
    (scratch / "native.command.json").write_text(
        command.model_dump_json(indent=2), encoding="utf-8"
    )
    if command.returncode != 0 or command.error is not None:
        raise ValueError(f"Net-class native export failed: {command.stderr or command.error}")
    if digest(fixture) != _FIXTURE_SHA256 or digest(staged) != _FIXTURE_SHA256:
        raise ValueError("Net-class schematic changed during export")
    observations = tuple(read_netlist(output / f"{run}.xml") for run in ("first", "repeat"))
    normalized = tuple(
        hashlib.sha256(normalized_netlist_bytes(item)).hexdigest() for item in observations
    )
    if normalized[0] != normalized[1]:
        raise ValueError("Net-class native exports are not repeatable")
    observed = observations[0]
    if "GND_A" not in observed.nets or not observed.components:
        raise ValueError("Net-class native export omitted expected control net")
    project_file = scratch / "fixture.kicad_pro"
    fixture_config = config.model_copy(update={"project": project_file.name})
    schematic = project_file.with_suffix(".kicad_sch")
    shutil.copyfile(staged, schematic)
    for case, assigned, expected in (("control", "/GND_A", 0), ("fault", "OLD_NET", 1)):
        project_file.write_text(
            json.dumps({"net_settings": {"netclass_assignments": {assigned: ["Default"]}}}),
            encoding="utf-8",
        )
        source_hashes = {path.name: digest(path) for path in (project_file, schematic)}
        snapshot = capture_connectivity_snapshot(
            project,
            observed,
            source_hashes,
            digest(output / "first.xml"),
            config.kicad_version,
            image,
        )
        candidates = netclass_net_candidates(
            scratch, fixture_config, source_hashes, observed, snapshot
        )
        if snapshot.coverage != "COMPLETE" or len(candidates) != expected:
            raise ValueError(
                f"Net-class {case}: expected {expected} findings, got {len(candidates)}"
            )
        log.event(
            f"netclass-net/{case}",
            "PASS",
            project=project,
            image=image,
            kicad_version=config.kicad_version,
            source_sha256=digest(project_file),
            schematic_sha256=digest(schematic),
            normalized_netlist_sha256=normalized[0],
            repeat_normalized_netlist_sha256=normalized[1],
            finding_count=len(candidates),
            command_receipt=(scratch / "native.command.json").relative_to(root).as_posix(),
        )
