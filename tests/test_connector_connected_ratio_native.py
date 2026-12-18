"""Verify connected-return ratios against pinned native schematic exports."""

import hashlib
import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate as connector_coverage
from kicad_tooling.hwrepo.connector_coverage_models import (
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
)
from kicad_tooling.hwrepo.connector_peer_pin_models import ConnectorPinRole
from kicad_tooling.hwrepo.connector_return_distribution import (
    scan_connector_return_distribution_map,
)
from kicad_tooling.hwrepo.connector_return_distribution_models import (
    ConnectorReturnDistributionMap,
    ConnectorReturnDistributionRequirement,
)
from kicad_tooling.hwrepo.interface_catalog_models import InterfacePin, InterfaceRecord
from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
    pytest.mark.design_lint_rule(rule_id="connector.return_distribution"),
]

FIXTURES = (
    Path(__file__).parent
    / "fixtures/design_lint/connector-footprint-named-return-divergence-native"
)
HASHES = {
    "three-peer-control": "5115a6e1a0d4d50e162dbd67fff989918a893c7763f48a83866f346c8b74a7cf",
    "three-peer-open-return-fault": "87dee401fec65dc3d2a531346590743b8fdf24cfc3aea34c7ed2874da29d7df8",
}


@pytest.mark.native_kicad
@pytest.mark.slow
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="Requires pinned native KiCad images",
)
@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_connected_return_ratio(tmp_path: Path, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    command = execute_kicad_cli(image, ("kicad-cli", "version"), tmp_path, home_directory="version")
    assert command.returncode == 0 and command.stdout.strip() == version
    roles: tuple[tuple[int, ConnectorPinRole], ...] = ((1, "return"), (2, "signal"))
    interface = InterfaceRecord(
        id="synthetic-link",
        revision="synthetic-1",
        pins=tuple(
            InterfacePin(
                number=str(number),
                signal=role,
                role=role,
                direction="passive",
                voltage_domain="synthetic",
                mating=role,
                orientation="straight",
                mechanical_clearance="synthetic",
            )
            for number, role in roles
        ),
    )
    signal_interface = interface.model_copy(
        update={
            "pins": tuple(
                pin.model_copy(update={"role": "signal" if pin.number == "1" else "return"})
                for pin in interface.pins
            )
        }
    )
    reviews = tuple(
        ConnectorInterfaceReview(
            reference=f"J{number}",
            disposition="interface",
            interface_id=interface.id,
            basis="Synthetic contact roles",
            pin_map={"1": "1", "2": "2"},
        )
        for number in range(1, 4)
    )
    requirements = ConnectorReturnDistributionMap(
        requirements=(
            ConnectorReturnDistributionRequirement(
                id="connected-ratio",
                interface_id=interface.id,
                minimum_signal_pin_count=1,
                maximum_signal_to_return_ratio=1,
                count_connected_returns_for_ratio=True,
                basis="Synthetic ratio requires one connected return per signal",
            ),
        )
    )
    for case, digest in HASHES.items():
        source = (FIXTURES / f"{case}.kicad_sch").read_bytes()
        assert hashlib.sha256(source).hexdigest() == digest
        schematic = tmp_path / f"{case}.kicad_sch"
        schematic.write_bytes(source)
        exports: list[NetlistContract] = []
        for run in ("first", "repeat"):
            output = tmp_path / f"{case}-{run}.xml"
            command = execute_kicad_cli(
                image,
                (
                    "kicad-cli",
                    "sch",
                    "export",
                    "netlist",
                    "--format",
                    "kicadxml",
                    "-o",
                    str(output),
                    str(schematic),
                ),
                tmp_path,
                home_directory=f"{case}-{run}",
            )
            assert command.returncode == 0, command.stderr
            exports.append(read_netlist(output))
        assert exports[0] == exports[1]
        observed = exports[0]
        coverage = connector_coverage(
            observed,
            (interface.id,),
            reviews,
            interfaces={interface.id: interface},
            interface_catalog_path="catalog/synthetic.json",
            interface_catalog_sha256="f" * 64,
            inventory_review=ConnectorInventoryReview(basis="Synthetic complete inventory"),
        )
        report = scan_connector_return_distribution_map(
            requirements, coverage, hashlib.sha256(output.read_bytes()).hexdigest(), observed
        )
        assert len(report.entries) == 3
        for entry in report.entries:
            fault = case.endswith("fault") and entry.connector_reference == "J3"
            assert entry.status == ("OUT_OF_RANGE" if fault else "COMPLETE")
            assert entry.signal_to_return_ratio == (None if fault else 1)
            assert len(entry.connected_return_pins) == int(not fault)
        signal_coverage = connector_coverage(
            observed,
            (interface.id,),
            reviews,
            interfaces={interface.id: signal_interface},
            interface_catalog_path="catalog/synthetic.json",
            interface_catalog_sha256="f" * 64,
            inventory_review=ConnectorInventoryReview(basis="Synthetic complete inventory"),
        )
        signal_spec = requirements.requirements[0].model_copy(
            update={
                "minimum_connected_signal_pins": 1,
                "minimum_distinct_signal_nets": 1,
                "minimum_signal_pins_by_net": {"GND": 1},
                "required_signal_pin_nets": {"1": "GND"},
            }
        )
        signals = scan_connector_return_distribution_map(
            ConnectorReturnDistributionMap(requirements=(signal_spec,)),
            signal_coverage,
            hashlib.sha256(output.read_bytes()).hexdigest(),
            observed,
        )
        for entry in signals.entries:
            fault = case.endswith("fault") and entry.connector_reference == "J3"
            assert entry.status == ("OUT_OF_RANGE" if fault else "COMPLETE")
            assert entry.signal_observed_nets["1"] == (() if fault else ("GND",))
            assert bool(entry.signal_pin_net_mismatches) == fault

        distinct_spec = signal_spec.model_copy(update={"minimum_distinct_signal_nets": 2})
        distinct = scan_connector_return_distribution_map(
            ConnectorReturnDistributionMap(requirements=(distinct_spec,)),
            signal_coverage,
            hashlib.sha256(output.read_bytes()).hexdigest(),
            observed,
        )
        for entry in distinct.entries:
            assert entry.status == "OUT_OF_RANGE"
            assert any("Distinct signal nets" in issue for issue in entry.issues)
