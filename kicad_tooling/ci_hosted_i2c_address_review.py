"""Digest-pinned native fixtures for I2C address mismatch and collision review."""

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

_FIXTURES = ("distinct-addresses", "duplicate-addresses")
_SUPPORTED_VERSIONS = {"10.0.0", "10.0.5"}


def _normalized_digest(value: BaseModel) -> str:
    serialized = json.dumps(
        value.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return hashlib.sha256(serialized).hexdigest()


def _address_map(u1_address: int, u2_address: int) -> I2cAddressMap:
    responders = tuple(
        I2cResponderAddressRequirement(
            reference=reference,
            expected_symbol="Synthetic:I2cAddressTarget",
            sda_pin=f"{reference}.1",
            scl_pin=f"{reference}.2",
            mode="strapped",
            address=address,
            address_bits=(
                I2cAddressBitRequirement(
                    bit=0,
                    pin=f"{reference}.3",
                    function="A0",
                    low_net="GND",
                    high_net="+3V3",
                ),
                I2cAddressBitRequirement(
                    bit=1,
                    pin=f"{reference}.4",
                    function="A1",
                    low_net="GND",
                    high_net="+3V3",
                ),
            ),
            basis=f"Synthetic reviewed address for {reference}",
        )
        for reference, address in (("U1", u1_address), ("U2", u2_address))
    )
    return I2cAddressMap(
        basis="Synthetic reviewed I2C segment",
        segments=(
            I2cAddressSegmentRequirement(
                id="MAIN",
                sda_net="I2C_SDA",
                scl_net="I2C_SCL",
                responders=responders,
            ),
        ),
    )


def i2c_address_review_fixture_lane(
    root: Path,
    *,
    project: str,
    image: str,
    log: HostedLog,
) -> None:
    """Check native source evidence for collision, mismatch, and quiet controls."""
    root = root.resolve()
    config = selected_config(root, project)
    if config.image != image:
        raise ValueError(f"{project}: native fixture image differs from its reviewed toolchain")
    if config.kicad_version not in _SUPPORTED_VERSIONS:
        raise ValueError(f"I2C address review fixtures do not cover KiCad {config.kicad_version}")
    pinned = pinned_image(config.image)

    fixture_root = tooling_checkout_root() / "tests/fixtures/design_lint/i2c-address-review-native"
    sources = {name: fixture_root / f"{name}.kicad_sch" for name in _FIXTURES}
    source_hashes = {name: digest(path) for name, path in sources.items()}
    scratch = Path(
        tempfile.mkdtemp(
            prefix=f"native-i2c-address-review-{project}-", dir=log.directory.resolve()
        )
    )
    inputs = scratch / "input"
    inputs.mkdir()
    for name, source in sources.items():
        copied_source = inputs / f"{name}.kicad_sch"
        shutil.copyfile(source, copied_source)
        if digest(copied_source) != source_hashes[name]:
            raise ValueError(f"Synthetic I2C {name} fixture changed while preparing native input")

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
        + "".join(
            "  kicad-cli sch export netlist --format kicadxml \\\n"
            f'    --output "/output/{name}.${{run}}.netlist.xml" \\\n'
            f'    "/fixtures/{name}.kicad_sch"\n'
            for name in _FIXTURES
        )
        + "done\n"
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
        "HOME=/tmp/kicad-i2c-address-review",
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
        "i2c-address-review/native-export",
        "START",
        project=project,
        kicad_version=config.kicad_version,
        image=pinned,
        distinct_source_sha256=source_hashes["distinct-addresses"],
        duplicate_source_sha256=source_hashes["duplicate-addresses"],
    )
    command = run_command(root, argv, timeout=600)
    receipt = scratch / "native.command.json"
    write_model(receipt, command)
    receipt_path = receipt.relative_to(root).as_posix()
    if command.returncode != 0 or command.error is not None:
        log.event(
            "i2c-address-review/native-export",
            "FAIL",
            project=project,
            kicad_version=config.kicad_version,
            image=pinned,
            command_receipt=receipt_path,
            error=command.stderr or command.error or f"exit {command.returncode}",
        )
        raise ValueError(f"Native I2C address export failed: {command.stderr or command.error}")

    observations: dict[tuple[str, str], NetlistContract] = {}
    normalized: dict[tuple[str, str], str] = {}
    for name in _FIXTURES:
        if digest(sources[name]) != source_hashes[name]:
            raise ValueError(f"Synthetic I2C {name} fixture changed during native export")
        for run in ("first", "repeat"):
            netlist_path = output / f"{name}.{run}.netlist.xml"
            if not netlist_path.is_file():
                raise ValueError(f"Native I2C {name} {run} export is missing")
            observed = read_netlist(netlist_path)
            observations[(name, run)] = observed
            normalized[(name, run)] = _normalized_digest(observed)
        if normalized[(name, "first")] != normalized[(name, "repeat")]:
            raise ValueError(f"Native I2C {name} netlist export is not repeatable")

    distinct = observations[("distinct-addresses", "first")]
    duplicate = observations[("duplicate-addresses", "first")]
    for observed in (distinct, duplicate):
        if {observed.component_symbols.get(ref) for ref in ("U1", "U2")} != {
            "Synthetic:I2cAddressTarget"
        }:
            raise ValueError("Native I2C fixtures exported unexpected responder identities")
        if any(
            (observed.pin_functions.get(f"{ref}.3"), observed.pin_functions.get(f"{ref}.4"))
            != ("A0", "A1")
            for ref in ("U1", "U2")
        ):
            raise ValueError("Native I2C fixtures did not preserve exact A0/A1 pin functions")
        if any(
            set(observed.component_pin_numbers.get(ref, ())) != {"1", "2", "3", "4"}
            for ref in ("U1", "U2")
        ):
            raise ValueError("Native I2C fixtures did not preserve complete pin inventories")

    cases = (
        ("collision-fault", duplicate, _address_map(0x50, 0x50), "collision"),
        ("collision-control", distinct, _address_map(0x50, 0x51), "none"),
        ("mismatch-fault", distinct, _address_map(0x51, 0x51), "mismatch"),
        ("mismatch-control", distinct, _address_map(0x50, 0x51), "none"),
    )
    for case, observed, specification, expected in cases:
        source_name = "duplicate-addresses" if case == "collision-fault" else "distinct-addresses"
        source_hash = source_hashes[source_name]
        netlist_hash = normalized[(source_name, "first")]
        coverage = scan_i2c_address_map(specification, observed, netlist_hash)
        candidates = i2c_address_theme_candidates(
            I2cAddressCandidateInput.from_candidate_arguments(observed, specification, coverage)
        )
        rule_ids = tuple(item.rule_id for item in candidates)
        expected_rule_ids = {
            "collision": ("bus.i2c_address_collision",),
            "mismatch": ("bus.i2c_address_mismatch",),
            "none": (),
        }[expected]
        if coverage.status != "COMPLETE" or rule_ids != expected_rule_ids:
            raise ValueError(
                f"Native I2C {case} produced coverage={coverage.status}, findings={rule_ids}; "
                f"expected COMPLETE and {expected_rule_ids}"
            )
        expected_netlist_hash = netlist_hash
        if coverage.netlist_sha256 != expected_netlist_hash:
            raise ValueError(f"Native I2C {case} evidence is not bound to its netlist digest")
        log.event(
            f"i2c-address-review/{case}",
            "PASS",
            project=project,
            kicad_version=config.kicad_version,
            source_sha256=source_hash,
            normalized_netlist_sha256=netlist_hash,
            repeat_normalized_netlist_sha256=normalized[(source_name, "repeat")],
            address_map_sha256=_normalized_digest(specification),
            coverage=coverage.status,
            findings=",".join(rule_ids) if rule_ids else "none",
            subjects=" | ".join(item.subject for item in candidates) if candidates else "none",
            repeatable="true",
            command_receipt=receipt_path,
        )
    log.event(
        "i2c-address-review/native-export",
        "PASS",
        project=project,
        kicad_version=config.kicad_version,
        image=pinned,
        distinct_source_sha256=source_hashes["distinct-addresses"],
        duplicate_source_sha256=source_hashes["duplicate-addresses"],
        distinct_normalized_netlist_sha256=normalized[("distinct-addresses", "first")],
        duplicate_normalized_netlist_sha256=normalized[("duplicate-addresses", "first")],
        repeatable="true",
        command_receipt=receipt_path,
    )
