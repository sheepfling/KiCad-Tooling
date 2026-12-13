"""CLI/MCP parity for the exact VREF native power-input review cue."""

from __future__ import annotations

import xml.etree.ElementTree as ET

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    ComponentIdentity,
    DesignLintPolicy,
    DesignLintReport,
    ProjectManifest,
    ProjectTestContract,
    ValidationSummary,
)
from tests.design_lint_fixtures.power_input_paths import RULE_ID
from tests.mcp_parity_support import McpParityHarness, run_mcp_parity

pytestmark = [
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.power_lint,
]


class _PowerReferenceInputParityCases(McpParityHarness):
    async def _case_test_exact_vref_input_review_parity(self) -> None:
        native = self.native_evidence()
        netlist = native.parent / "netlist.xml"

        def write_netlist(*, source_present: bool) -> None:
            root = ET.Element("export")
            components = ET.SubElement(root, "components")
            component_rows = [("U1", "Synthetic reference load", "ReferenceLoad")]
            if source_present:
                component_rows.append(("P1", "Synthetic source marker", "PowerAnchor"))
            for reference, value, part in component_rows:
                comp = ET.SubElement(components, "comp", ref=reference)
                ET.SubElement(comp, "value").text = value
                ET.SubElement(comp, "footprint").text = "Synthetic:IC"
                ET.SubElement(comp, "libsource", lib="Synthetic", part=part)
            libparts = ET.SubElement(root, "libparts")
            load = ET.SubElement(libparts, "libpart", lib="Synthetic", part="ReferenceLoad")
            load_pins = ET.SubElement(load, "pins")
            ET.SubElement(load_pins, "pin", num="1", name="REF", type="power_in")
            if source_present:
                source = ET.SubElement(libparts, "libpart", lib="Synthetic", part="PowerAnchor")
                source_pins = ET.SubElement(source, "pins")
                ET.SubElement(source_pins, "pin", num="1", name="VOUT", type="power_out")
            nets = ET.SubElement(root, "nets")
            vref = ET.SubElement(nets, "net", name="VREF")
            ET.SubElement(vref, "node", ref="U1", pin="1")
            if source_present:
                ET.SubElement(vref, "node", ref="P1", pin="1")
            netlist.write_bytes(ET.tostring(root, encoding="utf-8"))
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
                    "connector_reviews": (),
                }
            ),
        )
        contract_path = self.island / "tests/contract.json"
        contract = read_model(contract_path, ProjectTestContract)
        write_model(contract_path, contract.model_copy(update={"design_lint": DesignLintPolicy()}))

        async with Client(create_server(self.root), mode="legacy") as client:
            for source_present in (False, True):
                with self.subTest(source_present=source_present):
                    write_netlist(source_present=source_present)
                    process = await self.cli_process(
                        "kicad_tooling.design_lint",
                        "--project",
                        "controller",
                        "--native-summary",
                        str(native),
                    )
                    cli = DesignLintReport.model_validate_json(process.stdout)
                    self.assertIn(cli.status, {"PASS", "REVIEW"})
                    self.assertEqual(process.returncode, int(cli.status == "REVIEW"))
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
                    self.assertEqual(len(findings), int(not source_present))
                    if not source_present:
                        self.assertEqual(
                            findings[0].evidence["review_basis"],
                            ("exact_vref_supply_label",),
                        )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_exact_vref_input_review_parity() -> None:
    run_mcp_parity(_PowerReferenceInputParityCases, "_case_test_exact_vref_input_review_parity")
