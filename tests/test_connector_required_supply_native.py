"""Verify exact supply contacts using pinned native KiCad exports."""

import hashlib
import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate as evaluate_coverage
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
    pytest.mark.power_lint,
    pytest.mark.return_path_lint,
]

FIXTURES = Path(__file__).parent / "fixtures/design_lint/cohort-mapped-connector-supplies"
SOURCE_HASHES = {
    "split-supply-fault": "0991c6df2403df88ff33d5c359b14487b6aa385023bd864573ce236478449213",
    "common-supply-control": "c45d390f138ebb9e440a1c6b0fea822f858ce9e31bfa229b28aaddc248adca3b",
}


@pytest.mark.design_lint_rule(rule_id="connector.return_distribution")
@pytest.mark.native_kicad
@pytest.mark.slow
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="Requires pinned native KiCad images",
)
@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_exact_supply_contacts(tmp_path: Path, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    result = execute_kicad_cli(image, ("kicad-cli", "version"), tmp_path, home_directory="version")
    assert result.returncode == 0 and result.stdout.strip() == version
    definitions: dict[str, tuple[tuple[str, ConnectorPinRole], ...]] = {
        "usb": (("4", "return"), ("1", "supply")),
        "serial": (("7", "return"), ("9", "supply")),
        "shield": (("1", "shield"),),
    }
    interfaces = {
        name: InterfaceRecord(
            id=name,
            revision="synthetic-1",
            pins=tuple(
                InterfacePin(
                    number=number,
                    signal=role,
                    role=role,
                    direction="passive",
                    voltage_domain="synthetic",
                    mating=role,
                    orientation="straight",
                    mechanical_clearance="synthetic",
                )
                for number, role in pins
            ),
        )
        for name, pins in definitions.items()
    }
    reviews = tuple(
        ConnectorInterfaceReview(
            reference=f"J{index}",
            disposition="interface",
            interface_id=name,
            basis="Synthetic reviewed connector pinout",
            pin_map={number: number for number, _ in pins},
        )
        for index, (name, pins) in enumerate(definitions.items(), 1)
    )
    requirements = ConnectorReturnDistributionMap(
        requirements=tuple(
            ConnectorReturnDistributionRequirement(
                id=name,
                interface_id=name,
                minimum_signal_pin_count=1,
                maximum_signal_to_return_ratio=1,
                required_supply_pin_nets={number: "COMMON_SUPPLY"},
                basis="Synthetic reviewed supply requires the common supply net",
            )
            for name, number in (("usb", "1"), ("serial", "9"))
        )
    )
    for case, expected in (
        ("common-supply-control", "BELOW_SCOPE"),
        ("split-supply-fault", "OUT_OF_RANGE"),
    ):
        source = (FIXTURES / f"{case}.kicad_sch").read_bytes()
        assert hashlib.sha256(source).hexdigest() == SOURCE_HASHES[case]
        schematic = tmp_path / f"{case}.kicad_sch"
        schematic.write_bytes(source)
        contracts: list[NetlistContract] = []
        for run in ("first", "repeat"):
            output = tmp_path / f"{case}.{run}.xml"
            result = execute_kicad_cli(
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
            assert result.returncode == 0, result.stderr
            contracts.append(read_netlist(output))
        assert contracts[0] == contracts[1]
        coverage = evaluate_coverage(
            contracts[0],
            tuple(interfaces),
            reviews,
            interfaces=interfaces,
            interface_catalog_path="catalog/synthetic.json",
            interface_catalog_sha256=hashlib.sha256(
                "".join(item.model_dump_json() for item in interfaces.values()).encode()
            ).hexdigest(),
            inventory_review=ConnectorInventoryReview(basis="Synthetic complete inventory"),
        )
        report = scan_connector_return_distribution_map(
            requirements, coverage, hashlib.sha256(output.read_bytes()).hexdigest(), contracts[0]
        )
        assert len(report.entries) == 2
        assert all(entry.status == expected for entry in report.entries)
        assert all(
            len(entry.supply_pin_net_mismatches) == int(expected == "OUT_OF_RANGE")
            for entry in report.entries
        )
        count_requirements = requirements.model_copy(
            update={
                "requirements": tuple(
                    item.model_copy(
                        update={
                            "required_supply_pin_nets": {},
                            "minimum_connected_supply_pins": 1,
                            "minimum_signal_pin_count": 1,
                        }
                    )
                    for item in requirements.requirements
                )
            }
        )
        counts = scan_connector_return_distribution_map(
            count_requirements,
            coverage,
            hashlib.sha256(output.read_bytes()).hexdigest(),
            contracts[0],
        )
        assert len(counts.entries) == 2
        assert all(len(entry.supply_observed_nets) == 1 for entry in counts.entries)
        rail_requirements = count_requirements.model_copy(
            update={
                "requirements": tuple(
                    item.model_copy(
                        update={
                            "minimum_connected_supply_pins": None,
                            "minimum_supply_pins_by_net": {"COMMON_SUPPLY": 1},
                        }
                    )
                    for item in count_requirements.requirements
                )
            }
        )
        rails = scan_connector_return_distribution_map(
            rail_requirements,
            coverage,
            hashlib.sha256(output.read_bytes()).hexdigest(),
            contracts[0],
        )
        assert all(
            entry.status
            == (
                "BELOW_SCOPE"
                if any("COMMON_SUPPLY" in nets for nets in entry.supply_observed_nets.values())
                else "OUT_OF_RANGE"
            )
            for entry in rails.entries
        )
        shared_requirements = count_requirements.model_copy(
            update={
                "requirements": tuple(
                    item.model_copy(
                        update={
                            "require_common_supply_net": True,
                            "require_shared_supply_net": True,
                            "shared_supply_group": "synthetic-rail",
                            "expected_supply_connectors": ("J1", "J2"),
                        }
                    )
                    for item in count_requirements.requirements
                )
            }
        )
        shared = scan_connector_return_distribution_map(
            shared_requirements,
            coverage,
            hashlib.sha256(output.read_bytes()).hexdigest(),
            contracts[0],
        )
        is_split = case == "split-supply-fault"
        assert all(
            entry.status == ("OUT_OF_RANGE" if is_split else "BELOW_SCOPE")
            for entry in shared.entries
        )
        assert all(entry.supply_peer_connectors == ("J1", "J2") for entry in shared.entries)
        assert all(
            entry.shared_supply_nets == (() if is_split else ("COMMON_SUPPLY",))
            for entry in shared.entries
        )
