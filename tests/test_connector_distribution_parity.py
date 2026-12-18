"""CLI/MCP parity for authored connector distribution policy."""

import pytest
from mcp import Client

from kicad_tooling.hwrepo.connector_return_distribution_models import (
    ConnectorReturnDistributionMap,
    ConnectorReturnDistributionRequirement,
)
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    ComponentIdentity,
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
    DesignLintPolicy,
    DesignLintReport,
    InterfacePin,
    InterfaceRecord,
    InterfacesCatalog,
    ProjectManifest,
    ProjectTestContract,
    ValidationSummary,
)
from tests.mcp_parity_support import McpParityHarness, run_mcp_parity

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.template_checkout,
    pytest.mark.design_lint_rule(rule_id="connector.return_distribution"),
]


class ConnectorDistributionParity(McpParityHarness):
    async def _case_test_connector_return_distribution_map_parity(self) -> None:
        """Compare role-based return-distribution review through CLI and MCP."""
        native = self.native_evidence()
        netlist = native.parent / "netlist.xml"
        roles = ("signal",) * 6 + ("return", "supply", "shield")
        pin_names = tuple(f"SIG{number}" for number in range(1, 7)) + (
            "GND",
            "VCC",
            "SHIELD",
        )
        component_pins = "".join(
            f'<pin num="{number}" name="{name}" type="passive"/>'
            for number, name in enumerate(pin_names, start=1)
        )
        net_nodes = "".join(
            f'<net name="NET_{number:02d}"><node ref="J1" pin="{number}"/></net>'
            for number in range(1, len(roles) + 1)
        )
        netlist.write_text(
            "<export><components>"
            '<comp ref="J1"><value>Synthetic external interface</value>'
            "<footprint>Synthetic:Port</footprint>"
            '<libsource lib="Synthetic" part="ExternalPort"/></comp>'
            "</components><libparts>"
            '<libpart lib="Synthetic" part="ExternalPort"><pins>'
            + component_pins
            + "</pins></libpart></libparts><nets>"
            + net_nodes
            + "</nets></export>",
            encoding="utf-8",
        )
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
                    "interfaces": ("synthetic-link",),
                    "connector_reviews": (
                        ConnectorInterfaceReview(
                            reference="J1",
                            disposition="interface",
                            interface_id="synthetic-link",
                            basis="Synthetic reviewed connector interface",
                            pin_map={str(number): str(number) for number in range(1, 10)},
                        ),
                    ),
                    "connector_inventory_review": ConnectorInventoryReview(
                        basis="Synthetic review covered all connector candidates in the schematic"
                    ),
                }
            ),
        )
        write_model(
            self.root / "catalog/interfaces.json",
            InterfacesCatalog(
                schema_version="1",
                interfaces=(
                    InterfaceRecord(
                        id="synthetic-link",
                        revision="synthetic-1",
                        pins=tuple(
                            InterfacePin(
                                number=str(number),
                                signal=f"contact-{number}",
                                role=role,
                                direction="bidirectional",
                                voltage_domain="synthetic-domain",
                                mating="synthetic peer",
                                orientation="straight",
                                mechanical_clearance="synthetic",
                            )
                            for number, role in enumerate(roles, start=1)
                        ),
                    ),
                ),
            ),
        )
        contract_path = self.island / "tests/contract.json"
        contract = read_model(contract_path, ProjectTestContract)
        policy = DesignLintPolicy(
            connector_return_distribution_map=ConnectorReturnDistributionMap(
                requirements=(
                    ConnectorReturnDistributionRequirement(
                        id="external-link",
                        interface_id="synthetic-link",
                        minimum_signal_pin_count=4,
                        maximum_signal_to_return_ratio=3.0,
                        minimum_connected_return_pins=2,
                        count_connected_returns_for_ratio=True,
                        minimum_supply_pins_by_net={"SYNTHETIC_SUPPLY": 1},
                        minimum_signal_pins_by_net={"NET_01": 1},
                        required_signal_pin_nets={"1": "EXPECTED_SIGNAL"},
                        minimum_connected_supply_pins=1,
                        require_common_supply_net=True,
                        require_shared_supply_net=True,
                        expected_supply_connectors=("J1", "J2"),
                        allowed_return_nets=("SYNTHETIC_RETURN",),
                        required_return_pin_nets={"7": "SYNTHETIC_RETURN"},
                        required_supply_pin_nets={"8": "SYNTHETIC_SUPPLY"},
                        require_common_return_net=True,
                        basis="Synthetic authored signal/return contact threshold",
                    ),
                )
            )
        )
        write_model(contract_path, contract.model_copy(update={"design_lint": policy}))

        async with Client(create_server(self.root), mode="legacy") as client:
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
        self.assertEqual(mcp.status, "REVIEW", mcp.issues)
        self.assertEqual(mcp.connector_return_distribution.status, "INCOMPLETE")
        self.assertEqual(mcp.connector_return_distribution.entries[0].signal_pin_count, 6)
        self.assertEqual(mcp.connector_return_distribution.entries[0].return_pin_count, 1)
        self.assertEqual(
            mcp.connector_return_distribution.entries[0].minimum_connected_return_pins, 2
        )
        self.assertEqual(len(mcp.connector_return_distribution.entries[0].connected_return_pins), 1)
        self.assertEqual(
            mcp.connector_return_distribution.entries[0].allowed_return_nets, ("SYNTHETIC_RETURN",)
        )
        self.assertEqual(mcp.connector_return_distribution.entries[0].matching_return_pins, ())
        self.assertTrue(mcp.connector_return_distribution.entries[0].require_common_return_net)
        self.assertTrue(mcp.connector_return_distribution.entries[0].require_shared_supply_net)
        self.assertEqual(
            mcp.connector_return_distribution.entries[0].required_signal_observed_nets["1"],
            ("NET_01",),
        )
        self.assertTrue(mcp.connector_return_distribution.entries[0].signal_pin_net_mismatches)
        self.assertEqual(
            mcp.connector_return_distribution.entries[0].missing_supply_connectors, ("J2",)
        )
        self.assertTrue(
            mcp.connector_return_distribution.entries[0].count_connected_returns_for_ratio
        )
        self.assertEqual(
            dict(mcp.connector_return_distribution.entries[0].minimum_supply_pins_by_net),
            {"SYNTHETIC_SUPPLY": 1},
        )
        self.assertIn(
            "J1.7", mcp.connector_return_distribution.entries[0].return_pin_net_mismatches[0]
        )
        self.assertTrue(
            any(item.rule_id == "connector.return_distribution" for item in mcp.findings)
        )


def test_connector_distribution_cli_mcp_parity() -> None:
    run_mcp_parity(
        ConnectorDistributionParity, "_case_test_connector_return_distribution_map_parity"
    )
