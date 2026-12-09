"""Exact-version native tests for mapped I2C address-pin coverage."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from pydantic import BaseModel

from .ci_hosted_support import HostedLog, tooling_checkout_root
from .hwrepo.contract_coach import pinned_image, run_command
from .hwrepo.contracts import write_model
from .hwrepo.design_lint_i2c_candidates import i2c_address_theme_candidates
from .hwrepo.electrical import selected_config
from .hwrepo.evidence import digest
from .hwrepo.i2c_address_inputs import I2cAddressCandidateInput
from .hwrepo.i2c_address_models import (
    I2cAddressBitRequirement,
    I2cAddressMap,
    I2cAddressSegmentRequirement,
    I2cResponderAddressRequirement,
)
from .hwrepo.i2c_addressing import scan_i2c_address_map
from .hwrepo.native_report_parsing import read_netlist
from .hwrepo.netlist_contract_models import NetlistContract


def _address_map(*, include_a1: bool) -> I2cAddressMap:
    bits = [
        I2cAddressBitRequirement(
            bit=0,
            pin="U1.3",
            function="A0",
            low_net="GND",
            high_net="+3V3",
        )
    ]
    address = 0x50
    if include_a1:
        bits.append(
            I2cAddressBitRequirement(
                bit=1,
                pin="U1.4",
                function="A1",
                low_net="GND",
                high_net="+3V3",
            )
        )
        address = 0x52
    responder = I2cResponderAddressRequirement(
        reference="U1",
        expected_symbol="Synthetic:I2cAddressTarget",
        sda_pin="U1.1",
        scl_pin="U1.2",
        mode="strapped",
        address=address,
        address_bits=tuple(bits),
        basis="Synthetic complete or deliberately partial address-bit map",
    )
    return I2cAddressMap(
        basis="Synthetic reviewed I2C address segment",
        segments=(
            I2cAddressSegmentRequirement(
                id="MAIN",
                sda_net="I2C_SDA",
                scl_net="I2C_SCL",
                responders=(responder,),
            ),
        ),
    )


def _normalized_digest(value: BaseModel) -> str:
    serialized = json.dumps(
        value.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return hashlib.sha256(serialized).hexdigest()


def i2c_address_pin_coverage_fixture_lane(
    root: Path,
    *,
    project: str,
    image: str,
    log: HostedLog,
) -> None:
    """Verify omitted A1 review and complete-map control on native KiCad exports."""
    root = root.resolve()
    config = selected_config(root, project)
    if config.image != image:
        raise ValueError(f"{project}: native fixture image differs from its reviewed toolchain")
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        raise ValueError(f"I2C address-pin fixtures do not cover KiCad {config.kicad_version}")
    pinned = pinned_image(config.image)

    fixture = (
        tooling_checkout_root()
        / "tests/fixtures/design_lint/i2c-address-pin-coverage-native/address-target.kicad_sch"
    )
    source_hash = digest(fixture)
    scratch = Path(
        tempfile.mkdtemp(prefix=f"native-i2c-address-pins-{project}-", dir=log.directory.resolve())
    )
    inputs = scratch / "input"
    inputs.mkdir()
    copied_fixture = inputs / fixture.name
    shutil.copyfile(fixture, copied_fixture)
    if digest(copied_fixture) != source_hash:
        raise ValueError("Synthetic I2C address-pin fixture changed during copy")
    output = scratch / "output"
    output.mkdir()
    user: tuple[str, ...] = ()
    if sys.platform != "win32":
        user = ("--user", f"{os.getuid()}:{os.getgid()}")
    script = (
        'mkdir -p "$HOME"\n'
        'actual="$(kicad-cli version)"\n'
        'printf "kicad_version=%s\\n" "$actual"\n'
        f'test "$actual" = "{config.kicad_version}"\n'
        "for run in first repeat; do\n"
        "  kicad-cli sch export netlist --format kicadxml \\\n"
        '    --output "/output/address-target.${run}.netlist.xml" \\\n'
        '    "/fixtures/address-target.kicad_sch"\n'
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
        "HOME=/tmp/kicad-i2c-address-pins",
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
        "i2c-address-pin-fixture/native-export",
        "START",
        project=project,
        kicad_version=config.kicad_version,
        image=pinned,
        source_sha256=source_hash,
    )
    command = run_command(root, argv, timeout=600)
    receipt = scratch / "native.command.json"
    write_model(receipt, command)
    receipt_path = receipt.relative_to(root).as_posix()
    if command.returncode != 0 or command.error is not None:
        log.event(
            "i2c-address-pin-fixture/native-export",
            "FAIL",
            project=project,
            kicad_version=config.kicad_version,
            image=pinned,
            command_receipt=receipt_path,
            error=command.stderr or command.error or f"exit {command.returncode}",
        )
        raise ValueError(f"Native I2C address-pin export failed: {command.stderr or command.error}")

    normalized: dict[str, str] = {}
    observations: dict[str, NetlistContract] = {}
    for run in ("first", "repeat"):
        netlist_path = output / f"address-target.{run}.netlist.xml"
        if not netlist_path.is_file() or digest(fixture) != source_hash:
            raise ValueError("Native I2C address-pin export is missing or the source changed")
        observations[run] = read_netlist(netlist_path)
        normalized[run] = _normalized_digest(observations[run])
    if normalized["first"] != normalized["repeat"]:
        raise ValueError("Native I2C address-pin netlist export is not repeatable")

    observed = observations["first"]
    if observed.component_symbols.get("U1") != "Synthetic:I2cAddressTarget":
        raise ValueError("Native I2C fixture exported unexpected responder identity")
    if observed.pin_functions.get("U1.3") != "A0" or observed.pin_functions.get("U1.4") != "A1":
        raise ValueError("Native I2C fixture did not preserve exact address pin functions")
    if set(observed.component_pin_numbers.get("U1", ())) != {"1", "2", "3", "4"}:
        raise ValueError("Native I2C fixture did not preserve the complete pin inventory")

    results: dict[str, tuple[str, str]] = {}
    for case, include_a1, expected_count in (
        ("partial-map", False, 1),
        ("complete-map", True, 0),
    ):
        specification = _address_map(include_a1=include_a1)
        coverage = scan_i2c_address_map(specification, observed, normalized["first"])
        candidates = i2c_address_theme_candidates(
            I2cAddressCandidateInput.from_candidate_arguments(observed, specification, coverage)
        )
        pin_candidates = tuple(
            item for item in candidates if item.rule_id == "bus.i2c_unmapped_address_pin"
        )
        if coverage.status != "COMPLETE" or len(pin_candidates) != expected_count:
            raise ValueError(
                f"Native I2C {case} produced coverage={coverage.status}, "
                f"address-pin findings={len(pin_candidates)}; expected {expected_count}"
            )
        if pin_candidates and pin_candidates[0].subject != "U1.4: address-pin map coverage":
            raise ValueError("Native I2C partial map did not localize the omitted A1 pin")
        results[case] = (_normalized_digest(specification), str(len(pin_candidates)))
        log.event(
            f"i2c-address-pin-fixture/{case}",
            "PASS",
            project=project,
            kicad_version=config.kicad_version,
            source_sha256=source_hash,
            normalized_netlist_sha256=normalized["first"],
            repeat_normalized_netlist_sha256=normalized["repeat"],
            address_map_sha256=results[case][0],
            coverage=coverage.status,
            findings=results[case][1],
            repeatable="true",
            command_receipt=receipt_path,
        )
    log.event(
        "i2c-address-pin-fixture/native-export",
        "PASS",
        project=project,
        kicad_version=config.kicad_version,
        image=pinned,
        source_sha256=source_hash,
        normalized_netlist_sha256=normalized["first"],
        repeat_normalized_netlist_sha256=normalized["repeat"],
        command_receipt=receipt_path,
    )
