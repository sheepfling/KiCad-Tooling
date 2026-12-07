"""CLI/MCP parity for exact-mapped multi-pin USB protection shunts."""

from __future__ import annotations

import hashlib
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.template_checkout,
]

from mcp import Client

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    ComponentIdentity,
    ConnectorInventoryReview,
    DesignLintPolicy,
    DesignLintReport,
    ProjectManifest,
    ProjectTestContract,
)
from tests.mcp_parity_support import McpParityHarness, parse_model_text, run_mcp_parity
from tests.usb_protection_shunt_support import (
    protection_shunt_map,
    series_protection_shunt_map,
)


class _UsbProtectionShuntParity(McpParityHarness):
    async def _case_test_usb_protection_shunt_review_parity(self) -> None:
        native = self.native_evidence()
        netlist = native.parent / "netlist.xml"
        fixture = (
            Path(__file__).parent
            / "fixtures/design_lint/usb-data-path-native/inline-protection-control.netlist.xml"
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
                    "connector_inventory_review": ConnectorInventoryReview(
                        basis="Synthetic parity fixture reviewed its USB connector inventory"
                    ),
                }
            ),
        )
        contract_path = self.island / "tests/contract.json"
        contract = read_model(contract_path, ProjectTestContract)
        path_map = protection_shunt_map()

        def write_netlist(
            *, common_reference: bool, wrong_shunt_pin: bool = False, mixed_topology: bool = False
        ) -> None:
            shutil.copyfile(fixture, netlist)
            tree = ET.parse(netlist)
            root = tree.getroot()
            for component in root.findall("./components/comp"):
                if component.get("ref") != "U2":
                    continue
                component.set("ref", "U6")
                component.find("value").text = "Synthetic protection array"
                component.find("footprint").text = "Synthetic:DFN-6"
                component.find("libsource").set("part", "UsbProtectionArray")
            for part in root.findall("./libparts/libpart"):
                if part.get("part") == "UsbProtection":
                    part.set("part", "UsbProtectionArray")

            nets = root.find("./nets")
            assert nets is not None
            for net in tuple(nets.findall("net")):
                nets.remove(net)

            def add_net(name: str, pins: tuple[tuple[str, str], ...]) -> None:
                net = ET.SubElement(nets, "net", {"name": name})
                for reference, pin in pins:
                    ET.SubElement(net, "node", {"ref": reference, "pin": pin})

            positive_pins = [("J1", "1"), ("U1", "1"), ("U6", "1")]
            ground_pins = [("U1", "3"), ("U6", "4"), ("U6", "5")]
            if wrong_shunt_pin:
                positive_pins.append(("U6", "2"))
            else:
                ground_pins.append(("U6", "2"))
            if common_reference:
                ground_pins.append(("J1", "4"))
            add_net("USB_DP", tuple(positive_pins))
            if mixed_topology:
                add_net("USB_DM_PORT", (("J1", "2"), ("U6", "3")))
                add_net("USB_DM_PHY", (("U1", "2"), ("U6", "6")))
            else:
                add_net("USB_DM", (("J1", "2"), ("U1", "2"), ("U6", "3")))
            add_net("BOARD_GND", tuple(ground_pins))
            if not common_reference:
                add_net("USB_GND", (("J1", "4"),))
            if not mixed_topology:
                add_net("unconnected-(U6-Pad6)", (("U6", "6"),))
            tree.write(netlist, encoding="utf-8", xml_declaration=True)
            self.rehash_native_netlist(native)

        async with Client(create_server(self.root), mode="legacy") as client:

            async def compare(
                *,
                common_reference: bool,
                wrong_shunt_pin: bool = False,
                mapped: bool = True,
                mixed_topology: bool = False,
            ) -> DesignLintReport:
                write_model(
                    contract_path,
                    contract.model_copy(
                        update={
                            "design_lint": DesignLintPolicy(
                                usb_data_path_map=path_map if mapped else None
                            )
                        }
                    ),
                )
                write_netlist(
                    common_reference=common_reference,
                    wrong_shunt_pin=wrong_shunt_pin,
                    mixed_topology=mixed_topology,
                )
                process = await self.cli_process(
                    "kicad_tooling.design_lint",
                    "--project",
                    "controller",
                    "--native-summary",
                    str(native),
                )
                self.assertIn(process.returncode, (0, 1), process.stderr + process.stdout)
                cli = parse_model_text(process.stdout, DesignLintReport)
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
                return mcp

            split = await compare(common_reference=False)
            self.assertEqual(
                {
                    item.rule_id
                    for item in split.findings
                    if item.rule_id
                    in {"bus.usb_peer_reference_review", "bus.usb_data_path_mismatch"}
                },
                {"bus.usb_peer_reference_review"},
            )
            common = await compare(common_reference=True)
            self.assertFalse(
                any(
                    item.rule_id in {"bus.usb_peer_reference_review", "bus.usb_data_path_mismatch"}
                    for item in common.findings
                ),
                common.findings,
            )
            fault = await compare(common_reference=False, wrong_shunt_pin=True)
            path_faults = tuple(
                item for item in fault.findings if item.rule_id == "bus.usb_data_path_mismatch"
            )
            self.assertEqual(len(path_faults), 1, fault.findings)
            self.assertFalse(
                any(item.rule_id == "bus.usb_peer_reference_review" for item in fault.findings)
            )
            self.assertTrue(
                any(
                    "U6.2 is on USB_DP" in issue
                    for item in path_faults
                    for issue in item.evidence["issues"]
                )
            )
            unmapped = await compare(common_reference=False, mapped=False)
            topology_findings = tuple(
                item
                for item in unmapped.findings
                if item.rule_id == "bus.usb_unmapped_multi_pin_topology"
            )
            self.assertEqual(len(topology_findings), 1, unmapped.findings)
            self.assertEqual(
                topology_findings[0].evidence["USB_topology_kind"],
                ("shared_data_net_attachment",),
            )
            mixed = await compare(
                common_reference=False,
                mapped=False,
                mixed_topology=True,
            )
            mixed_findings = tuple(
                item
                for item in mixed.findings
                if item.rule_id == "bus.usb_unmapped_multi_pin_topology"
            )
            self.assertEqual(len(mixed_findings), 1, mixed.findings)
            self.assertEqual(
                mixed_findings[0].evidence["USB_topology_kind"],
                ("mixed_endpoint_nets",),
            )

    async def _case_test_series_resistor_shunt_map_parity(self) -> None:
        """Compare an exact series-resistor and shunt-pin fault through CLI and MCP."""
        native = self.native_evidence()
        netlist = native.parent / "netlist.xml"
        fixture = (
            Path(__file__).parent
            / "fixtures/design_lint/usb-data-path-native/series-protection-shunt-control.netlist.xml"
        )
        self.assertEqual(
            hashlib.sha256(fixture.read_bytes()).hexdigest(),
            "b80c2370182749f4e849cabf4fab2df40a2ce3a29d652356d4db5615147d606e",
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
                    "connector_inventory_review": ConnectorInventoryReview(
                        basis="Synthetic parity fixture reviewed its USB connector inventory"
                    ),
                }
            ),
        )
        contract_path = self.island / "tests/contract.json"
        contract = read_model(contract_path, ProjectTestContract)
        path_map = series_protection_shunt_map()

        def write_netlist(*, wrong_shunt_pin: bool) -> None:
            shutil.copyfile(fixture, netlist)
            if wrong_shunt_pin:
                tree = ET.parse(netlist)
                nets = tree.getroot().find("./nets")
                assert nets is not None
                board_ground = next(
                    item
                    for item in nets.findall("net")
                    if (item.get("name") or "").endswith("BOARD_GND")
                )
                pin = next(
                    item
                    for item in board_ground.findall("node")
                    if item.get("ref") == "U6" and item.get("pin") == "2"
                )
                board_ground.remove(pin)
                data_net = next(
                    item
                    for item in nets.findall("net")
                    if (item.get("name") or "").endswith("USB_DP_PORT")
                )
                ET.SubElement(data_net, "node", {"ref": "U6", "pin": "2"})
                tree.write(netlist, encoding="utf-8", xml_declaration=True)
            self.rehash_native_netlist(native)

        async with Client(create_server(self.root), mode="legacy") as client:

            async def compare(*, wrong_shunt_pin: bool) -> DesignLintReport:
                write_model(
                    contract_path,
                    contract.model_copy(
                        update={"design_lint": DesignLintPolicy(usb_data_path_map=path_map)}
                    ),
                )
                write_netlist(wrong_shunt_pin=wrong_shunt_pin)
                process = await self.cli_process(
                    "kicad_tooling.design_lint",
                    "--project",
                    "controller",
                    "--native-summary",
                    str(native),
                )
                self.assertIn(process.returncode, (0, 1), process.stderr + process.stdout)
                cli = parse_model_text(process.stdout, DesignLintReport)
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
                return mcp

            control = await compare(wrong_shunt_pin=False)
            self.assertEqual(control.usb_peer_reference_coverage.supported_data_path_count, 1)
            self.assertFalse(
                any(
                    item.rule_id in {"bus.usb_data_path_mismatch", "bus.usb_peer_reference_review"}
                    for item in control.findings
                ),
                control.findings,
            )
            fault = await compare(wrong_shunt_pin=True)
            path_findings = tuple(
                item for item in fault.findings if item.rule_id == "bus.usb_data_path_mismatch"
            )
            self.assertEqual(len(path_findings), 1, fault.findings)
            self.assertEqual(path_findings[0].evidence["line"], ("protection_shunt",))
            self.assertTrue(
                any(
                    "U6.2 is on USB_DP_PORT; expected BOARD_GND" in issue
                    for issue in path_findings[0].evidence["issues"]
                )
            )
            self.assertEqual(fault.usb_peer_reference_coverage.supported_data_path_count, 0)


def test_usb_protection_shunt_review_cli_mcp_parity() -> None:
    run_mcp_parity(
        _UsbProtectionShuntParity,
        "_case_test_usb_protection_shunt_review_parity",
    )


def test_usb_series_resistor_shunt_map_cli_mcp_parity() -> None:
    run_mcp_parity(
        _UsbProtectionShuntParity,
        "_case_test_series_resistor_shunt_map_parity",
    )
