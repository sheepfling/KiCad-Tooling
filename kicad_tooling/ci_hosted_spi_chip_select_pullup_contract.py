"""Digest-pinned native fixtures for SPI chip-select pull-up contracts."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from .ci_hosted_spi_native import SPI_NATIVE_TOOLCHAINS
from .ci_hosted_support import HostedLog, tooling_checkout_root
from .hwrepo.contract_coach import pinned_image, run_command
from .hwrepo.contracts import write_model
from .hwrepo.evidence import digest
from .hwrepo.native_report_parsing import read_netlist
from .hwrepo.spi_chip_select_pullup_coverage import (
    spi_chip_select_pullup_contract_coverage_candidates,
)
from .hwrepo.spi_models import SpiAnalysis
from .hwrepo.spi_participants import SpiRosterContext

SPI_PULLUP_CONTRACT_TOOLCHAINS = SPI_NATIVE_TOOLCHAINS


def spi_chip_select_pullup_contract_fixture_lane(
    root: Path,
    *,
    version: str,
    image: str,
    log: HostedLog,
    control_analysis: SpiAnalysis,
    fault_analysis: SpiAnalysis,
) -> None:
    """Verify repeatable native exports and exact authored path comparisons."""
    root = root.resolve()
    if (version, image) not in SPI_PULLUP_CONTRACT_TOOLCHAINS:
        raise ValueError(
            f"SPI pull-up contract fixtures do not cover KiCad {version} with this image"
        )
    pinned = pinned_image(image)
    repository = tooling_checkout_root()
    source = repository / "tests/fixtures/design_lint/cohort-spi-bias/control-fitted-10k.kicad_sch"
    expected_source_hash = "21b78ca14d7276d75e1458e65de5c0dc8c54ad718706b1f8b48697ad005994cf"
    source_hash = digest(source)
    if source_hash != expected_source_hash:
        raise ValueError("Synthetic SPI chip-select source changed from its reviewed hash")

    scratch_parent = root / "build" / "ci"
    scratch_parent.mkdir(parents=True, exist_ok=True)
    scratch = Path(
        tempfile.mkdtemp(prefix=f"spi-chip-select-pullup-{version}-", dir=scratch_parent)
    )
    inputs = scratch / "input"
    output = scratch / "output"
    inputs.mkdir()
    output.mkdir()
    fixture_copy = inputs / "control-fitted-10k.kicad_sch"
    shutil.copyfile(source, fixture_copy)
    if digest(fixture_copy) != source_hash:
        raise ValueError("Synthetic SPI chip-select source changed during fixture setup")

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
        '"/fixtures/control-fitted-10k.kicad_sch"\n'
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
        "HOME=/tmp/kicad-spi-chip-select-pullup",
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
        "spi-chip-select-pullup-fixture/native-export",
        "START",
        project=f"kicad-{version}",
        kicad_version=version,
        image=pinned,
    )
    command = run_command(root, argv, timeout=600)
    receipt = scratch / "native.command.json"
    write_model(receipt, command)
    if command.returncode != 0 or command.error is not None:
        log.event(
            "spi-chip-select-pullup-fixture/native-export",
            "FAIL",
            project=f"kicad-{version}",
            kicad_version=version,
            image=pinned,
            command_receipt=receipt.relative_to(root).as_posix(),
            error=command.stderr or command.error or f"exit {command.returncode}",
        )
        raise ValueError(
            f"Native SPI pull-up fixture export failed: {command.stderr or command.error}"
        )

    cases = {
        "control": control_analysis,
        "fault": fault_analysis,
    }
    contract_hashes: dict[str, str] = {}
    contract_paths: dict[str, str] = {}
    for case, analysis in cases.items():
        contract_path = scratch / f"{case}.spi.json"
        write_model(contract_path, analysis)
        contract_hashes[case] = digest(contract_path)
        contract_paths[case] = contract_path.relative_to(repository).as_posix()

    native_results: dict[str, dict[str, str]] = {}
    for run in ("first", "repeat"):
        netlist_path = output / f"{run}.netlist.xml"
        if not netlist_path.is_file():
            raise ValueError(f"Native KiCad omitted the SPI pull-up {run} export")
        observed = read_netlist(netlist_path)
        if observed.pin_functions.get("U1.1") != "CSN":
            raise ValueError("Native SPI export lost the active-low chip-select function")
        if observed.pin_electrical_types.get("U1.1", "").casefold() != "input":
            raise ValueError("Native SPI export lost the chip-select input type")
        if "U1.1" not in observed.nets.get("SPI_CS_N", ()):
            raise ValueError("Native SPI export changed the chip-select net assignment")

        normalized = json.dumps(
            observed.model_dump(mode="json"),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        ).encode("utf-8")
        native_sha256 = digest(netlist_path)
        normalized_sha256 = hashlib.sha256(normalized).hexdigest()
        for case, analysis in cases.items():
            roster = SpiRosterContext(
                state="required",
                analysis=analysis,
                source_path=contract_paths[case],
                source_sha256=contract_hashes[case],
            )
            findings = spi_chip_select_pullup_contract_coverage_candidates(
                observed, roster, native_sha256
            )
            expected_count = 0 if case == "control" else 1
            if len(findings) != expected_count:
                raise ValueError(
                    f"Native {case} SPI pull-up coverage returned {len(findings)} findings; "
                    f"expected {expected_count}"
                )
            if findings and (
                findings[0].evidence["electrical_requirements_sha256"] != (contract_hashes[case],)
                or findings[0].evidence["native_netlist_sha256"] != (native_sha256,)
            ):
                raise ValueError("Native SPI pull-up candidate lost source-bound evidence")
            semantic_evidence = None
            if findings:
                semantic_evidence = {
                    "rule_id": findings[0].rule_id,
                    "subject": findings[0].subject,
                    "message": findings[0].message,
                    "evidence": {
                        key: value
                        for key, value in findings[0].evidence.items()
                        if key != "native_netlist_sha256"
                    },
                }
            semantic_digest = hashlib.sha256(
                json.dumps(
                    semantic_evidence,
                    sort_keys=True,
                    separators=(",", ":"),
                    ensure_ascii=False,
                ).encode("utf-8")
            ).hexdigest()
            native_results[f"{case}-{run}"] = {
                "native_sha256": native_sha256,
                "normalized_sha256": normalized_sha256,
                "semantic_evidence_sha256": semantic_digest,
                "finding_subject": findings[0].subject if findings else "none",
            }

    for case in cases:
        first = native_results[f"{case}-first"]
        repeat = native_results[f"{case}-repeat"]
        if (
            first["normalized_sha256"] != repeat["normalized_sha256"]
            or first["semantic_evidence_sha256"] != repeat["semantic_evidence_sha256"]
            or first["finding_subject"] != repeat["finding_subject"]
        ):
            raise ValueError(f"Native SPI pull-up {case} evidence changed between exports")
        log.event(
            f"spi-chip-select-pullup-fixture/{case}",
            "PASS",
            project=f"kicad-{version}",
            kicad_version=version,
            image=pinned,
            source_sha256=source_hash,
            contract_sha256=contract_hashes[case],
            netlist_sha256=first["native_sha256"],
            repeat_netlist_sha256=repeat["native_sha256"],
            normalized_netlist_sha256=first["normalized_sha256"],
            repeat_normalized_netlist_sha256=repeat["normalized_sha256"],
            semantic_evidence_sha256=first["semantic_evidence_sha256"],
            finding_subject=first["finding_subject"],
            repeatable="true",
        )
    log.event(
        "spi-chip-select-pullup-fixture/native-export",
        "PASS",
        project=f"kicad-{version}",
        kicad_version=version,
        image=pinned,
        command_receipt=receipt.relative_to(root).as_posix(),
    )
    log.finish()
