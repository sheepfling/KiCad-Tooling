"""Digest-pinned native fixtures for Ethernet management peer-reference review."""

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
from .hwrepo.component_peer_pin_findings import component_peer_power_pin_assignment_divergences
from .hwrepo.contract_coach import pinned_image, run_command
from .hwrepo.contracts import write_model
from .hwrepo.ethernet_management_peer_reference import (
    ethernet_management_peer_reference_candidates,
)
from .hwrepo.evidence import digest
from .hwrepo.native_report_parsing import read_netlist
from .hwrepo.netlist_contract_models import NetlistContract
from .hwrepo.netlist_pin_assignments import netlist_pin_net_index

ETHERNET_MANAGEMENT_PEER_REFERENCE_TOOLCHAINS = KICAD_10_NATIVE_TOOLCHAINS
_EXPECTED_SOURCE_HASHES = {
    "control": "ebd9e50fb36a15b268dfdad773e66f23a81e022849f99f1a7e01ab5129516209",
    "fault": "851399cbadfb648b1598ded793fa8d4bfba6b664b72fd5609e90fda29e30079c",
}
_EXPECTED_NETS = {
    "control": {
        "ETH_MDC": ("U1.1", "U2.1"),
        "ETH_MDIO": ("U1.2", "U2.2"),
        "GND": ("U1.3", "U2.3"),
    },
    "fault": {
        "ETH_MDC": ("U1.1", "U2.1"),
        "ETH_MDIO": ("U1.2", "U2.2"),
        "GND_A": ("U1.3",),
        "GND_B": ("U2.3",),
    },
}


