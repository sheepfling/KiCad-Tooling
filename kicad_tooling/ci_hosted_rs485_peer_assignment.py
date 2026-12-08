"""Exact-version native fixtures for RS-485 peer A/B assignment review."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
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
from .hwrepo.models import DesignLintPolicy
from .hwrepo.native_report_parsing import read_netlist
from .hwrepo.netlist_contract_models import NetlistContract
from .hwrepo.rs485_peer_assignments import rs485_peer_assignment_divergences

_SOURCE_HASHES = {
    "line-control": "9cbabdcc48da837c873a61442d226d8d6cffa9fe0ae065e5bbf322169cdc60a1",
    "line-fault": "279f305b7252ec2296702238e11c57ef3ace368a48b2aab8cf52c1773038b560",
}


def rs485_peer_assignment_native_fixture_lane(
    root: Path, *, project: str, image: str, log: HostedLog
) -> None:
    """Verify the A/B peer review from repeatable, exact-version exports."""
    root = root.resolve()
    selected = selected_config(root, project)
    if selected.image != image:
        raise ValueError(f"{project}: native fixture image differs from its reviewed toolchain")
    if selected.kicad_version not in {"10.0.0", "10.0.5"}:
        raise ValueError(
            f"RS-485 peer assignment fixtures do not cover KiCad {selected.kicad_version}"
        )

    fixture_root = (
        tooling_checkout_root() / "tests/fixtures/design_lint/rs485-peer-assignment-native"
    )
    sources = {case: fixture_root / f"{case}.kicad_sch" for case in _SOURCE_HASHES}
    if {case: digest(path) for case, path in sources.items()} != _SOURCE_HASHES:
        raise ValueError("RS-485 peer assignment fixture sources differ from reviewed hashes")

    pinned = pinned_image(selected.image)
    scratch = Path(
        tempfile.mkdtemp(
            prefix=f"native-rs485-peer-assignment-{project}-", dir=log.directory.resolve()
        )
    )
    inputs = scratch / "input"
    output = scratch / "output"
    inputs.mkdir()
    output.mkdir()
    for case, fixture in sources.items():
        copied = inputs / fixture.name
        shutil.copyfile(fixture, copied)
        if digest(copied) != _SOURCE_HASHES[case]:
            raise ValueError(f"Synthetic RS-485 {case} source changed while preparing input")

    user: tuple[str, ...] = ()
    if sys.platform != "win32":
        user = ("--user", f"{os.getuid()}:{os.getgid()}")
    script = (
        'mkdir -p "$HOME"\n'
        'actual="$(kicad-cli version)"\n'
        'printf "kicad_version=%s\\n" "$actual"\n'
        f'test "$actual" = "{selected.kicad_version}"\n'
        "for case in line-control line-fault; do\n"
        "  for run in first repeat; do\n"
        "    kicad-cli sch export netlist --format kicadxml \\\n"
        '      --output "/output/${case}.${run}.netlist.xml" \\\n'
        '      "/fixtures/${case}.kicad_sch"\n'
        "    kicad-cli sch erc --format json --severity-all \\\n"
        '      --output "/output/${case}.${run}.erc.json" \\\n'
        '      "/fixtures/${case}.kicad_sch"\n'
        "  done\n"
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
        "HOME=/tmp/kicad-rs485-peer-assignment",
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
        "rs485-peer-assignment-fixture/native-export",
        "START",
        project=project,
        kicad_version=selected.kicad_version,
        image=pinned,
        source_hashes=";".join(f"{case}:{value}" for case, value in _SOURCE_HASHES.items()),
    )
    command = run_command(root, argv, timeout=600)
    receipt = scratch / "native.command.json"
    write_model(receipt, command)
    receipt_path = receipt.relative_to(root).as_posix()
    if command.returncode != 0 or command.error is not None:
        log.event(
            "rs485-peer-assignment-fixture/native-export",
            "FAIL",
            project=project,
            kicad_version=selected.kicad_version,
            image=pinned,
            command_receipt=receipt_path,
            error=command.stderr or command.error or f"exit {command.returncode}",
        )
        raise ValueError(
            f"Native RS-485 peer assignment export failed: {command.stderr or command.error}"
        )

    normalized: dict[str, str] = {}
    assignments_by_case: dict[str, dict[str, str]] = {}
    for case, source_sha256 in _SOURCE_HASHES.items():
        reports: dict[str, tuple[str, str, NetlistContract]] = {}
        for run in ("first", "repeat"):
            netlist_path = output / f"{case}.{run}.netlist.xml"
            erc_path = output / f"{case}.{run}.erc.json"
            if not netlist_path.is_file() or not erc_path.is_file():
                raise ValueError(f"Native RS-485 {case} export omitted an expected report")
            observed = read_netlist(netlist_path)
            serialized = json.dumps(
                observed.model_dump(mode="json"),
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
            ).encode("utf-8")
            netlist_hash = hashlib.sha256(serialized).hexdigest()
            erc = read_kicad_erc_report(erc_path)
            if erc.kicad_version != selected.kicad_version:
                raise ValueError(f"Native RS-485 {case} ERC version differs from selected KiCad")
            errors = tuple(sorted(item.type for item in erc.violations if item.severity == "error"))
            if errors:
                raise ValueError(f"Native RS-485 {case} fixture has ERC errors: {errors}")
            erc_rows = sorted(
                (
                    item.type,
                    item.severity,
                    item.description,
                    tuple(
                        sorted((detail.description, detail.x, detail.y) for detail in item.items)
                    ),
                )
                for item in erc.violations
            )
            erc_hash = hashlib.sha256(
                json.dumps(
                    {"kicad_version": erc.kicad_version, "violations": erc_rows},
                    sort_keys=True,
                    separators=(",", ":"),
                    ensure_ascii=False,
                ).encode("utf-8")
            ).hexdigest()
            reports[run] = (netlist_hash, erc_hash, observed)
        if reports["first"][:2] != reports["repeat"][:2]:
            raise ValueError(f"Native RS-485 {case} exports are not repeatable")

        observed = reports["first"][2]
        pin_nets: dict[str, str] = {}
        for net, pins in observed.nets.items():
            for pin in pins:
                if pin in pin_nets:
                    raise ValueError(f"Native RS-485 {case} pin {pin} has multiple net assignments")
                pin_nets[pin] = net
        assert observed.pin_functions.get("U1.1") == "A"
        assert observed.pin_functions.get("U1.2") == "B"
        assert observed.pin_functions.get("U2.1") == "A"
        assert observed.pin_functions.get("U2.2") == "B"
        expected_line_nets = (
            ("RS485_A", "RS485_B") if case == "line-control" else ("RS485_A", "RS485_C")
        )
        if (
            pin_nets.get("U1.1") != "RS485_A"
            or pin_nets.get("U1.2") != "RS485_B"
            or pin_nets.get("U2.1") != expected_line_nets[0]
            or pin_nets.get("U2.2") != expected_line_nets[1]
        ):
            raise ValueError(f"Native RS-485 {case} changed the exact U1/U2 A/B assignments")
        divergences = rs485_peer_assignment_divergences(observed)
        expected_count = 0 if case == "line-control" else 1
        if len(divergences) != expected_count:
            raise ValueError(f"Native RS-485 {case} produced {len(divergences)} divergences")
        report = evaluate(
            f"synthetic-rs485-peer-assignment-{case}",
            ContractCoachReport(
                status="READY_FOR_REVIEW",
                project_id=f"synthetic-rs485-peer-assignment-{case}",
                observed=observed,
                netlist_sha256=digest(output / f"{case}.first.netlist.xml"),
            ),
            DesignLintPolicy(),
        )
        findings = tuple(
            item
            for item in report.findings
            if item.rule_id == "bus.rs485_peer_assignment_divergence"
        )
        if len(findings) != expected_count:
            raise ValueError(f"Native RS-485 {case} lint candidate count differs")
        if case == "line-fault" and (
            findings[0].evidence.get("shared_net") != ("RS485_A",)
            or findings[0].evidence.get("complementary_nets") != ("RS485_B", "RS485_C")
        ):
            raise ValueError("Native RS-485 fault lost its exact A/B net evidence")
        normalized[case] = reports["first"][0]
        assignments_by_case[case] = pin_nets
        log.event(
            f"rs485-peer-assignment-fixture/{case}",
            "PASS",
            project=project,
            kicad_version=selected.kicad_version,
            source_sha256=source_sha256,
            normalized_netlist_sha256=reports["first"][0],
            repeat_normalized_netlist_sha256=reports["repeat"][0],
            normalized_erc_sha256=reports["first"][1],
            repeat_normalized_erc_sha256=reports["repeat"][1],
            lint_candidate_count=str(len(findings)),
            erc_errors="0",
            repeatable="true",
            command_receipt=receipt_path,
        )

    changed_pins = {
        pin
        for pin in assignments_by_case["line-control"].keys()
        | assignments_by_case["line-fault"].keys()
        if assignments_by_case["line-control"].get(pin)
        != assignments_by_case["line-fault"].get(pin)
    }
    if changed_pins != {"U2.2"} or normalized["line-control"] == normalized["line-fault"]:
        raise ValueError("RS-485 A/B fixtures must differ only at U2.2")
    log.event(
        "rs485-peer-assignment-fixture/native-export",
        "PASS",
        project=project,
        kicad_version=selected.kicad_version,
        image=pinned,
        source_hashes=";".join(f"{case}:{value}" for case, value in _SOURCE_HASHES.items()),
        repeatable="true",
        command_receipt=receipt_path,
    )
