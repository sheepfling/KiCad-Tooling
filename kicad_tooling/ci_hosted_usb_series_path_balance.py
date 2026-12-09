"""Digest-pinned native fixture lane for USB series-path symmetry review."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from .ci_hosted_support import HostedLog
from .hwrepo.contract_coach import pinned_image, run_command
from .hwrepo.contract_coach_models import ContractCoachReport
from .hwrepo.contracts import write_model
from .hwrepo.design_lint import evaluate
from .hwrepo.design_lint_report_models import DesignLintReport
from .hwrepo.electrical import selected_config
from .hwrepo.evidence import digest
from .hwrepo.models import DesignLintPolicy
from .hwrepo.native_report_parsing import read_netlist

_RULE_ID = "bus.usb_data_pair_series_path_asymmetry"
_CASES = {
    "one-sided-series-fault": (
        "tests/fixtures/design_lint/usb-series-path-asymmetry-native/"
        "one-sided-series-path-fault.kicad_sch"
    ),
    "two-sided-series-control": (
        "tests/fixtures/design_lint/usb-data-path-native/external-phy-series-control.kicad_sch"
    ),
}
_SUPPORTED_VERSIONS = {"10.0.0", "10.0.5"}


def usb_series_path_balance_fixture_lane(
    root: Path,
    *,
    project: str,
    image: str,
    log: HostedLog,
) -> None:
    """Export each synthetic schematic twice and evaluate its source-hashed netlist."""
    root = root.resolve()
    config = selected_config(root, project)
    if config.image != image or config.kicad_version not in _SUPPORTED_VERSIONS:
        raise ValueError(f"{project}: unsupported USB series-path toolchain selection")
    pinned = pinned_image(config.image)
    fixture_root = Path(__file__).resolve().parents[1]
    source_paths = {name: fixture_root / relative for name, relative in _CASES.items()}
    source_hashes = {name: digest(path) for name, path in source_paths.items()}
    scratch = Path(
        tempfile.mkdtemp(prefix=f"usb-series-path-{project}-", dir=log.directory.resolve())
    )
    inputs = scratch / "input"
    output = scratch / "output"
    inputs.mkdir()
    output.mkdir()
    for name, source in source_paths.items():
        copied = inputs / f"{name}.kicad_sch"
        shutil.copyfile(source, copied)
        if digest(copied) != source_hashes[name]:
            raise ValueError(f"Synthetic {name} source changed while preparing native input")

    user: tuple[str, ...] = ()
    if sys.platform != "win32":
        user = ("--user", f"{os.getuid()}:{os.getgid()}")
    commands = [
        'mkdir -p "$HOME"',
        'actual="$(kicad-cli version)"',
        f'test "$actual" = "{config.kicad_version}"',
    ]
    for name in _CASES:
        commands.append(
            f"for run in first repeat; do kicad-cli sch export netlist --format kicadxml "
            f'--output "/output/{name}.${{run}}.netlist.xml" '
            f'"/fixtures/{name}.kicad_sch"; done'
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
        "HOME=/tmp/kicad-usb-series-path",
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
        "\n".join(commands),
    )
    log.event(
        "usb-series-path/native-export",
        "START",
        project=project,
        kicad_version=config.kicad_version,
        image=pinned,
    )
    command = run_command(root, argv, timeout=600)
    write_model(scratch / "native.command.json", command)
    if command.returncode != 0 or command.error is not None:
        log.event(
            "usb-series-path/native-export",
            "FAIL",
            project=project,
            kicad_version=config.kicad_version,
            image=pinned,
            error=command.stderr or command.error or f"exit {command.returncode}",
        )
        raise ValueError(f"Native USB series-path export failed: {command.stderr or command.error}")
    log.event(
        "usb-series-path/native-export",
        "PASS",
        project=project,
        kicad_version=config.kicad_version,
        image=pinned,
        source_hashes=json.dumps(source_hashes, sort_keys=True),
        command_receipt=(scratch / "native.command.json").relative_to(root).as_posix(),
    )

    normalized_hashes: dict[str, str] = {}
    raw_hashes: dict[str, str] = {}
    finding_summaries: dict[str, str] = {}
    for name in _CASES:
        reports: list[DesignLintReport] = []
        case_hashes: list[str] = []
        for run in ("first", "repeat"):
            netlist_path = output / f"{name}.{run}.netlist.xml"
            if not netlist_path.is_file():
                raise ValueError(f"Native USB series-path export omitted {netlist_path.name}")
            raw_hashes[f"{name}:{run}"] = digest(netlist_path)
            observed = read_netlist(netlist_path)
            normalized = json.dumps(
                observed.model_dump(mode="json"),
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
            ).encode("utf-8")
            case_hashes.append(hashlib.sha256(normalized).hexdigest())
            coach = ContractCoachReport(
                status="READY_FOR_REVIEW",
                project_id=f"synthetic-usb-series-path-{name}",
                observed=observed,
                netlist_sha256=digest(netlist_path),
            )
            reports.append(evaluate(coach.project_id, coach, DesignLintPolicy()))
            coverage = reports[-1].usb_peer_reference_coverage
            if coverage is None or coverage.netlist_sha256 != digest(netlist_path):
                raise ValueError(f"Native {name} report is not bound to its XML netlist")
        if case_hashes[0] != case_hashes[1] or reports[0].findings != reports[1].findings:
            raise ValueError(f"Native USB series-path case {name} is not repeatable")
        normalized_hashes[name] = case_hashes[0]
        findings = tuple(item for item in reports[0].findings if item.rule_id == _RULE_ID)
        expected_count = 1 if name == "one-sided-series-fault" else 0
        if len(findings) != expected_count:
            raise ValueError(
                f"Native USB series-path case {name}: expected {expected_count} "
                f"{_RULE_ID} finding(s), observed {len(findings)}"
            )
        finding_summaries[name] = (
            "none"
            if not findings
            else json.dumps(
                {
                    "subject": findings[0].subject,
                    "evidence": {key: value for key, value in findings[0].evidence.items()},
                },
                sort_keys=True,
            )
        )
    log.event(
        "usb-series-path/fault-control",
        "PASS",
        project=project,
        source_hashes=json.dumps(source_hashes, sort_keys=True),
        netlist_hashes=json.dumps(raw_hashes, sort_keys=True),
        normalized_hashes=json.dumps(normalized_hashes, sort_keys=True),
        findings=json.dumps(finding_summaries, sort_keys=True),
    )
