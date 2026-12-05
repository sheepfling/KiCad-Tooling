"""Exact-version native coverage lane for connector-only I2C pull-ups."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from .ci_hosted_kicad10_images import KICAD_10_NATIVE_TOOLCHAINS
from .ci_hosted_support import HostedLog, tooling_checkout_root
from .hwrepo.contract_coach import pinned_image, run_command
from .hwrepo.contracts import write_model
from .hwrepo.electrical import selected_config
from .hwrepo.evidence import digest
from .hwrepo.i2c_connector_signal_endpoints import i2c_connector_signal_endpoints
from .hwrepo.i2c_pullup_contract_coverage import i2c_pullup_contract_coverage_candidates
from .hwrepo.i2c_pullup_heuristics import i2c_pullup_heuristic_coverage
from .hwrepo.i2c_pullup_models import (
    I2cPullupAnalysis,
    I2cPullupBusRequirement,
    I2cPullupLineRequirement,
)
from .hwrepo.native_report_parsing import read_netlist
from .hwrepo.netlist_contract_models import NetlistContract

FIXTURE_DIRECTORY = "i2c-missing-pullup-connector-native"
FIXTURE_SHA256 = "36d766c8293e5a865e8ec006022297e738be3404ec2cdaff42259cafc9f839a6"


def i2c_pullup_connector_coverage_fixture_lane(
    root: Path,
    *,
    project: str,
    version: str,
    image: str,
    log: HostedLog,
) -> None:
    """Verify connector-only prompt and exact-bus control on pinned KiCad."""
    root = root.resolve()
    config = selected_config(root, project)
    if (version, image) not in KICAD_10_NATIVE_TOOLCHAINS:
        raise ValueError(f"Connector-only I2C coverage does not cover KiCad {version}")
    if (config.kicad_version, config.image) != (version, image):
        raise ValueError(f"{project}: connector-only fixture toolchain differs from config")

    source = (
        tooling_checkout_root()
        / "tests/fixtures/design_lint"
        / FIXTURE_DIRECTORY
        / "control.kicad_sch"
    )
    source_sha256 = digest(source)
    if source_sha256 != FIXTURE_SHA256:
        raise ValueError("Connector-only I2C pull-up fixture differs from its reviewed hash")

    scratch = Path(
        tempfile.mkdtemp(
            prefix=f"native-i2c-connector-coverage-{version}-",
            dir=log.directory.resolve(),
        )
    )
    inputs = scratch / "input"
    output = scratch / "output"
    inputs.mkdir()
    output.mkdir()
    staged_source = inputs / "connector.kicad_sch"
    shutil.copyfile(source, staged_source)
    if digest(staged_source) != source_sha256:
        raise ValueError("Connector-only I2C source changed while staging")

    user: tuple[str, ...] = ()
    if sys.platform != "win32":
        user = ("--user", f"{os.getuid()}:{os.getgid()}")
    script = (
        'mkdir -p "$HOME"\n'
        'actual="$(kicad-cli version)"\n'
        'printf "kicad_version=%s\\n" "$actual"\n'
        f'test "$actual" = "{version}"\n'
        "for run in first repeat; do\n"
        '  kicad-cli sch export netlist --format kicadxml --output "/output/$run.netlist.xml" '
        '"/fixtures/connector.kicad_sch"\n'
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
        "HOME=/tmp/kicad-i2c-connector-coverage",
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
    receipt = scratch / "native.command.json"
    prefix = "i2c-pullup-connector-fixture"
    log.event(
        f"{prefix}/native-export",
        "START",
        project=project,
        kicad_version=version,
        image=pinned_image(image),
        source_sha256=source_sha256,
    )
    command = run_command(root, argv, timeout=600)
    write_model(receipt, command)
    if command.returncode != 0 or command.error is not None:
        error = command.stderr or command.error or f"exit {command.returncode}"
        log.event(
            f"{prefix}/native-export",
            "FAIL",
            project=project,
            kicad_version=version,
            image=pinned_image(image),
            source_sha256=source_sha256,
            command_receipt=receipt.relative_to(root).as_posix(),
            error=error,
        )
        raise ValueError(f"Native connector-only I2C export failed: {error}")

    observations: dict[str, NetlistContract] = {}
    normalized_hashes: dict[str, str] = {}
    raw_hashes: dict[str, str] = {}
    for run in ("first", "repeat"):
        netlist_path = output / f"{run}.netlist.xml"
        if not netlist_path.is_file():
            raise ValueError("Native connector-only I2C fixture omitted its netlist")
        raw_hashes[run] = digest(netlist_path)
        observed = read_netlist(netlist_path)
        observations[run] = observed
        normalized = json.dumps(
            observed.model_dump(mode="json"),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        ).encode("utf-8")
        normalized_hashes[run] = hashlib.sha256(normalized).hexdigest()
    if normalized_hashes["first"] != normalized_hashes["repeat"]:
        raise ValueError("Connector-only I2C native netlist changed between repeated exports")

    observed = observations["first"]
    endpoints = i2c_connector_signal_endpoints(observed)
    if len(endpoints) != 1 or (
        endpoints[0].reference,
        endpoints[0].sda_net,
        endpoints[0].scl_net,
    ) != ("J1", "I2C_SDA", "I2C_SCL"):
        raise ValueError(f"Native connector-only I2C endpoint was not recognized: {endpoints!r}")
    unconfigured = i2c_pullup_heuristic_coverage(
        observed,
        netlist_sha256=raw_hashes["first"],
        source_path=None,
        source_sha256=None,
        state="not_configured",
    )
    fault_findings = i2c_pullup_contract_coverage_candidates(observed, unconfigured)

    requirement = I2cPullupAnalysis(
        basis="Synthetic exact connector-only I2C bus control",
        buses=(
            I2cPullupBusRequirement(
                id="connector-bus",
                basis="Synthetic reviewed SDA/SCL net-pair requirement",
                sda=I2cPullupLineRequirement(
                    net="I2C_SDA", rail="+3V3", minimum_ohms=4_000, maximum_ohms=5_000
                ),
                scl=I2cPullupLineRequirement(
                    net="I2C_SCL", rail="+3V3", minimum_ohms=4_000, maximum_ohms=5_000
                ),
            ),
        ),
    )
    contract_path = scratch / "connector-electrical.json"
    write_model(contract_path, requirement)
    control = i2c_pullup_heuristic_coverage(
        observed,
        netlist_sha256=raw_hashes["first"],
        source_path=contract_path.relative_to(root).as_posix(),
        source_sha256=digest(contract_path),
        state="required",
        spec=requirement,
    )
    control_findings = i2c_pullup_contract_coverage_candidates(observed, control)
    expected_pullup_lines = ("SDA=I2C_SDA", "SCL=I2C_SCL")
    expected_pullup_paths = ("R1=4700Ω to +3V3", "R2=4700Ω to +3V3")
    if (
        len(fault_findings) != 1
        or fault_findings[0].evidence.get("endpoint_pins") != ("J1.1", "J1.2")
        or fault_findings[0].evidence.get("visible_pullup_lines") != expected_pullup_lines
        or fault_findings[0].evidence.get("visible_pullup_paths") != expected_pullup_paths
        or control_findings
        or control.connector_entries[0].bus_id != "connector-bus"
    ):
        raise ValueError("Connector-only I2C coverage prompt/control differed from expectation")

    log.event(
        f"{prefix}/native-export",
        "PASS",
        project=project,
        kicad_version=version,
        image=pinned_image(image),
        source_sha256=source_sha256,
        native_netlist_sha256=raw_hashes["first"],
        repeat_native_netlist_sha256=raw_hashes["repeat"],
        normalized_netlist_sha256=normalized_hashes["first"],
        repeat_normalized_netlist_sha256=normalized_hashes["repeat"],
        command_receipt=receipt.relative_to(root).as_posix(),
        repeatable="true",
    )
    log.event(
        f"{prefix}/coverage",
        "PASS",
        project=project,
        kicad_version=version,
        endpoint_pins=f"{endpoints[0].sda_pin},{endpoints[0].scl_pin}",
        visible_pullup_paths=";".join(fault_findings[0].evidence["visible_pullup_paths"]),
        unconfigured_findings=",".join(item.rule_id for item in fault_findings),
        exact_bus_findings=",".join(item.rule_id for item in control_findings) or "none",
        electrical_requirements_path=contract_path.relative_to(root).as_posix(),
        electrical_requirements_sha256=digest(contract_path),
        native_netlist_sha256=raw_hashes["first"],
        normalized_netlist_sha256=normalized_hashes["first"],
    )
