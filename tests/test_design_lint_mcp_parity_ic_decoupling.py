"""CLI/MCP parity for project-mapped IC decoupling minimums."""

from __future__ import annotations

import pytest

pytestmark = [
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.power_lint,
]

import xml.etree.ElementTree as ET

from mcp import Client

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.ic_capacitance_bounds import IcCapacitanceBounds
from kicad_tooling.hwrepo.ic_capacitor_voltage_envelope import IcCapacitorVoltageEnvelope
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    ComponentIdentity,
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
    DesignLintPolicy,
    DesignLintReport,
    ProjectManifest,
    ProjectTestContract,
    ValidationSummary,
)
from tests.design_lint_fixtures.ic_decoupling import ic_decoupling_map
from tests.mcp_parity_support import McpParityHarness, run_mcp_parity

RULE_ID = "power.ic_decoupling_below_project_minimum"


class _DesignLintMcpParityIcDecouplingCases(McpParityHarness):
    async def _case_test_ic_decoupling_review_matches_between_cli_and_mcp(self) -> None:
        """Compare exact-minimum control and below-minimum fault across both adapters."""
        native = self.native_evidence()
        netlist = native.parent / "netlist.xml"

        def write_netlist(
            capacitor_value: str, part_id: str | None = None, ic_part_id: str | None = None
        ) -> None:
            root = ET.Element("export")
            components = ET.SubElement(root, "components")
            for reference, value, footprint, library, part in (
                ("U1", "Synthetic IC", "Synthetic:QFN", "Synthetic", "Logic"),
                ("C1", capacitor_value, "Synthetic:0603", "Device", "C"),
            ):
                component = ET.SubElement(components, "comp", ref=reference)
                ET.SubElement(component, "value").text = value
                ET.SubElement(component, "footprint").text = footprint
                ET.SubElement(component, "libsource", lib=library, part=part)
                identity = part_id if reference == "C1" else ic_part_id
                if identity is not None:
                    fields = ET.SubElement(component, "fields")
                    ET.SubElement(fields, "field", name="PART_ID").text = identity

            libparts = ET.SubElement(root, "libparts")
            for library, part, pins in (
                ("Synthetic", "Logic", (("1", "VDD", "power_in"), ("2", "GND", "passive"))),
                ("Device", "C", (("1", "1", "passive"), ("2", "2", "passive"))),
            ):
                libpart = ET.SubElement(libparts, "libpart", lib=library, part=part)
                pin_container = ET.SubElement(libpart, "pins")
                for number, name, electrical_type in pins:
                    ET.SubElement(
                        pin_container,
                        "pin",
                        num=number,
                        name=name,
                        type=electrical_type,
                    )

            nets = ET.SubElement(root, "nets")
            for name, pins in (
                ("+3V3", (("U1", "1"), ("C1", "1"))),
                ("GND", (("U1", "2"), ("C1", "2"))),
            ):
                net = ET.SubElement(nets, "net", name=name)
                for reference, number in pins:
                    ET.SubElement(net, "node", ref=reference, pin=number)
            netlist.write_text(ET.tostring(root, encoding="unicode"), encoding="utf-8")
            summary = read_model(native, ValidationSummary)
            write_model(
                native,
                summary.model_copy(
                    update={
                        "artifacts_sha256": {
                            **summary.artifacts_sha256,
                            "netlist.xml": digest(netlist),
                        }
                    }
                ),
            )

        manifest_path = self.island / "project.json"
        manifest = read_model(manifest_path, ProjectManifest)
        write_model(
            manifest_path,
            manifest.model_copy(
                update={
                    "component_identity": ComponentIdentity(required=False, part_ids=()),
                    "interfaces": (),
                    "connector_reviews": (
                        ConnectorInterfaceReview(
                            reference="J1",
                            disposition="not_applicable",
                            basis="Synthetic parity case checks only the mapped decoupling minimum",
                        ),
                    ),
                    "connector_inventory_review": ConnectorInventoryReview(
                        basis="Synthetic parity fixture has no connector inventory requirement"
                    ),
                }
            ),
        )
        contract_path = self.island / "tests/contract.json"
        contract = read_model(contract_path, ProjectTestContract)
        mapping = ic_decoupling_map()
        (requirement,) = mapping.requirements
        (capacitor,) = requirement.capacitors
        mapping = mapping.model_copy(
            update={
                "requirements": (
                    requirement.model_copy(
                        update={
                            "capacitors": (
                                capacitor.model_copy(update={"retained_capacitance_fraction": 0.5}),
                            )
                        }
                    ),
                )
            }
        )
        write_model(
            contract_path,
            contract.model_copy(
                update={"design_lint": DesignLintPolicy(ic_decoupling_map=mapping)}
            ),
        )

        async with Client(create_server(self.root), mode="legacy") as client:
            for value, is_fault in (("200nF", False), ("100nF", True)):
                with self.subTest(value=value):
                    write_netlist(value)
                    cli = await self.cli(
                        "kicad_tooling.design_lint",
                        DesignLintReport,
                        "--project",
                        "controller",
                        "--native-summary",
                        str(native),
                        expected_exit=1,
                    )
                    mcp = await self.call(
                        client,
                        "inspect_design_lint",
                        DesignLintReport,
                        {
                            "project_id": "controller",
                            "native_summary": native.relative_to(self.root).as_posix(),
                        },
                    )
                    self.assertEqual(cli, mcp)
                    run = next(item for item in mcp.mapped_check_runs if item.rule_id == RULE_ID)
                    self.assertEqual(run.status, "EVALUATED")
                    self.assertEqual(run.finding_count, int(is_fault))
                    findings = [item for item in mcp.findings if item.rule_id == RULE_ID]
                    self.assertEqual(len(findings), int(is_fault))
                    if is_fault:
                        self.assertIn("effective_total_capacitance_pf", findings[0].evidence)
                    self.assertEqual(mcp.status, "REVIEW")

            bounded = mapping.model_copy(
                update={
                    "requirements": (
                        requirement.model_copy(
                            update={
                                "capacitors": (
                                    capacitor.model_copy(
                                        update={
                                            "capacitance_bounds": IcCapacitanceBounds(
                                                tolerance_fraction=0.9,
                                                bias_fraction=0.5,
                                                temperature_fraction=0.8,
                                                basis="Synthetic sequential operating bounds",
                                            )
                                        }
                                    ),
                                )
                            }
                        ),
                    )
                }
            )
            write_model(
                contract_path,
                contract.model_copy(
                    update={"design_lint": DesignLintPolicy(ic_decoupling_map=bounded)}
                ),
            )
            for value, fault in (("300nF", False), ("250nF", True)):
                write_netlist(value)
                cli = await self.cli(
                    "kicad_tooling.design_lint",
                    DesignLintReport,
                    "--project",
                    "controller",
                    "--native-summary",
                    str(native),
                    expected_exit=1,
                )
                mcp = await self.call(
                    client,
                    "inspect_design_lint",
                    DesignLintReport,
                    {
                        "project_id": "controller",
                        "native_summary": native.relative_to(self.root).as_posix(),
                    },
                )
                self.assertEqual(cli, mcp)
                findings = [item for item in mcp.findings if item.rule_id == RULE_ID]
                self.assertEqual(len(findings), int(fault))
                if fault:
                    self.assertIn("capacitance_bounds_C1", findings[0].evidence)

            identified = requirement.model_copy(
                update={
                    "capacitors": (capacitor.model_copy(update={"expected_part_id": "CAP-100N"}),)
                }
            )
            write_model(
                contract_path,
                contract.model_copy(
                    update={
                        "design_lint": DesignLintPolicy(
                            ic_decoupling_map=mapping.model_copy(
                                update={"requirements": (identified,)}
                            )
                        )
                    }
                ),
            )
            for part_id, fault in (("CAP-100N", False), ("CAP-OTHER", True), (None, True)):
                write_netlist("200nF", part_id)
                cli = await self.cli(
                    "kicad_tooling.design_lint",
                    DesignLintReport,
                    "--project",
                    "controller",
                    "--native-summary",
                    str(native),
                    expected_exit=1,
                )
                mcp = await self.call(
                    client,
                    "inspect_design_lint",
                    DesignLintReport,
                    {
                        "project_id": "controller",
                        "native_summary": native.relative_to(self.root).as_posix(),
                    },
                )
                self.assertEqual(cli, mcp)
                findings = [item for item in mcp.findings if item.rule_id == RULE_ID]
                self.assertEqual(len(findings), int(fault))
                if fault:
                    self.assertIn("PART_ID", str(findings[0].evidence))

            identified_ic = requirement.model_copy(update={"expected_ic_part_id": "IC-123"})
            write_model(
                contract_path,
                contract.model_copy(
                    update={
                        "design_lint": DesignLintPolicy(
                            ic_decoupling_map=mapping.model_copy(
                                update={"requirements": (identified_ic,)}
                            )
                        )
                    }
                ),
            )
            for ic_id, fault in (("IC-123", False), ("IC-OTHER", True), (None, True)):
                write_netlist("200nF", ic_part_id=ic_id)
                cli = await self.cli(
                    "kicad_tooling.design_lint",
                    DesignLintReport,
                    "--project",
                    "controller",
                    "--native-summary",
                    str(native),
                    expected_exit=1,
                )
                mcp = await self.call(
                    client,
                    "inspect_design_lint",
                    DesignLintReport,
                    {
                        "project_id": "controller",
                        "native_summary": native.relative_to(self.root).as_posix(),
                    },
                )
                self.assertEqual(cli, mcp)
                findings = [item for item in mcp.findings if item.rule_id == RULE_ID]
                self.assertEqual(len(findings), int(fault))
                if fault:
                    self.assertIn("U1 PART_ID", str(findings[0].evidence))

            for stress, fault in ((5.0, False), (5.01, True)):
                envelope = IcCapacitorVoltageEnvelope(
                    rated_working_voltage_v=10,
                    maximum_expected_voltage_v=stress,
                    maximum_utilization_fraction=0.5,
                    rating_basis="Synthetic working rating",
                    stress_basis="Synthetic maximum differential voltage",
                )
                cap = capacitor.model_copy(
                    update={"expected_part_id": "CAP-100N", "voltage_envelope": envelope}
                )
                mapped = requirement.model_copy(update={"capacitors": (cap,)})
                write_model(
                    contract_path,
                    contract.model_copy(
                        update={
                            "design_lint": DesignLintPolicy(
                                ic_decoupling_map=mapping.model_copy(
                                    update={"requirements": (mapped,)}
                                )
                            )
                        }
                    ),
                )
                write_netlist("200nF", "CAP-100N")
                cli = await self.cli(
                    "kicad_tooling.design_lint",
                    DesignLintReport,
                    "--project",
                    "controller",
                    "--native-summary",
                    str(native),
                    expected_exit=1,
                )
                mcp = await self.call(
                    client,
                    "inspect_design_lint",
                    DesignLintReport,
                    {
                        "project_id": "controller",
                        "native_summary": native.relative_to(self.root).as_posix(),
                    },
                )
                self.assertEqual(cli, mcp)
                findings = [item for item in mcp.findings if item.rule_id == RULE_ID]
                self.assertEqual(len(findings), int(fault))
                if fault:
                    self.assertIn("voltage_envelope_C1", findings[0].evidence)

            for function, fault in (("VDD", False), ("VDDIO", True)):
                mapped = requirement.model_copy(update={"expected_power_function": function})
                write_model(
                    contract_path,
                    contract.model_copy(
                        update={
                            "design_lint": DesignLintPolicy(
                                ic_decoupling_map=mapping.model_copy(
                                    update={"requirements": (mapped,)}
                                )
                            )
                        }
                    ),
                )
                write_netlist("200nF")
                cli = await self.cli(
                    "kicad_tooling.design_lint",
                    DesignLintReport,
                    "--project",
                    "controller",
                    "--native-summary",
                    str(native),
                    expected_exit=1,
                )
                mcp = await self.call(
                    client,
                    "inspect_design_lint",
                    DesignLintReport,
                    {
                        "project_id": "controller",
                        "native_summary": native.relative_to(self.root).as_posix(),
                    },
                )
                self.assertEqual(cli, mcp)
                findings = [item for item in mcp.findings if item.rule_id == RULE_ID]
                self.assertEqual(len(findings), int(fault))
                if fault:
                    self.assertIn("U1.1 function", str(findings[0].evidence))

            for power_function, return_function, fault in (("1", "2", False), ("2", "1", True)):
                cap = capacitor.model_copy(
                    update={
                        "expected_power_function": power_function,
                        "expected_return_function": return_function,
                    }
                )
                mapped = requirement.model_copy(update={"capacitors": (cap,)})
                write_model(
                    contract_path,
                    contract.model_copy(
                        update={
                            "design_lint": DesignLintPolicy(
                                ic_decoupling_map=mapping.model_copy(
                                    update={"requirements": (mapped,)}
                                )
                            )
                        }
                    ),
                )
                write_netlist("200nF")
                cli = await self.cli(
                    "kicad_tooling.design_lint",
                    DesignLintReport,
                    "--project",
                    "controller",
                    "--native-summary",
                    str(native),
                    expected_exit=1,
                )
                mcp = await self.call(
                    client,
                    "inspect_design_lint",
                    DesignLintReport,
                    {
                        "project_id": "controller",
                        "native_summary": native.relative_to(self.root).as_posix(),
                    },
                )
                self.assertEqual(cli, mcp)
                findings = [item for item in mcp.findings if item.rule_id == RULE_ID]
                self.assertEqual(len(findings), int(fault))
                if fault:
                    self.assertIn("C1.1 function", str(findings[0].evidence))


def test_ic_decoupling_review_matches_between_cli_and_mcp() -> None:
    run_mcp_parity(
        _DesignLintMcpParityIcDecouplingCases,
        "_case_test_ic_decoupling_review_matches_between_cli_and_mcp",
    )
