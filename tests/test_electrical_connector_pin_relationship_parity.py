"""CLI/MCP parity for authored connector pin relationships."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    ComponentContract,
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
    ElectricalAnalysisContract,
    ElectricalAnalysisReport,
    GroundDomain,
    InterfacePin,
    InterfaceRecord,
    InterfacesCatalog,
    NetlistContract,
    PinConnectivityAnalysis,
    PinRelationshipRule,
    ProjectManifest,
    ValidationSummary,
)
from tests.electrical_parity_support import parity_harness  # noqa: F401
from tests.electrical_simulation_support import ISLAND, PROJECT

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
    pytest.mark.return_path_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


async def _run_connector_pin_relationships_match_cli_and_mcp(parity) -> None:
    parity.configured(grounding=True)
    for root in (parity.root, parity.mcp_root):
        manifest_path = root / ISLAND / "project.json"
        manifest = read_model(manifest_path, ProjectManifest)
        write_model(
            manifest_path,
            manifest.model_copy(
                update={
                    "assurance_profile": "production",
                    "status": "engineering",
                    "connector_inventory_review": ConnectorInventoryReview(
                        basis="Synthetic production parity fixture has no external connector candidates."
                    ),
                }
            ),
        )
        contract_path = root / ISLAND / "tests/electrical.json"
        contract = read_model(contract_path, ElectricalAnalysisContract)
        grounding = contract.grounding
        assert grounding.mode == "required"
        grounding = grounding.model_copy(
            update={
                "domains": (
                    *contract.grounding.domains,
                    GroundDomain(net="GND", pins=("J1.9", "J2.9", "J3.9")),
                ),
                "exempt_components": {
                    **contract.grounding.exempt_components,
                    "J4": "Synthetic connector fixture has no reviewed ground pins",
                },
            }
        )
        pin_connectivity = PinConnectivityAnalysis(
            basis="Synthetic approved connector power pinout",
            scope="all_reviewed_connector_pins",
            rules=(
                PinRelationshipRule(
                    id="port-power",
                    basis="Three ports share the same supply rail",
                    topology="common_net",
                    pins=("J1.1", "J2.1", "J3.1"),
                    net="+5V",
                ),
                PinRelationshipRule(
                    id="unused-pin",
                    basis="Synthetic assembly leaves this optional connector pin unused",
                    topology="unconnected",
                    pins=("J4.2",),
                ),
            ),
        )
        write_model(
            contract_path,
            contract.model_copy(
                update={"grounding": grounding, "pin_connectivity": pin_connectivity}
            ),
        )
        native = root / "build/native/controller"
        netlist = native / "netlist.xml"
        observed = netlist.read_text(encoding="utf-8")
        observed = observed.replace(
            "</components>",
            '<comp ref="J1"><value>Test</value></comp>'
            '<comp ref="J2"><value>Test</value></comp>'
            '<comp ref="J3"><value>Test</value></comp>'
            '<comp ref="J4"><value>Test</value></comp></components>',
        ).replace(
            "</nets>",
            '<net name="GND"><node ref="J1" pin="9"/><node ref="J2" pin="9"/>'
            '<node ref="J3" pin="9"/></net>'
            '<net name="USB1_GND"><node ref="J1" pin="4"/></net>'
            '<net name="USB2_GND"><node ref="J2" pin="4"/></net>'
            '<net name="USB3_GND"><node ref="J3" pin="4"/></net>'
            '<net name="+5V"><node ref="J1" pin="1"/>'
            '<node ref="J2" pin="1"/></net>'
            '<net name="PORT3_PWR"><node ref="J3" pin="1"/></net></nets>',
        )
        netlist.write_text(observed, encoding="utf-8")
        summary_path = native / "summary.json"
        summary = read_model(summary_path, ValidationSummary)
        write_model(
            summary_path,
            summary.model_copy(
                update={
                    "artifacts_sha256": {
                        **summary.artifacts_sha256,
                        "netlist.xml": digest(netlist),
                    }
                }
            ),
        )
    summary = "build/native/controller/summary.json"
    process = await parity.cli(
        "kicad_tooling.electrical",
        "--project",
        PROJECT,
        "--native-summary",
        summary,
        "--output",
        "build/electrical/split-returns",
    )
    assert process.returncode == 1, process.stderr + process.stdout
    cli_report = ElectricalAnalysisReport.model_validate_json(process.stdout)
    async with Client(create_server(parity.mcp_root, allow_checks=True), mode="legacy") as client:
        result = await client.call_tool(
            "analyze_electrical",
            {
                "project_id": PROJECT,
                "view_id": "split-returns",
                "native_summary": summary,
            },
        )
    assert not result.is_error, result.content
    mcp_report = ElectricalAnalysisReport.model_validate_json(json.dumps(result.structured_content))
    assert cli_report.checks == mcp_report.checks
    for report in (cli_report, mcp_report):
        assert report.status == "FAIL"
        checks = {row.id: row for row in report.checks}
        assert checks["grounding/GND"].status == "PASS"
        assert checks["grounding/component-coverage"].status == "PASS"
        assert checks["grounding/return-net-review"].status == "FAIL"
        assert "J1.4" in checks["grounding/return-net-review"].detail
        assert "USB3_GND" in checks["grounding/return-net-review"].detail
        assert checks["pin-connectivity/port-power"].status == "FAIL"
        assert "J3.1" in checks["pin-connectivity/port-power"].detail
        unused_pin = checks["pin-connectivity/unused-pin"]
        assert unused_pin.status == "FAIL"
        assert "missing symbol pin inventory=['J4']" in unused_pin.detail
        connector_coverage = checks["pin-connectivity/connector-coverage"]
        assert connector_coverage.status == "PASS"
        assert "All 0 source-reviewed connector pins" in connector_coverage.detail


def test_connector_pin_relationships_match_cli_and_mcp_analysis(parity) -> None:
    asyncio.run(_run_connector_pin_relationships_match_cli_and_mcp(parity))


async def _run_required_pin_assignment_matches_cli_and_mcp(parity) -> None:

    parity.configured()
    requirement = PinConnectivityAnalysis(
        basis="Approved synthetic connector pinout requires both power contacts to be wired",
        rules=(
            PinRelationshipRule(
                id="assigned-power-contacts",
                basis="Each reviewed contact must have one net assignment",
                topology="assigned",
                pins=("J1.1", "J2.1"),
            ),
        ),
    )
    observed = NetlistContract(
        components={
            reference: ComponentContract(value="Synthetic power port", footprint="")
            for reference in ("J1", "J2")
        },
        nets={"PORT1_PWR": ("J1.1",)},
        component_symbols={"J1": "Synthetic:Port", "J2": "Synthetic:Port"},
        component_pin_numbers={"J1": ("1",), "J2": ("1",)},
    )
    parity.install_netlist_contract(observed, {"pin_connectivity": requirement})
    cli_report, mcp_report, returncode = await parity.analyze_electrical("required-pin-assignment")

    assert returncode == 1
    assert cli_report.checks == mcp_report.checks
    for report in (cli_report, mcp_report):
        check = next(
            item for item in report.checks if item.id == "pin-connectivity/assigned-power-contacts"
        )
        assert check.status == "FAIL"
        assert "J2.1" in check.detail


def test_required_pin_assignment_matches_cli_and_mcp(parity) -> None:
    asyncio.run(_run_required_pin_assignment_matches_cli_and_mcp(parity))


def _install_reviewed_two_pin_connectors(root: Path) -> tuple[str, str]:
    interface = InterfaceRecord(
        id="synthetic-power-port",
        revision="fixture-1",
        pins=(
            InterfacePin(
                number="1",
                signal="RETURN",
                direction="passive",
                voltage_domain="reference",
                mating="RETURN",
                orientation="straight",
                mechanical_clearance="synthetic parity fixture",
            ),
            InterfacePin(
                number="2",
                signal="SIGNAL",
                direction="bidirectional",
                voltage_domain="logic",
                mating="SIGNAL",
                orientation="straight",
                mechanical_clearance="synthetic parity fixture",
            ),
        ),
    )
    write_model(
        root / "catalog/interfaces.json",
        InterfacesCatalog(schema_version="1", interfaces=(interface,)),
    )
    manifest_path = root / ISLAND / "project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "assurance_profile": "production",
                "status": "engineering",
                "interfaces": (interface.id,),
                "connector_inventory_review": ConnectorInventoryReview(
                    basis="The synthetic fixture reviews both two-pin connector interfaces."
                ),
                "connector_reviews": tuple(
                    ConnectorInterfaceReview(
                        reference=reference,
                        disposition="interface",
                        basis="Synthetic exact two-pin port mapping.",
                        interface_id=interface.id,
                        pin_map={"1": "1", "2": "2"},
                    )
                    for reference in ("J1", "J2")
                ),
            }
        ),
    )
    return manifest_path.relative_to(root).as_posix(), "catalog/interfaces.json"


def _reviewed_common_return_requirement(*, cover_all_pins: bool) -> PinConnectivityAnalysis:
    exceptions = {"J1.2": "Signal contact is covered by the interface pin review."}
    if cover_all_pins:
        exceptions["J2.2"] = "Signal contact is covered by the interface pin review."
    return PinConnectivityAnalysis(
        basis="Approved synthetic pinout requires a common connector return.",
        scope="all_reviewed_connector_pins",
        rules=(
            PinRelationshipRule(
                id="common-return",
                basis="Both external ports share the approved reference net.",
                topology="common_net",
                pins=("J1.1", "J2.1"),
                net="COMMON_REFERENCE",
            ),
        ),
        connector_pin_review_exceptions=exceptions,
    )


def _two_pin_connector_netlist(*, common_return: bool) -> NetlistContract:
    nets = {"SHARED_SIGNAL": ("J1.2", "J2.2")}
    if common_return:
        nets["COMMON_REFERENCE"] = ("J1.1", "J2.1")
    else:
        nets.update({"REFERENCE_A": ("J1.1",), "REFERENCE_B": ("J2.1",)})
    return NetlistContract(
        components={
            reference: ComponentContract(
                value="Synthetic two-pin port",
                footprint="Synthetic:Port",
            )
            for reference in ("J1", "J2")
        },
        nets=nets,
        component_symbols={reference: "Connector_Generic:Conn_01x02" for reference in ("J1", "J2")},
        component_pin_numbers={reference: ("1", "2") for reference in ("J1", "J2")},
        pin_functions={
            f"{reference}.{number}": function
            for reference in ("J1", "J2")
            for number, function in (("1", "GND"), ("2", "SIGNAL"))
        },
    )


async def _run_production_connector_coverage_matches_cli_and_mcp(parity) -> None:
    parity.configured()
    source_paths = {
        root: _install_reviewed_two_pin_connectors(root) for root in (parity.root, parity.mcp_root)
    }

    async def compare(
        view_id: str,
        *,
        common_return: bool,
        cover_all_pins: bool,
        return_status: str,
        coverage_status: str,
    ) -> None:
        parity.install_netlist_contract(
            _two_pin_connector_netlist(common_return=common_return),
            {
                "pin_connectivity": _reviewed_common_return_requirement(
                    cover_all_pins=cover_all_pins
                )
            },
        )
        cli_report, mcp_report, returncode = await parity.analyze_electrical(view_id)
        expected_return_code = 0 if return_status == "PASS" and coverage_status == "PASS" else 1
        assert returncode == expected_return_code
        assert cli_report.checks == mcp_report.checks
        checks = {item.id: item for item in cli_report.checks}
        assert checks["pin-connectivity/common-return"].status == return_status
        coverage = checks["pin-connectivity/connector-coverage"]
        assert coverage.status == coverage_status
        manifest_path, catalog_path = source_paths[parity.root]
        assert f"project manifest sha256={digest(parity.root / manifest_path)}" in coverage.detail
        assert (
            f"interface catalog {catalog_path} sha256={digest(parity.root / catalog_path)}"
            in coverage.detail
        )
        if coverage_status == "PASS":
            assert "All 4 source-reviewed connector pins" in coverage.detail
        else:
            assert "J2.2" in coverage.detail

    await compare(
        "connector-coverage-split-return",
        common_return=False,
        cover_all_pins=True,
        return_status="FAIL",
        coverage_status="PASS",
    )
    await compare(
        "connector-coverage-common-return-control",
        common_return=True,
        cover_all_pins=True,
        return_status="PASS",
        coverage_status="PASS",
    )
    await compare(
        "connector-coverage-omitted-pin-requirement",
        common_return=True,
        cover_all_pins=False,
        return_status="PASS",
        coverage_status="FAIL",
    )


def test_production_connector_coverage_matches_cli_and_mcp(parity) -> None:
    asyncio.run(_run_production_connector_coverage_matches_cli_and_mcp(parity))
