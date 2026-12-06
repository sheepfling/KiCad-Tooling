"""Exact-version native fixtures for passive named connector supplies."""

from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

from .ci_hosted_support import HostedLog, tooling_checkout_root
from .hwrepo.connector_coverage import evaluate as evaluate_connector_coverage
from .hwrepo.connector_coverage_models import ConnectorInventoryReview
from .hwrepo.contract_coach import pinned_image, run_command
from .hwrepo.contracts import write_model
from .hwrepo.design_lint_connectors_unreviewed_passive_supply import (
    unreviewed_passive_supply_candidates,
)
from .hwrepo.electrical import selected_config
from .hwrepo.evidence import digest
from .hwrepo.model_primitives import Digest
from .hwrepo.native_report_parsing import read_netlist


def connector_unreviewed_passive_supply_fixture_lane(
    root: Path,
    *,
    project: str,
    image: str,
    log: HostedLog,
) -> None:
    """Verify native fault and qualified-sense control exports on pinned KiCad."""
    root = root.resolve()
    config = selected_config(root, project)
    if config.image != image:
        raise ValueError("Passive connector supply fixture image differs from its toolchain")
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        raise ValueError(
            f"Passive connector supply fixtures do not cover KiCad {config.kicad_version}"
        )

    fixture_root = (
        tooling_checkout_root() / "tests/fixtures/design_lint/generic-connector-passive-supply"
    )
    cases = {"fault": "fault.kicad_sch", "control": "control.kicad_sch"}
    source_hashes = {case: digest(fixture_root / filename) for case, filename in cases.items()}
    scratch = Path(
        tempfile.mkdtemp(prefix=f"connector-passive-supply-{project}-", dir=log.directory.resolve())
    )
    output = scratch / "output"
    output.mkdir()
    user: tuple[str, ...] = ()
    if sys.platform != "win32":
        user = ("--user", f"{os.getuid()}:{os.getgid()}")
    commands = [
        'mkdir -p "$HOME"\n',
        'actual="$(kicad-cli version)"\n',
        'printf "kicad_version=%s\\n" "$actual"\n',
        f'test "$actual" = "{config.kicad_version}"\n',
    ]
    for case, filename in cases.items():
        commands.append(
            "for run in first repeat; do kicad-cli sch export netlist "
            f'--format kicadxml --output "/output/{case}.${{run}}.netlist.xml" '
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
        "HOME=/tmp/kicad-connector-passive-supply",
        "-v",
        f"{fixture_root.resolve()}:/fixtures:ro",
        "-v",
        f"{output}:/output:rw",
        "-w",
        "/fixtures",
        "--entrypoint",
        "/bin/sh",
        pinned_image(config.image),
        "-ec",
        "".join(commands),
    )
    lane_name = "connector-passive-supply-fixture"
    log.event(
        f"{lane_name}/native-export",
        "START",
        project=project,
        kicad_version=config.kicad_version,
        image=pinned_image(config.image),
    )
    result = run_command(root, argv, timeout=600)
    write_model(scratch / "native.command.json", result)
    if result.returncode != 0 or result.error is not None:
        log.event(
            f"{lane_name}/native-export",
            "FAIL",
            project=project,
            kicad_version=config.kicad_version,
            image=pinned_image(config.image),
            error=result.stderr or result.error or f"exit {result.returncode}",
        )
        raise ValueError(
            f"Native passive connector supply fixture export failed: {result.stderr or result.error}"
        )

    log.event(
        f"{lane_name}/native-export",
        "PASS",
        project=project,
        kicad_version=config.kicad_version,
        image=pinned_image(config.image),
        source_hashes=",".join(f"{case}:{source_hashes[case]}" for case in cases),
        command_receipt=(scratch / "native.command.json").relative_to(root).as_posix(),
    )

    for case, function in (("fault", "VBUS"), ("control", "VBUS_SENSE")):
        normalized_hashes: list[str] = []
        finding_subjects: list[tuple[str, ...]] = []
        for run in ("first", "repeat"):
            netlist_path = output / f"{case}.{run}.netlist.xml"
            if not netlist_path.is_file():
                raise ValueError(f"Native passive connector export omitted {netlist_path.name}")
            observed = read_netlist(netlist_path)
            netlist_sha256: Digest = digest(netlist_path)
            expected_symbols = {
                "J1": "Lint:PassiveSupplyConnector",
                "J2": "Lint:PassiveSupplyConnector",
            }
            expected_assignments = {
                "J1.1": ("+5V",),
                "J1.2": ("GND",),
                "J2.1": ("+5V",),
                "J2.2": ("GND",),
            }
            assignments = {
                pin: tuple(sorted(net for net, pins in observed.nets.items() if pin in pins))
                for pin in expected_assignments
            }
            if (
                observed.component_symbols != expected_symbols
                or observed.component_pin_numbers != {"J1": ("1", "2"), "J2": ("1", "2")}
                or observed.pin_electrical_types.get("J1.1") != "passive"
                or observed.pin_electrical_types.get("J2.1") != "passive"
                or observed.pin_functions.get("J1.1") != function
                or observed.pin_functions.get("J2.1") != function
                or assignments != expected_assignments
            ):
                raise ValueError(
                    f"Native {case} pin inventory or assignment differs from the fixture contract"
                )

            inventory = ConnectorInventoryReview(
                basis="Synthetic native lane reviewed the complete connector inventory"
            )
            coverage = evaluate_connector_coverage(observed, (), (), inventory_review=inventory)
            candidates = unreviewed_passive_supply_candidates(observed, coverage, netlist_sha256)
            expected_subjects = (
                (
                    "J1.1: assigned passive supply contact is not in connector review",
                    "J2.1: assigned passive supply contact is not in connector review",
                )
                if case == "fault"
                else ()
            )
            actual_subjects = tuple(item.subject for item in candidates)
            if actual_subjects != expected_subjects:
                raise ValueError(
                    f"Native {case} expected passive supply findings {expected_subjects}; "
                    f"observed {actual_subjects}"
                )
            finding_subjects.append(actual_subjects)
            normalized_hashes.append(
                hashlib.sha256(
                    json.dumps(
                        observed.model_dump(mode="json"),
                        sort_keys=True,
                        separators=(",", ":"),
                        ensure_ascii=False,
                    ).encode("utf-8")
                ).hexdigest()
            )

        repeatable = normalized_hashes[0] == normalized_hashes[1]
        if not repeatable or finding_subjects[0] != finding_subjects[1]:
            raise ValueError(f"Native {case} passive connector supply result did not repeat")
        if digest(fixture_root / cases[case]) != source_hashes[case]:
            raise ValueError(f"Synthetic {case} source changed during native export")
        log.event(
            f"{lane_name}/{case}",
            "PASS",
            project=project,
            kicad_version=config.kicad_version,
            image=pinned_image(config.image),
            source_sha256=source_hashes[case],
            normalized_netlist_sha256=normalized_hashes[0],
            repeat_normalized_netlist_sha256=normalized_hashes[1],
            netlist_sha256=digest(output / f"{case}.first.netlist.xml"),
            repeat_netlist_sha256=digest(output / f"{case}.repeat.netlist.xml"),
            finding_count=len(finding_subjects[0]),
            repeatable=str(repeatable).lower(),
        )