def ethernet_management_peer_reference_fixture_lane(
    root: Path, *, version: str, image: str, log: HostedLog
) -> None:
    """Export both synthetic schematics twice and check the source-bound lint result."""
    root = root.resolve()
    expected_image = dict(ETHERNET_MANAGEMENT_PEER_REFERENCE_TOOLCHAINS).get(version)
    if expected_image != image:
        raise ValueError(f"KiCad {version} image differs from the pinned fixture toolchain")
    pinned = pinned_image(image)
    fixture_root = (
        tooling_checkout_root()
        / "tests/fixtures/design_lint/ethernet-management-peer-reference-native"
    )
    fixtures = {case: fixture_root / f"{case}.kicad_sch" for case in ("control", "fault")}
    source_hashes = {case: digest(path) for case, path in fixtures.items()}
    if source_hashes != _EXPECTED_SOURCE_HASHES:
        raise ValueError("Ethernet management peer fixtures differ from reviewed source hashes")

    scratch = Path(
        tempfile.mkdtemp(
            prefix=f"native-ethernet-management-peer-reference-{version}-",
            dir=log.directory.resolve(),
        )
    )
    inputs = scratch / "input"
    inputs.mkdir()
    for case, fixture in fixtures.items():
        shutil.copyfile(fixture, inputs / fixture.name)
        if digest(inputs / fixture.name) != source_hashes[case]:
            raise ValueError(f"Synthetic Ethernet {case} fixture changed while preparing input")
    output = scratch / "output"
    output.mkdir()
    user: tuple[str, ...] = ()
    if sys.platform != "win32":
        user = ("--user", f"{os.getuid()}:{os.getgid()}")
    script = (
        'mkdir -p "$HOME"\n'
        'actual="$(kicad-cli version)"\n'
        'printf "kicad_version=%s\\n" "$actual"\n'
        f'test "$actual" = "{version}"\n'
        "for case in control fault; do\n"
        "  for run in first repeat; do\n"
        "    kicad-cli sch export netlist --format kicadxml \\\n"
        '      --output "/output/${case}.${run}.netlist.xml" \\\n'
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
        "HOME=/tmp/kicad-ethernet-management-peer-reference",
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
        "ethernet-management-peer-reference-fixture/native-export",
        "START",
        kicad_version=version,
        image=pinned,
    )
    command = run_command(root, argv, timeout=600)
    receipt = scratch / "native.command.json"
    write_model(receipt, command)
    receipt_path = receipt.relative_to(root).as_posix()
    if command.returncode != 0 or command.error is not None:
        log.event(
            "ethernet-management-peer-reference-fixture/native-export",
            "FAIL",
            kicad_version=version,
            image=pinned,
            command_receipt=receipt_path,
            error=command.stderr or command.error or f"exit {command.returncode}",
        )
        raise ValueError(
            f"Native Ethernet management peer export failed: {command.stderr or command.error}"
        )

    observations: dict[tuple[str, str], NetlistContract] = {}
    normalized_hashes: dict[tuple[str, str], str] = {}
    raw_hashes: dict[tuple[str, str], str] = {}
    for case, fixture in fixtures.items():
        if (
            digest(fixture) != source_hashes[case]
            or digest(inputs / fixture.name) != source_hashes[case]
        ):
            raise ValueError("Synthetic Ethernet peer fixture changed during native export")
        for run in ("first", "repeat"):
            netlist_path = output / f"{case}.{run}.netlist.xml"
            if not netlist_path.is_file():
                raise ValueError(f"Native Ethernet fixture omitted {netlist_path.name}")
            raw_hashes[(case, run)] = digest(netlist_path)
            observed = read_netlist(netlist_path)
            observations[(case, run)] = observed
            normalized = json.dumps(
                observed.model_dump(mode="json"),
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
            ).encode("utf-8")
            normalized_hashes[(case, run)] = hashlib.sha256(normalized).hexdigest()

    for case in ("control", "fault"):
        if normalized_hashes[(case, "first")] != normalized_hashes[(case, "repeat")]:
            raise ValueError(f"Native Ethernet {case} export is not repeatable")
        observed = observations[(case, "first")]
        assignments = netlist_pin_net_index(observed)
        exported_nets = {
            name: tuple(sorted(pins))
            for name, pins in observed.nets.items()
            if name in _EXPECTED_NETS[case]
        }
        if exported_nets != _EXPECTED_NETS[case]:
            raise ValueError(f"Native Ethernet {case} exported unexpected nets: {exported_nets}")
        for reference, function_by_pin in {
            "U1": {"1": "MDC", "2": "MDIO", "3": "GND"},
            "U2": {"1": "MDC", "2": "MDIO", "3": "GND"},
        }.items():
            if set(observed.component_pin_numbers.get(reference, ())) != set(function_by_pin):
                raise ValueError(
                    f"Native Ethernet {case} has an unexpected {reference} pin inventory"
                )
            for number, function in function_by_pin.items():
                if observed.pin_functions.get(f"{reference}.{number}") != function:
                    raise ValueError(
                        f"Native Ethernet {case} changed {reference}.{number} function"
                    )
                if len(assignments.get(f"{reference}.{number}".casefold(), ())) != 1:
                    raise ValueError(
                        f"Native Ethernet {case} has ambiguous {reference}.{number} net"
                    )
        if observed.component_symbols.get("U1") == observed.component_symbols.get("U2"):
            raise ValueError("Ethernet management peers must retain distinct synthetic identities")
        component_divergences = component_peer_power_pin_assignment_divergences(observed)
        if component_divergences:
            raise ValueError("Synthetic Ethernet fixtures must not overlap component-peer review")
        candidates = ethernet_management_peer_reference_candidates(observed)
        expected_count = 0 if case == "control" else 1
        if len(candidates) != expected_count:
            raise ValueError(
                f"Native Ethernet {case} produced {len(candidates)} candidates; expected {expected_count}"
            )
        if candidates and candidates[0].subject != "MDC ETH_MDC / MDIO ETH_MDIO: U1, U2":
            raise ValueError("Native Ethernet fault produced unexpected lint subject")
        log.event(
            f"ethernet-management-peer-reference-fixture/{case}",
            "PASS",
            kicad_version=version,
            image=pinned,
            source_sha256=source_hashes[case],
            normalized_netlist_sha256=normalized_hashes[(case, "first")],
            repeat_normalized_netlist_sha256=normalized_hashes[(case, "repeat")],
            raw_netlist_sha256=raw_hashes[(case, "first")],
            repeat_raw_netlist_sha256=raw_hashes[(case, "repeat")],
            candidate_count=str(expected_count),
            repeatable="true",
            command_receipt=receipt_path,
        )
    log.event(
        "ethernet-management-peer-reference-fixture/native-export",
        "PASS",
        kicad_version=version,
        image=pinned,
        source_hashes=",".join(f"{case}:{source_hashes[case]}" for case in fixtures),
        command_receipt=receipt_path,
    )
