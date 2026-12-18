"""Native source-bound cross-connector supply comparison."""

import hashlib
import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_connector_return_fixture_sources import (
    connector_return_fixture_sources,
)
from kicad_tooling.hwrepo.connector_coverage import evaluate as evaluate_coverage
from kicad_tooling.hwrepo.connector_coverage_models import (
    ConnectorCoverageReport,
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
)
from kicad_tooling.hwrepo.connector_mapped_cross_supply_domains import (
    mapped_cross_supply_domain_candidates,
)
from kicad_tooling.hwrepo.models import InterfacePin, InterfaceRecord
from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
]
RULE_ID = "connector.mapped_cross_supply_domain_split"
SOURCE_SHA256 = "5fca1911f8606113caf59836f7aaa6b72985e066909628b1e9021ea873bf9c27"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.native_kicad
@pytest.mark.slow
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="Native connector fixture lane",
)
@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_cross_supply_domain_fault_and_control(tmp_path: Path, version: str):
    root = Path(__file__).parent / "fixtures/design_lint"
    source = connector_return_fixture_sources(root)["mapped-cross-supply"]
    assert hashlib.sha256(source.read_bytes()).hexdigest() == SOURCE_SHA256
    local = tmp_path / "source"
    local.mkdir()
    schematic = local / source.name
    schematic.write_bytes(source.read_bytes())
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    native_version = execute_kicad_cli(
        image, ("kicad-cli", "version"), tmp_path, home_directory="version"
    )
    assert native_version.returncode == 0 and native_version.stdout.strip() == version
    contracts: list[NetlistContract] = []
    for run in ("first", "repeat"):
        output = tmp_path / f"{run}.xml"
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
                str(tmp_path / f"{run}.xml"),
                str(schematic),
            ),
            tmp_path,
            home_directory=f"export-{run}",
        )
        assert result.returncode == 0, result.stderr
        contracts.append(read_netlist(output))
    assert contracts[0] == contracts[1]
    observed = contracts[0]
    assert {"J1", "J2", "J3"} <= set(observed.complete_symbol_inventories)
    assert observed.pin_functions["J1.1"] == "REFERENCE_B"
    assert observed.pin_functions["J2.9"] == "REFERENCE_D"
    interfaces: dict[str, InterfaceRecord] = {}
    reviews: list[ConnectorInterfaceReview] = []
    for ref, numbers, target in (
        ("J1", ("1", "4"), "1"),
        ("J2", ("7", "9"), "9"),
        ("J3", ("1",), ""),
    ):
        interface = InterfaceRecord(
            id=f"port-{ref}",
            revision="synthetic-1",
            pins=tuple(
                InterfacePin(
                    number=n,
                    signal=f"CONTACT_{n}",
                    role="supply" if n == target else "other",
                    direction="passive",
                    voltage_domain="external-5v",
                    mating=f"CONTACT_{n}",
                    orientation="straight",
                    mechanical_clearance="synthetic",
                )
                for n in numbers
            ),
        )
        interfaces[interface.id] = interface
        reviews.append(
            ConnectorInterfaceReview(
                reference=ref,
                disposition="interface",
                basis="Synthetic reviewed pinout",
                interface_id=interface.id,
                pin_map={n: n for n in numbers},
            )
        )

    def coverage(separate: bool) -> ConnectorCoverageReport:
        maps = interfaces.copy()
        if separate:
            item = maps["port-J2"]
            maps["port-J2"] = item.model_copy(
                update={
                    "pins": tuple(
                        pin.model_copy(update={"voltage_domain": "isolated-5v"})
                        for pin in item.pins
                    )
                }
            )
        return evaluate_coverage(
            observed,
            tuple(maps),
            tuple(reviews),
            interfaces=maps,
            interface_catalog_path="catalog/interfaces.json",
            interface_catalog_sha256="c" * 64,
            inventory_review=ConnectorInventoryReview(
                basis="Synthetic complete inventory", require_complete_native_symbols=True
            ),
        )

    fault = mapped_cross_supply_domain_candidates(observed, coverage(False))
    assert coverage(False).status == "COMPLETE"
    assert len(fault) == 1
    assert fault[0].evidence["component_pin"] == ("J1.1", "J2.9")
    assert not mapped_cross_supply_domain_candidates(observed, coverage(True))
