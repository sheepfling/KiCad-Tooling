"""Exact-version native fixtures for NC-named component pin assignments."""

from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

from .ci_hosted_support import HostedLog, tooling_checkout_root
from .hwrepo.contract_coach import pinned_image, run_command
from .hwrepo.contract_coach_models import ContractCoachReport
from .hwrepo.contracts import read_kicad_erc_report, write_model
from .hwrepo.design_lint import evaluate
from .hwrepo.electrical import selected_config
from .hwrepo.evidence import digest
from .hwrepo.models import DesignLintPolicy, DesignLintRuleOverride
from .hwrepo.native_report_parsing import read_netlist

RULE_ID = "component.nc_named_pin_assigned"
_SUPPORTED_VERSIONS = frozenset({"10.0.0", "10.0.5"})


def component_nc_pin_assignment_fixture_lane(
    root: Path, *, project: str, image: str, log: HostedLog
) -> None:
    """Export fault/control schematics twice using the selected pinned image."""
    root = root.resolve()
    config = selected_config(root, project)
    if config.image != image:
        raise ValueError("NC-pin fixture image differs from its selected toolchain")
    if config.kicad_version not in _SUPPORTED_VERSIONS:
        raise ValueError(f"NC-pin fixtures do not cover KiCad {config.kicad_version}")

    pinned = pinned_image(config.image)
    fixture_root = (
        tooling_checkout_root() / "tests/fixtures/design_lint/component-nc-pin-assigned-native"
    )
    cases = {case: f"{case}.kicad_sch" for case in ("fault", "control")}
    source_hashes = {case: digest(fixture_root / name) for case, name in cases.items()}
    scratch = Path(
        tempfile.mkdtemp(prefix=f"component-nc-pin-{project}-", dir=log.directory.resolve())
    )
    output = scratch / "output"
    output.mkdir()
    user: tuple[str, ...] = ()
    if sys.platform != "win32":
        user = ("--user", f"{os.getuid()}:{os.getgid()}")
    source_lines = [
        'mkdir -p "$HOME"\n',
        'actual="$(kicad-cli version)"\n',
        'printf "kicad_version=%s\\n" "$actual"\n',
        f'test "$actual" = "{config.kicad_version}"\n',
    ]
    for case, filename in cases.items():
        source_lines.append(
            "for run in first repeat; do kicad-cli sch export netlist "
            f'--format kicadxml --output "/output/{case}.${{run}}.netlist.xml" '
            f'"/fixtures/{filename}"; '
            "kicad-cli sch erc --format json --severity-all "
            f'--output "/output/{case}.${{run}}.erc.json" '
            f'"/fixtures/{filename}"; done\n'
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
        "HOME=/tmp/kicad-component-nc-pin",
        "-v",
        f"{fixture_root.resolve()}:/fixtures:ro",
        "-v",
        f"{output}:/output:rw",
        "-w",
        "/fixtures",
        "--entrypoint",
        "/bin/sh",
        pinned,
        "-ec",
        "".join(source_lines),
    )
    lane = "component-nc-pin-assignment-fixture"
    log.event(f"{lane}/native-export", "START", project=project, kicad_version=config.kicad_version)
    command = run_command(root, argv, timeout=600)
    write_model(scratch / "native.command.json", command)
    if command.returncode != 0 or command.error is not None:
        log.event(
            f"{lane}/native-export",
            "FAIL",
            project=project,
            kicad_version=config.kicad_version,
            image=pinned,
            error=command.stderr or command.error or f"exit {command.returncode}",
        )
        raise ValueError(f"Native NC-pin export failed: {command.stderr or command.error}")
    log.event(
        f"{lane}/native-export",
        "PASS",
        project=project,
        kicad_version=config.kicad_version,
        image=pinned,
        source_hashes=",".join(f"{case}:{source_hashes[case]}" for case in cases),
        command_receipt=(scratch / "native.command.json").relative_to(root).as_posix(),
    )

    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="The synthetic fixture explicitly enables the NC-name review heuristic",
            ),
        )
    )
    for case, filename in cases.items():
        normalized_hashes: dict[str, str] = {}
        raw_hashes: dict[str, str] = {}
        findings_by_run: dict[str, int] = {}
        erc_nc_pin_records: dict[str, tuple[str, ...]] = {}
        expected_net = "NC_ASSIGNED_TEST" if case == "fault" else None
        for run in ("first", "repeat"):
            netlist_path = output / f"{case}.{run}.netlist.xml"
            erc_path = output / f"{case}.{run}.erc.json"
            if not netlist_path.is_file() or not erc_path.is_file():
                raise ValueError(f"Native NC-pin fixture omitted an export for {case}/{run}")
            observed = read_netlist(netlist_path)
            raw_hashes[run] = digest(netlist_path)
            assigned_nets = tuple(
                sorted(net for net, pins in observed.nets.items() if "U1.1" in pins)
            )
            expected_assignments = () if expected_net is None else (expected_net,)
            if assigned_nets != expected_assignments:
                raise ValueError(
                    f"Native {case} U1.1 assignment expected {expected_assignments}; "
                    f"observed {assigned_nets}"
                )
            if (
                observed.component_symbols.get("U1") != "Synthetic:USB_C_Controller"
                or "1" not in observed.component_pin_numbers.get("U1", ())
                or observed.pin_functions.get("U1.1") != "NC"
            ):
                raise ValueError(f"Native {case} export omitted the expected NC-named U1.1 pin")

            erc_report = read_kicad_erc_report(erc_path)
            if erc_report.kicad_version != config.kicad_version:
                raise ValueError(f"Native {case} ERC report has the wrong KiCad version")
            erc_nc_pin_records[run] = tuple(
                sorted(
                    detail.description or ""
                    for item in erc_report.violations
                    if item.type == "pin_not_connected"
                    for detail in item.items
                    if detail.description and "Symbol U1 Pin 1" in detail.description
                )
            )

            normalized = json.dumps(
                observed.model_dump(mode="json"),
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
            ).encode("utf-8")
            normalized_hashes[run] = hashlib.sha256(normalized).hexdigest()
            report = evaluate(
                f"synthetic-nc-pin-{case}",
                ContractCoachReport(
                    status="READY_FOR_REVIEW",
                    project_id=f"synthetic-nc-pin-{case}",
                    observed=observed,
                    netlist_sha256=raw_hashes[run],
                ),
                policy,
            )
            findings_by_run[run] = sum(item.rule_id == RULE_ID for item in report.findings)

        expected_count = int(case == "fault")
        if findings_by_run != {"first": expected_count, "repeat": expected_count}:
            raise ValueError(
                f"Native {case} expected {expected_count} target finding on both runs; "
                f"observed {findings_by_run}"
            )
        if erc_nc_pin_records != {"first": (), "repeat": ()}:
            raise ValueError(
                f"Native ERC unexpectedly named the NC pin as unconnected: {erc_nc_pin_records}"
            )
        if normalized_hashes["first"] != normalized_hashes["repeat"]:
            raise ValueError(f"Native {case} netlist differs after normalization on repeat export")
        if digest(fixture_root / filename) != source_hashes[case]:
            raise ValueError(f"Synthetic {case} source changed during native export")
        log.event(
            f"{lane}/{case}",
            "PASS",
            project=project,
            kicad_version=config.kicad_version,
            image=pinned,
            source_sha256=source_hashes[case],
            netlist_sha256=raw_hashes["first"],
            repeat_netlist_sha256=raw_hashes["repeat"],
            normalized_netlist_sha256=normalized_hashes["first"],
            repeat_normalized_netlist_sha256=normalized_hashes["repeat"],
            finding_count=expected_count,
            repeatable="true",
            native_erc_nc_pin_violation="false",
            native_erc_repeatable="true",
            incremental_detection_over_erc="true" if case == "fault" else "not-applicable",
            command_receipt=(scratch / "native.command.json").relative_to(root).as_posix(),
        )
