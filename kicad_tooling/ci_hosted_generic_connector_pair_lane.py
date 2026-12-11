"""Shared digest-pinned native lane for two-wire connector review fixtures."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import tempfile
from collections.abc import Mapping
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from .ci_hosted_support import HostedLog
from .hwrepo.contract_coach import pinned_image, run_command
from .hwrepo.contract_coach_models import ContractCoachReport
from .hwrepo.design_lint import evaluate
from .hwrepo.electrical import selected_config
from .hwrepo.evidence import digest
from .hwrepo.models import DesignLintPolicy
from .hwrepo.native_report_parsing import read_netlist

_SUPPORTED_VERSIONS = frozenset({"10.0.0", "10.0.5"})
_FIXTURE_CASES = frozenset({"fault", "control"})
GENERIC_CONNECTOR_PAIR_TOOLCHAINS = (
    (
        "controller",
        "10.0.0",
        (
            "ghcr.io/kicad/kicad:10.0.0@sha256:"
            "9549d3a08e0822f9434a9eda0782c812451ab4a733c73535f9e8beed42039bc3"
        ),
    ),
    (
        "raspberry-pi-status-led",
        "10.0.5",
        (
            "ghcr.io/kicad/kicad:10.0.5@sha256:"
            "fdcfa0e8d41f640d16edfb28e027fe8862ab31af9e45dcacbc662cec5c916e4c"
        ),
    ),
)


def generic_connector_pair_fixture_lane(
    root: Path,
    *,
    protocol: Literal["i2c", "i3c"],
    project: str,
    image: str,
    log: HostedLog,
    rule_id: str,
    fixture_sources: Mapping[str, Path],
    expected_source_hashes: Mapping[str, str],
    expected_fault_subject: str,
) -> None:
    """Export each synthetic fault/control schematic twice with its exact KiCad image."""
    root = root.resolve()
    config = selected_config(root, project)
    if config.image != image or config.kicad_version not in _SUPPORTED_VERSIONS:
        raise ValueError("Two-wire connector fixtures require their exact KiCad 10 image")
    if (
        frozenset(fixture_sources) != _FIXTURE_CASES
        or frozenset(expected_source_hashes) != _FIXTURE_CASES
    ):
        raise ValueError("Two-wire connector lane requires exactly fault and control sources")

    image_digest = pinned_image(config.image)
    source_hashes = {case: digest(path) for case, path in fixture_sources.items()}
    if source_hashes != expected_source_hashes:
        raise ValueError(f"Synthetic {protocol.upper()} connector fixture source hash changed")

    scratch = Path(
        tempfile.mkdtemp(
            prefix=f"{protocol}-generic-connector-{project}-",
            dir=log.directory.resolve(),
        )
    )
    inputs = scratch / "input"
    output = scratch / "output"
    inputs.mkdir()
    output.mkdir()
    for case, source in fixture_sources.items():
        target = inputs / f"{case}.kicad_sch"
        shutil.copyfile(source, target)
        if digest(target) != source_hashes[case]:
            raise ValueError(f"Synthetic {case} fixture changed while preparing native input")

    user: tuple[str, ...] = ()
    if sys.platform != "win32":
        user = ("--user", f"{os.getuid()}:{os.getgid()}")
    commands = [
        'mkdir -p "$HOME"\n',
        'actual="$(kicad-cli version)"\n',
        f'printf "kicad_version=%s\\n" "$actual"\ntest "$actual" = "{config.kicad_version}"\n',
    ]
    for case in ("fault", "control"):
        commands.append(
            "for run in first repeat; do kicad-cli sch export netlist --format kicadxml "
            f'--output "/output/{case}.${{run}}.netlist.xml" '
            f'"/fixtures/{case}.kicad_sch"; done\n'
        )
    command = run_command(
        root,
        (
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
            f"HOME=/tmp/kicad-{protocol}-generic-fixtures",
            "-v",
            f"{inputs}:/fixtures:ro",
            "-v",
            f"{output}:/output:rw",
            "-w",
            "/fixtures",
            "--entrypoint",
            "/bin/sh",
            image_digest,
            "-ec",
            "".join(commands),
        ),
        timeout=600,
    )
    if command.returncode != 0 or command.error is not None:
        raise ValueError(
            f"Native {protocol.upper()} generic connector fixture failed: "
            f"{command.stderr or command.error}"
        )

    for case in ("fault", "control"):
        normalized_hashes: list[str] = []
        raw_hashes: list[str] = []
        finding_signatures: list[
            tuple[tuple[str, tuple[tuple[str, tuple[str, ...]], ...]], ...]
        ] = []
        for run in ("first", "repeat"):
            netlist_path = output / f"{case}.{run}.netlist.xml"
            if not netlist_path.is_file():
                raise ValueError(f"Native {protocol.upper()} lane omitted {netlist_path.name}")
            raw_hashes.append(digest(netlist_path))
            observed = read_netlist(netlist_path)
            serialized = BaseModel.model_dump(observed, mode="json")
            normalized = json.dumps(serialized, sort_keys=True, separators=(",", ":")).encode(
                "utf-8"
            )
            normalized_hashes.append(hashlib.sha256(normalized).hexdigest())
            coach = ContractCoachReport(
                status="READY_FOR_REVIEW",
                project_id=f"synthetic-{protocol}-generic-connector-{case}",
                observed=observed,
                netlist_sha256=raw_hashes[-1],
            )
            report = evaluate(coach.project_id, coach, DesignLintPolicy())
            findings = tuple(item for item in report.findings if item.rule_id == rule_id)
            finding_signatures.append(
                tuple(
                    (
                        item.subject,
                        tuple(
                            sorted((key, tuple(values)) for key, values in item.evidence.items())
                        ),
                    )
                    for item in findings
                )
            )
        if normalized_hashes[0] != normalized_hashes[1]:
            raise ValueError(
                f"Native {case} {protocol.upper()} netlists differ after normalization"
            )
        if finding_signatures[0] != finding_signatures[1]:
            raise ValueError(f"Native {case} {protocol.upper()} findings differ on repeat export")
        expected_count = 1 if case == "fault" else 0
        if len(finding_signatures[0]) != expected_count:
            raise ValueError(
                f"Native {case} expected {expected_count} generic {protocol.upper()} review(s), "
                f"got {len(finding_signatures[0])}"
            )
        if case == "fault" and finding_signatures[0][0][0] != expected_fault_subject:
            raise ValueError(f"Native {protocol.upper()} finding omitted the exact endpoint pair")
        log.event(
            f"{protocol}-generic-connector-fixture/{case}",
            "PASS",
            project=project,
            kicad_version=config.kicad_version,
            image=image_digest,
            source_sha256=source_hashes[case],
            netlist_sha256=raw_hashes[0],
            repeat_netlist_sha256=raw_hashes[1],
            normalized_netlist_sha256=normalized_hashes[0],
            repeat_normalized_netlist_sha256=normalized_hashes[1],
            finding_count=expected_count,
            finding_subjects="; ".join(item[0] for item in finding_signatures[0]),
        )
