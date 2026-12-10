"""CLI/MCP parity for reviewed connector-return requirements."""

from __future__ import annotations

import asyncio

import pytest

from kicad_tooling.hwrepo.connector_coverage_models import (
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
)
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.interface_catalog_models import (
    InterfacePin,
    InterfaceRecord,
    InterfacesCatalog,
)
from kicad_tooling.hwrepo.models import (
    ComponentContract,
    GroundDomain,
    GroundingAnalysis,
    NetlistContract,
)
from kicad_tooling.hwrepo.project_models import ProjectManifest
from tests.design_lint_fixtures.connector_return_cases import return_case_contracts
from tests.electrical_parity_support import parity_harness  # noqa: F401
from tests.electrical_simulation_support import ISLAND

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


async def _run_db9_grounding_requirement_matrix(parity) -> None:
    parity.configured()
    netlists = return_case_contracts()
    all_returns = tuple(f"J{index}.{pin}" for index in range(1, 5) for pin in (7, 9))
    requirements = {
        "common": GroundingAnalysis(
            basis="Synthetic approved DB9 pinout requires all return contacts on one domain",
            domains=(GroundDomain(net="COMMON_RETURN", pins=all_returns),),
        ),
        "isolated": GroundingAnalysis(
            basis="Synthetic approved DB9 pinout requires one isolated domain per connector",
            domains=tuple(
                GroundDomain(net=f"RETURN_PORT_{index}", pins=(f"J{index}.7", f"J{index}.9"))
                for index in range(1, 5)
            ),
        ),
        "partial": GroundingAnalysis(
            basis="Synthetic partial pinout intentionally omits every DB9 pin 9",
            domains=(
                GroundDomain(
                    net="COMMON_RETURN",
                    pins=tuple(f"J{index}.7" for index in range(1, 5)),
                ),
            ),
        ),
    }
    cases = (
        ("split-against-common", True, "common", "FAIL"),
        ("common-against-common", False, "common", "PASS"),
        ("split-against-isolated", True, "isolated", "PASS"),
        ("common-against-isolated", False, "isolated", "FAIL"),
        ("partial-pin-coverage", False, "partial", "FAIL"),
    )

    for case_id, isolated_returns, requirement_id, expected_status in cases:
        observed = netlists["four-db9-fault" if isolated_returns else "four-db9-control"]
        parity.install_netlist_contract(observed, {"grounding": requirements[requirement_id]})

        cli_report, mcp_report, returncode = await parity.analyze_electrical(f"db9-{case_id}")
        expected_returncode = 0 if expected_status == "PASS" else 1
        assert returncode == expected_returncode
        for report in (cli_report, mcp_report):
            assert report.status == expected_status
            checks = {item.id: item for item in report.checks}
            assert checks["grounding/component-coverage"].status == "PASS"
            if requirement_id == "partial":
                assert checks["grounding/return-pin-coverage"].status == "FAIL"
            else:
                assert checks["grounding/return-pin-coverage"].status == "PASS"
            if requirement_id in {"common", "partial"}:
                assert checks["grounding/COMMON_RETURN"].status == expected_status
            else:
                for index in range(1, 5):
                    assert checks[f"grounding/RETURN_PORT_{index}"].status == expected_status
            if isolated_returns:
                review_status = "FAIL" if requirement_id == "common" else "PASS"
                assert checks["grounding/return-net-review"].status == review_status


def test_db9_grounding_requirement_matrix_matches_cli_and_mcp(parity) -> None:
    asyncio.run(_run_db9_grounding_requirement_matrix(parity))


