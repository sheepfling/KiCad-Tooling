"""Digest-pinned native acceptance for generic Ethernet connector review."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from .ci_hosted_ethernet_generic_connector_cases import (
    ETHERNET_GENERIC_CONNECTOR_SOURCE_HASHES,
    ethernet_generic_connector_fixture_sources,
)
from .ci_hosted_support import HostedLog
from .hwrepo.contract_coach import pinned_image, run_command
from .hwrepo.contract_coach_models import ContractCoachReport
from .hwrepo.design_lint import evaluate
from .hwrepo.design_lint_policy_models import DesignLintPolicy
from .hwrepo.evidence import digest
from .hwrepo.native_report_parsing import read_netlist

RULE_ID = "bus.ethernet_generic_connector_pair_review"


def ethernet_generic_connector_fixture_lane(
    root: Path,
    *,
    version: str,
    image: str,
    log: HostedLog,
) -> None:
    """Export both synthetic schematics twice with one exact KiCad image."""
    if version not in {"10.0.0", "10.0.5"}:
        raise ValueError("Ethernet generic-connector fixtures require KiCad 10.0.0 or 10.0.5")
    image_digest = pinned_image(image)
    sources = ethernet_generic_connector_fixture_sources()
    source_hashes = {case: digest(path) for case, path in sources.items()}
    if source_hashes != ETHERNET_GENERIC_CONNECTOR_SOURCE_HASHES:
        raise ValueError("Synthetic Ethernet generic-connector fixture source hash changed")

    scratch = Path(
        tempfile.mkdtemp(
            prefix=f"ethernet-generic-connector-{version}-",
            dir=log.directory.resolve(),
        )
    )
    inputs = scratch / "input"
    output = scratch / "output"
    inputs.mkdir()
    output.mkdir()
    for case, source in sources.items():
        shutil.copyfile(source, inputs / f"{case}.kicad_sch")
        if digest(inputs / f"{case}.kicad_sch") != source_hashes[case]:
            raise ValueError(f"Synthetic {case} fixture changed while preparing native input")

    user: tuple[str, ...] = ()
    if sys.platform != "win32":
        user = ("--user", f"{os.getuid()}:{os.getgid()}")
    commands = [
        'mkdir -p "$HOME"\n',
        'actual="$(kicad-cli version)"\n',
        f'printf "kicad_version=%s\\n" "$actual"\ntest "$actual" = "{version}"\n',
    ]
    for case in sources:
        commands.append(
            "for run in first repeat; do kicad-cli sch export netlist --format kicadxml "
            f'--output "/output/{case}.${{run}}.netlist.xml" '
            f'"/fixtures/{case}.kicad_sch"; done\n'
        )
    command = run_command(
        root.resolve(),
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
            "HOME=/tmp/kicad-ethernet-generic-fixtures",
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
            f"Native Ethernet generic-connector fixture failed: {command.stderr or command.error}"
        )

    for case in sources:
        normalized_hashes: list[str] = []
        raw_hashes: list[str] = []
        signatures: list[tuple[tuple[str, tuple[tuple[str, tuple[str, ...]], ...]], ...]] = []
        for run in ("first", "repeat"):
            netlist_path = output / f"{case}.{run}.netlist.xml"
            if not netlist_path.is_file():
                raise ValueError(f"Native Ethernet lane omitted {netlist_path.name}")
            raw_hashes.append(digest(netlist_path))
            observed = read_netlist(netlist_path)
            normalized = json.dumps(
                observed.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
            ).encode("utf-8")
            normalized_hashes.append(hashlib.sha256(normalized).hexdigest())
            coach = ContractCoachReport(
                status="READY_FOR_REVIEW",
                project_id=f"synthetic-ethernet-generic-connector-{case}",
                observed=observed,
                netlist_sha256=raw_hashes[-1],
            )
            report = evaluate(coach.project_id, coach, DesignLintPolicy())
            findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
            signatures.append(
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
            raise ValueError(f"Native {case} Ethernet netlists differ after normalization")
        if signatures[0] != signatures[1]:
            raise ValueError(f"Native {case} Ethernet findings differ on repeat export")
        expected_count = 1 if case == "fault" else 0
        if len(signatures[0]) != expected_count:
            raise ValueError(
                f"Native {case} expected {expected_count} Ethernet review(s), got {len(signatures[0])}"
            )
        if case == "fault" and signatures[0][0][0] != (
            "J1: generic pins match Ethernet TX pair nets"
        ):
            raise ValueError("Native Ethernet finding omitted the exact endpoint pair")
        log.event(
            f"ethernet-generic-connector-fixture/{case}",
            "PASS",
            kicad_version=version,
            image=image_digest,
            source_sha256=source_hashes[case],
            netlist_sha256=raw_hashes[0],
            repeat_netlist_sha256=raw_hashes[1],
            normalized_netlist_sha256=normalized_hashes[0],
            repeat_normalized_netlist_sha256=normalized_hashes[1],
            finding_count=expected_count,
        )
