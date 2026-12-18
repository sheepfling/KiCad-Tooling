"""Design-lint CLI/MCP parity cases: design lint mcp parity power paths."""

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

from kicad_tooling.hwrepo.contracts import (
    read_model,
    write_model,
)
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    DesignLintReport,
    ProjectTestContract,
    ValidationSummary,
)
from tests.mcp_parity_support import run_mcp_parity
from tests.power_parity_scenarios import SyntheticPowerParityHarness, _synthetic_power_policy
from tests.power_sequence_support import RULE_ID as POWER_SEQUENCE_RULE_ID
from tests.power_sequence_support import (
    power_sequence_output_cycle_map as synthetic_power_sequence_output_cycle_map,
)
from tests.power_sequence_support import (
    power_sequence_output_cycle_netlist as synthetic_power_sequence_output_cycle_netlist,
)


class _DesignLintMcpParityPowerPathsCases(SyntheticPowerParityHarness):
    async def _case_test_mapped_output_to_enable_cycle_parity(self) -> None:
        """Compare an inferred mapped-endpoint cycle through CLI and MCP."""
        self._isolate_synthetic_power_project()
        native = self.native_evidence()
        netlist = native.parent / "netlist.xml"
        contract_path = self.island / "tests/contract.json"

        def write_case(*, cycle: bool) -> None:
            observed = synthetic_power_sequence_output_cycle_netlist(cycle=cycle)
            root = ET.Element("export")
            component_container = ET.SubElement(root, "components")
            for reference, component in observed.components.items():
                comp = ET.SubElement(component_container, "comp", ref=reference)
                ET.SubElement(comp, "value").text = component.value
                ET.SubElement(comp, "footprint").text = component.footprint
                fields = ET.SubElement(comp, "fields")
                ET.SubElement(fields, "field", name="PART_ID").text = component.part_id
                ET.SubElement(comp, "libsource", lib="Synthetic", part="Regulator")
            libparts = ET.SubElement(root, "libparts")
            libpart = ET.SubElement(libparts, "libpart", lib="Synthetic", part="Regulator")
            pins = ET.SubElement(libpart, "pins")
            for number, name in (("1", "EN"), ("2", "OUT"), ("3", "PG")):
                ET.SubElement(pins, "pin", num=number, name=name, type="passive")
            nets = ET.SubElement(root, "nets")
            for net_name, net_pins in sorted(observed.nets.items()):
                if not net_pins:
                    continue
                net = ET.SubElement(nets, "net", name=net_name)
                for pin in net_pins:
                    reference, number = pin.split(".", maxsplit=1)
                    ET.SubElement(net, "node", ref=reference, pin=number)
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
            contract = read_model(contract_path, ProjectTestContract)
            write_model(
                contract_path,
                contract.model_copy(
                    update={
                        "design_lint": _synthetic_power_policy(
                            power_sequence_map=synthetic_power_sequence_output_cycle_map(
                                cycle=cycle
                            )
                        )
                    }
                ),
            )

        async with Client(create_server(self.root), mode="legacy") as client:
            for cycle in (False, True):
                with self.subTest(cycle=cycle):
                    write_case(cycle=cycle)
                    cli = await self.cli(
                        "kicad_tooling.design_lint",
                        DesignLintReport,
                        "--project",
                        "controller",
                        "--native-summary",
                        str(native),
                        expected_exit=int(cycle),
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
                    findings = [
                        item for item in mcp.findings if item.rule_id == POWER_SEQUENCE_RULE_ID
                    ]
                    self.assertEqual(len(findings), int(cycle))
                    self.assertEqual(mcp.status, "REVIEW" if cycle else "PASS")
                    if cycle:
                        self.assertEqual(
                            findings[0].evidence["observed_output_to_enable_cycle_stages"],
                            ("rail-a, rail-b",),
                        )


def test_mapped_output_to_enable_cycle_parity() -> None:
    run_mcp_parity(
        _DesignLintMcpParityPowerPathsCases, "_case_test_mapped_output_to_enable_cycle_parity"
    )