async def _run_connector_return_coverage_parity(parity) -> None:
    parity.configured()
    interface = InterfaceRecord(
        id="synthetic-port",
        revision="fixture-1",
        pins=(
            InterfacePin(
                number="1",
                signal="RETURN_A",
                role="return",
                direction="passive",
                voltage_domain="synthetic return",
                mating="synthetic return",
                orientation="straight",
                mechanical_clearance="synthetic",
            ),
            InterfacePin(
                number="2",
                signal="RETURN_B",
                role="return",
                direction="passive",
                voltage_domain="synthetic return",
                mating="synthetic return",
                orientation="straight",
                mechanical_clearance="synthetic",
            ),
        ),
    )
    catalog = InterfacesCatalog(schema_version="1", interfaces=(interface,))
    for root in (parity.root, parity.mcp_root):
        write_model(root / "catalog/interfaces.json", catalog)
        manifest_path = root / ISLAND / "project.json"
        manifest = read_model(manifest_path, ProjectManifest)
        write_model(
            manifest_path,
            manifest.model_copy(
                update={
                    "interfaces": (interface.id,),
                    "connector_inventory_review": ConnectorInventoryReview(
                        basis="Synthetic connector inventory for CLI/MCP parity"
                    ),
                    "connector_reviews": (
                        ConnectorInterfaceReview(
                            reference="J1",
                            disposition="interface",
                            basis="Synthetic connector pinout for CLI/MCP parity",
                            interface_id=interface.id,
                            pin_map={"1": "7", "2": "9"},
                        ),
                    ),
                }
            ),
        )

    observed = NetlistContract(
        components={"J1": ComponentContract(value="Synthetic DB9", footprint="Synthetic:DB9")},
        nets={"COMMON_RETURN": ("J1.7", "J1.9")},
        component_symbols={"J1": "Synthetic:DB9"},
        component_pin_numbers={"J1": ("7", "9")},
        pin_functions={"J1.7": "Pin_7", "J1.9": "Pin_9"},
    )
    requirements = (
        (
            "complete",
            GroundingAnalysis(
                basis="Synthetic complete interface return grounding map",
                domains=(GroundDomain(net="COMMON_RETURN", pins=("J1.7", "J1.9")),),
                connector_return_scope="all_reviewed_connector_return_pins",
            ),
            "PASS",
        ),
        (
            "omitted-return",
            GroundingAnalysis(
                basis="Synthetic map omits one reviewed connector return pin",
                domains=(GroundDomain(net="COMMON_RETURN", pins=("J1.7",)),),
                connector_return_scope="all_reviewed_connector_return_pins",
            ),
            "FAIL",
        ),
    )
    for case_id, requirement, expected_status in requirements:
        parity.install_netlist_contract(observed, {"grounding": requirement})
        cli_report, mcp_report, returncode = await parity.analyze_electrical(
            f"connector-return-coverage-{case_id}"
        )
        assert returncode == (0 if expected_status == "PASS" else 1)
        for report in (cli_report, mcp_report):
            assert report.status == expected_status
            check = {item.id: item for item in report.checks}["grounding/connector-return-coverage"]
            assert check.status == expected_status
            if expected_status == "FAIL":
                assert "J1.9" in check.detail
            else:
                assert "All 2 source-reviewed connector return-role pins" in check.detail
                assert digest(parity.root / "catalog/interfaces.json") in check.detail


def test_connector_return_coverage_matches_cli_and_mcp(parity) -> None:
    asyncio.run(_run_connector_return_coverage_parity(parity))


async def _run_unclassified_pin_review_parity(parity) -> None:
    parity.configured()
    observed = NetlistContract(
        components={"J1": ComponentContract(value="Synthetic connector", footprint="")},
        nets={"RETURN_A": ("J1.7",), "SERIAL_RX": ("J1.9",)},
        component_symbols={"J1": "Synthetic:Port"},
        component_pin_numbers={"J1": ("7", "9")},
        pin_functions={"J1.7": "GND", "J1.9": "~"},
    )
    requirements = (
        (
            "unreviewed",
            GroundingAnalysis(
                basis="Synthetic return-bearing connector with an unnamed connected contact",
                domains=(GroundDomain(net="RETURN_A", pins=("J1.7",)),),
            ),
            "FAIL",
        ),
        (
            "reviewed-signal",
            GroundingAnalysis(
                basis="Synthetic return-bearing connector with an authored signal disposition",
                domains=(GroundDomain(net="RETURN_A", pins=("J1.7",)),),
                reviewed_unclassified_pins={
                    "J1.9": "SERIAL_RX is a signal; the native symbol omits its role"
                },
            ),
            "PASS",
        ),
    )

    for case_id, requirement, expected in requirements:
        parity.install_netlist_contract(observed, {"grounding": requirement})
        cli_report, mcp_report, returncode = await parity.analyze_electrical(
            f"unclassified-return-pin-{case_id}"
        )
        assert returncode == (0 if expected == "PASS" else 1)
        for report in (cli_report, mcp_report):
            assert report.status == expected
            checks = {item.id: item for item in report.checks}
            assert checks["grounding/return-component-pin-role-evidence"].status == expected


def test_unclassified_pin_review_matches_cli_and_mcp(parity) -> None:
    asyncio.run(_run_unclassified_pin_review_parity(parity))
