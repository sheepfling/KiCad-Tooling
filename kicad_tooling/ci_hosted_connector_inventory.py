"""Hosted native connector inventory fixture lane."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from types import MappingProxyType

from .ci_hosted_connector_inventory_contacts import (
    footprint_presence_script,
    reviewed_local_contact_components,
    validate_contact_family_native_evidence,
    validate_open_passive_connector_inventory_pins,
)
from .ci_hosted_support import HostedLog, tooling_checkout_root
from .hwrepo.connector_coverage import evaluate as evaluate_connector_coverage
from .hwrepo.connector_coverage_models import (
    ConnectorCoverageReport,
    ConnectorInventoryReview,
)
from .hwrepo.connector_identity import connector_candidate_references
from .hwrepo.connector_inventory_passive_pin import unconnected_footprint_only_passive_candidates
from .hwrepo.connector_inventory_power_input import (
    unconnected_footprint_only_power_input_candidates,
)
from .hwrepo.connector_inventory_power_output import (
    unconnected_footprint_only_power_output_candidates,
)
from .hwrepo.connector_inventory_signal_pin import (
    unconnected_footprint_only_directional_signal_candidates,
)
from .hwrepo.contract_coach import pinned_image, run_command
from .hwrepo.contracts import write_model
from .hwrepo.design_lint_types import Candidate
from .hwrepo.electrical import selected_config
from .hwrepo.evidence import digest
from .hwrepo.native_report_parsing import read_netlist

_CONNECTOR_INVENTORY_FIXTURE_SOURCE_HASHES = MappingProxyType(
    {
        "fault": "749e0d839b09946c50b6c7d1d2c0dba1e83f6f7c39562f4c4e80d019ac1a1f83",
        "control": "699c7b137004141f156f03cdd1c5873313572b7038ba39c714e88d2f43fdce8c",
    }
)


def connector_inventory_fixture_lane(
    root: Path, *, project: str, image: str, log: HostedLog
) -> None:
    """Check connector inventory and review-only contact footprints on pinned netlists."""

    root = root.resolve()
    config = selected_config(root, project)
    if config.image != image:
        raise ValueError(f"{project}: native fixture image differs from its reviewed toolchain")
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        raise ValueError(f"Connector inventory fixtures do not cover KiCad {config.kicad_version}")
    pinned = pinned_image(config.image)

    fixture_root = tooling_checkout_root() / "tests/fixtures/design_lint/connector-inventory-native"
    cases = ("fault", "control")
    source_hashes = {case: digest(fixture_root / f"{case}.kicad_sch") for case in cases}
    if source_hashes != dict(_CONNECTOR_INVENTORY_FIXTURE_SOURCE_HASHES):
        raise ValueError("Synthetic connector inventory sources differ from reviewed hashes")
    scratch = Path(
        tempfile.mkdtemp(prefix=f"connector-inventory-{project}-", dir=log.directory.resolve())
    )
    inputs = scratch / "input"
    inputs.mkdir()
    for case in cases:
        shutil.copyfile(fixture_root / f"{case}.kicad_sch", inputs / f"{case}.kicad_sch")
        if digest(inputs / f"{case}.kicad_sch") != source_hashes[case]:
            raise ValueError(f"Synthetic {case} connector inventory fixture changed during copy")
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
        "test -f /usr/share/kicad/footprints/Connector_PinHeader_2.54mm.pretty/"
        "PinHeader_1x02_P2.54mm_Vertical.kicad_mod\n"
        "test -f /usr/share/kicad/footprints/Connector_PinHeader_2.54mm.pretty/"
        "PinHeader_1x03_P2.54mm_Vertical.kicad_mod\n"
        "test -f /usr/share/kicad/footprints/TerminalBlock_Phoenix.pretty/"
        "TerminalBlock_Phoenix_MKDS-1,5-2_1x02_P5.00mm_Horizontal.kicad_mod\n"
        "test -f /usr/share/kicad/footprints/TestPoint.pretty/"
        "TestPoint_Pad_D1.0mm.kicad_mod\n"
        + footprint_presence_script()
        + "for case in fault control; do\n"
        "  for run in first repeat; do\n"
        "    kicad-cli sch export netlist --format kicadxml "
        '      --output "/output/${case}.${run}.netlist.xml" '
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
        "HOME=/tmp/kicad-connector-inventory-fixtures",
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
        "connector-inventory-fixture/native-export",
        "START",
        project=project,
        kicad_version=config.kicad_version,
        image=pinned,
    )
    command = run_command(root, argv, timeout=600)
    write_model(scratch / "native.command.json", command)
    if command.returncode != 0 or command.error is not None:
        log.event(
            "connector-inventory-fixture/native-export",
            "FAIL",
            project=project,
            kicad_version=config.kicad_version,
            image=pinned,
            command_receipt=(scratch / "native.command.json").relative_to(root).as_posix(),
            error=command.stderr or command.error or f"exit {command.returncode}",
        )
        raise ValueError(
            f"Native connector inventory export failed: {command.stderr or command.error}"
        )

    if any(
        digest(fixture_root / f"{case}.kicad_sch") != source_hashes[case]
        or digest(inputs / f"{case}.kicad_sch") != source_hashes[case]
        for case in cases
    ):
        raise ValueError("Synthetic connector inventory source changed during native export")

    normalized_hashes: dict[tuple[str, str], str] = {}
    netlist_hashes: dict[tuple[str, str], str] = {}
    reports: dict[tuple[str, str], ConnectorCoverageReport] = {}
    open_passive_inventory_pins: dict[tuple[str, str], tuple[str, ...]] = {}
    footprint_power_input_candidates: dict[tuple[str, str], tuple[Candidate, ...]] = {}
    footprint_power_output_candidates: dict[tuple[str, str], tuple[Candidate, ...]] = {}
    footprint_signal_candidates: dict[tuple[str, str], tuple[Candidate, ...]] = {}
    footprint_passive_candidates: dict[tuple[str, str], tuple[Candidate, ...]] = {}
    for case in cases:
        for run in ("first", "repeat"):
            netlist_path = output / f"{case}.{run}.netlist.xml"
            if not netlist_path.is_file():
                raise ValueError(f"Native connector inventory fixture omitted {netlist_path.name}")
            netlist_hashes[(case, run)] = digest(netlist_path)
            observed = read_netlist(netlist_path)
            normalized = json.dumps(
                observed.model_dump(mode="json"),
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
            ).encode("utf-8")
            normalized_hashes[(case, run)] = hashlib.sha256(normalized).hexdigest()

            if case == "fault":
                if observed.component_symbols.get("U7") != "Connector_Generic:Conn_01x02":
                    raise ValueError(
                        "Native netlist did not retain the standard connector library identity "
                        "under reference U7"
                    )
                if (
                    observed.component_symbols.get("A7") != "Vendor:ExternalPort"
                    or observed.components.get("A7") is None
                    or observed.components["A7"].footprint
                    != "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical"
                ):
                    raise ValueError(
                        "Native netlist did not retain the custom connector's standard "
                        "footprint identity under reference A7"
                    )
                if (
                    observed.component_symbols.get("A8") != "Vendor:ExternalPort"
                    or observed.components.get("A8") is None
                    or observed.components["A8"].footprint
                    != "TerminalBlock_Phoenix:"
                    "TerminalBlock_Phoenix_MKDS-1,5-2_1x02_P5.00mm_Horizontal"
                ):
                    raise ValueError(
                        "Native netlist did not retain the terminal-block footprint identity "
                        "under reference A8"
                    )
                if (
                    observed.component_symbols.get("A9") != "Vendor:DirectionalPort"
                    or observed.components.get("A9") is None
                    or observed.components["A9"].footprint
                    != "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical"
                ):
                    raise ValueError(
                        "Native netlist did not retain the directional connector's standard "
                        "footprint identity under reference A9"
                    )
                if (
                    observed.components.get("U8") is None
                    or observed.components["U8"].footprint != "TestPoint:TestPoint_Pad_D1.0mm"
                ):
                    raise ValueError(
                        "Native netlist did not retain the test-point footprint control"
                    )
                inventory_review = None
                connector_reviews = ()
            else:
                if observed.component_symbols.get("U8") != "Connector:TestPoint_Alt":
                    raise ValueError(
                        "Native netlist did not retain the test-point control identity"
                    )
                if (
                    observed.components.get("U8") is None
                    or observed.components["U8"].footprint != "TestPoint:TestPoint_Pad_D1.0mm"
                ):
                    raise ValueError(
                        "Native netlist did not retain the test-point footprint control"
                    )
                inventory_review = ConnectorInventoryReview(
                    basis="Synthetic control reviewed its complete symbol inventory"
                )
                connector_reviews = reviewed_local_contact_components()

            candidates = connector_candidate_references(observed)
            expected_candidates = ("U7",) if case == "fault" else ()
            if candidates != expected_candidates:
                raise ValueError(
                    f"Native connector inventory {case} candidates differ: "
                    f"expected {expected_candidates}, observed {candidates}"
                )
            reports[(case, run)] = evaluate_connector_coverage(
                observed,
                (),
                connector_reviews,
                inventory_review=inventory_review,
                netlist_sha256=normalized_hashes[(case, run)],
            )
            open_passive_inventory_pins[(case, run)] = (
                validate_open_passive_connector_inventory_pins(
                    case,
                    reports[(case, run)],
                )
            )
            validate_contact_family_native_evidence(
                case,
                observed,
                reports[(case, run)],
            )
            footprint_power_input_candidates[(case, run)] = (
                unconnected_footprint_only_power_input_candidates(
                    observed,
                    reports[(case, run)],
                    netlist_sha256=normalized_hashes[(case, run)],
                )
            )
            footprint_power_output_candidates[(case, run)] = (
                unconnected_footprint_only_power_output_candidates(
                    observed,
                    reports[(case, run)],
                    netlist_sha256=normalized_hashes[(case, run)],
                )
            )
            footprint_signal_candidates[(case, run)] = (
                unconnected_footprint_only_directional_signal_candidates(
                    observed,
                    reports[(case, run)],
                    netlist_sha256=normalized_hashes[(case, run)],
                )
            )
            footprint_passive_candidates[(case, run)] = (
                unconnected_footprint_only_passive_candidates(
                    observed,
                    reports[(case, run)],
                    netlist_sha256=normalized_hashes[(case, run)],
                )
            )
            expected_open_pins = ("A7.1",) if case == "fault" else ()
            observed_open_pins = tuple(
                candidate.subject.split(":", 1)[0]
                for candidate in footprint_power_input_candidates[(case, run)]
            )
            if observed_open_pins != expected_open_pins:
                raise ValueError(
                    f"Native footprint-only open power-input {case} candidates differ: "
                    f"expected {expected_open_pins}, observed {observed_open_pins}"
                )
            expected_open_output_pins = ("A7.2",) if case == "fault" else ()
            observed_open_output_pins = tuple(
                candidate.subject.split(":", 1)[0]
                for candidate in footprint_power_output_candidates[(case, run)]
            )
            if observed_open_output_pins != expected_open_output_pins:
                raise ValueError(
                    f"Native footprint-only open power-output {case} candidates differ: "
                    f"expected {expected_open_output_pins}, observed {observed_open_output_pins}"
                )
            expected_open_signal_pins = ("A9.1", "A9.2") if case == "fault" else ()
            observed_open_signal_pins = tuple(
                candidate.subject.split(":", 1)[0]
                for candidate in footprint_signal_candidates[(case, run)]
            )
            if observed_open_signal_pins != expected_open_signal_pins:
                raise ValueError(
                    f"Native footprint-only open directional-signal {case} candidates differ: "
                    f"expected {expected_open_signal_pins}, observed {observed_open_signal_pins}"
                )
            expected_open_passive_pins = ("A9.3",) if case == "fault" else ()
            observed_open_passive_pins = tuple(
                candidate.subject.split(":", 1)[0]
                for candidate in footprint_passive_candidates[(case, run)]
            )
            if observed_open_passive_pins != expected_open_passive_pins:
                raise ValueError(
                    f"Native footprint-only open passive-pin {case} candidates differ: "
                    f"expected {expected_open_passive_pins}, observed {observed_open_passive_pins}"
                )
            if case == "fault" and (
                "A8.1" not in {pin for pins in observed.nets.values() for pin in pins}
                or observed.pin_electrical_types.get("A7.1") != "power_in"
                or observed.pin_electrical_types.get("A7.2") != "power_out"
                or "A7.2" in {pin for pins in observed.nets.values() for pin in pins}
                or observed.pin_electrical_types.get("A9.1") != "input"
                or observed.pin_electrical_types.get("A9.2") != "bidirectional"
                or observed.pin_electrical_types.get("A9.3") != "passive"
                or {"A9.1", "A9.2", "A9.3"}.intersection(
                    pin for pins in observed.nets.values() for pin in pins
                )
            ):
                raise ValueError(
                    "Native connector fixture lost its connected A8.1 control, "
                    "open A7.1 power_in, open A7.2 power_out, or A9 directional signal-pin evidence"
                )

    for case in cases:
        if normalized_hashes[(case, "first")] != normalized_hashes[(case, "repeat")]:
            raise ValueError(
                f"Native connector inventory {case} netlists differ after normalization"
            )
        report = reports[(case, "first")]
        repeat_report = reports[(case, "repeat")]
        if (
            report.netlist_sha256 != normalized_hashes[(case, "first")]
            or repeat_report.netlist_sha256 != normalized_hashes[(case, "repeat")]
        ):
            raise ValueError(f"Native connector inventory {case} coverage is not netlist-bound")
        if report != repeat_report:
            raise ValueError(f"Native connector inventory {case} coverage report is not repeatable")
        if report.netlist_sha256 is None:
            raise ValueError(f"Native connector inventory {case} coverage has no netlist identity")
        expected_status = "UNDECLARED" if case == "fault" else "COMPLETE"
        if report.status != expected_status:
            raise ValueError(
                f"Native connector inventory {case} expected {expected_status}, got {report.status}"
            )
        expected_coverage_candidates = (
            ("A7", "A8", "A9", "BAT1", "DS1", "JP1", "U7", "U9")
            if case == "fault"
            else ("BAT1", "DS1", "JP1", "U9")
        )
        coverage_candidates = tuple(entry.reference for entry in report.entries)
        if coverage_candidates != expected_coverage_candidates:
            raise ValueError(
                f"Native connector inventory {case} coverage candidates differ: "
                f"expected {expected_coverage_candidates}, observed {coverage_candidates}"
            )
        if case == "fault":
            footprint_evidence = {
                entry.reference: entry.footprint_candidate_evidence for entry in report.entries
            }
            a7_evidence = footprint_evidence.get("A7")
            if (
                a7_evidence is None
                or a7_evidence.library != "Connector_PinHeader_2.54mm"
                or a7_evidence.footprint != "PinHeader_1x02_P2.54mm_Vertical"
            ):
                raise ValueError("Native coverage omitted source-bound A7 footprint evidence")
            a8_evidence = footprint_evidence.get("A8")
            if (
                a8_evidence is None
                or a8_evidence.library != "TerminalBlock_Phoenix"
                or a8_evidence.footprint
                != "TerminalBlock_Phoenix_MKDS-1,5-2_1x02_P5.00mm_Horizontal"
            ):
                raise ValueError("Native coverage omitted source-bound A8 footprint evidence")
        report_path = scratch / f"{case}.coverage.json"
        write_model(report_path, report)
        log.event(
            f"connector-inventory-fixture/{case}",
            "PASS",
            project=project,
            kicad_version=config.kicad_version,
            image=pinned,
            source_sha256=source_hashes[case],
            netlist_sha256=netlist_hashes[(case, "first")],
            repeat_netlist_sha256=netlist_hashes[(case, "repeat")],
            normalized_netlist_sha256=normalized_hashes[(case, "first")],
            repeat_normalized_netlist_sha256=normalized_hashes[(case, "repeat")],
            coverage_netlist_sha256=report.netlist_sha256,
            coverage_sha256=digest(report_path),
            coverage_status=report.status,
            candidate_references=",".join(item.reference for item in report.entries) or "none",
            repeatable="true",
            repeatability_basis="normalized_native_netlist_and_connector_coverage_report",
            command_receipt=(scratch / "native.command.json").relative_to(root).as_posix(),
            footprint_only_power_input_candidate_pins=",".join(
                candidate.subject.split(":", 1)[0]
                for candidate in footprint_power_input_candidates[(case, "first")]
            )
            or "none",
            footprint_only_power_input_footprint=(
                footprint_power_input_candidates[(case, "first")][0].evidence.get(
                    "candidate_footprint", ("none",)
                )[0]
                if footprint_power_input_candidates[(case, "first")]
                else "none"
            ),
            footprint_only_power_output_candidate_pins=",".join(
                candidate.subject.split(":", 1)[0]
                for candidate in footprint_power_output_candidates[(case, "first")]
            )
            or "none",
            footprint_only_power_output_footprint=(
                footprint_power_output_candidates[(case, "first")][0].evidence.get(
                    "candidate_footprint", ("none",)
                )[0]
                if footprint_power_output_candidates[(case, "first")]
                else "none"
            ),
            footprint_only_directional_signal_candidate_pins=",".join(
                candidate.subject.split(":", 1)[0]
                for candidate in footprint_signal_candidates[(case, "first")]
            )
            or "none",
            footprint_only_directional_signal_footprint=(
                footprint_signal_candidates[(case, "first")][0].evidence.get(
                    "candidate_footprint", ("none",)
                )[0]
                if footprint_signal_candidates[(case, "first")]
                else "none"
            ),
            footprint_only_passive_candidate_pins=",".join(
                candidate.subject.split(":", 1)[0]
                for candidate in footprint_passive_candidates[(case, "first")]
            )
            or "none",
            footprint_only_passive_footprint=(
                footprint_passive_candidates[(case, "first")][0].evidence.get(
                    "candidate_footprint", ("none",)
                )[0]
                if footprint_passive_candidates[(case, "first")]
                else "none"
            ),
            recognized_connector_open_passive_inventory_pins=(
                ",".join(open_passive_inventory_pins[(case, "first")]) or "none"
            ),
        )
    log.event(
        "connector-inventory-fixture/native-export",
        "PASS",
        project=project,
        kicad_version=config.kicad_version,
        image=pinned,
        source_hashes=",".join(f"{case}:{source_hashes[case]}" for case in cases),
        command_receipt=(scratch / "native.command.json").relative_to(root).as_posix(),
    )
