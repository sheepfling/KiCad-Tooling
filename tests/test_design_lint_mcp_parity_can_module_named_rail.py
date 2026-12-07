"""CLI and MCP parity for generic data pins on identified CAN modules."""

from __future__ import annotations

from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.discovery import load_config
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    DesignLintPolicy,
    DesignLintReport,
    DesignLintRuleOverride,
    ProjectTestContract,
    ValidationSummary,
)
from kicad_tooling.hwrepo.project_source_hashes import hash_project_sources
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.design_lint_fixtures.can_signal_named_rail import (
    can_module_connector_named_rail_netlist,
    can_signal_on_named_rail_netlist,
)
from tests.mcp_parity_support import McpParityHarness, run_mcp_parity
from tests.pcb_drc_parity_support import install_source_bound_drc_receipt

RULE_ID = "bus.can_signal_on_named_rail"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.template_checkout,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


class _CanModuleNamedRailParity(McpParityHarness):
    async def _case_can_module_named_rail_cli_mcp_parity(self) -> None:
        native = self.native_evidence()
        netlist = native.parent / "netlist.xml"
        netlist.write_text(
            peer_pin_netlist_xml(can_module_connector_named_rail_netlist()), encoding="utf-8"
        )
        self.rehash_native_netlist(native)
        native_summary = read_model(native, ValidationSummary)
        install_source_bound_drc_receipt(
            self.root,
            native,
            board_path=self.island / "kicad/controller.kicad_pcb",
            kicad_version=native_summary.checks["toolchain"].observed_version,
        )
        contract_path = self.island / "tests/contract.json"
        contract = read_model(contract_path, ProjectTestContract)
        policy = contract.design_lint or DesignLintPolicy()
        overrides = {item.rule_id: item for item in policy.rules}
        overrides[RULE_ID] = DesignLintRuleOverride(
            rule_id=RULE_ID,
            mode="review",
            reason="Exercise the explicitly identified CAN module signal heuristic.",
        )
        write_model(
            contract_path,
            contract.model_copy(
                update={
                    "design_lint": policy.model_copy(
                        update={"rules": tuple(overrides[key] for key in sorted(overrides))}
                    )
                }
            ),
        )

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
        findings = tuple(item for item in cli.findings if item.rule_id == RULE_ID)
        assert findings, (
            f"status={cli.status}; native_status={cli.native_status}; "
            f"issues={cli.issues}; rule_overrides={cli.rule_overrides}"
        )
        assert tuple(item.subject for item in findings) == (
            "J1.1: TXD on return-like net GND",
            "J1.2: RXD on supply-like net +3V3",
        )

    async def _case_can_com_power_symbol_cli_mcp_parity(self) -> None:
        native = self.native_evidence()
        netlist = native.parent / "netlist.xml"
        netlist.write_text(
            peer_pin_netlist_xml(can_signal_on_named_rail_netlist(rail_name="COM")),
            encoding="utf-8",
        )
        fixture = (
            Path(__file__).parent
            / "fixtures/design_lint/can-com-global-power-symbol/fault.kicad_sch"
        )
        config = load_config(self.root, self.island / "project.json")
        schematic_relative = Path(config.project).with_suffix(".kicad_sch").as_posix()
        schematic = self.root / schematic_relative
        schematic.write_bytes(fixture.read_bytes())
        current_sources = hash_project_sources(self.root, config.source_roots)
        summary = read_model(native, ValidationSummary)
        checks = dict(summary.checks)
        for check_name in ("source_scope", "source_unchanged"):
            checks[check_name] = checks[check_name].model_copy(
                update={"source_hashes": current_sources}
            )
        write_model(native, summary.model_copy(update={"checks": checks}))
        self.rehash_native_netlist(native)
        install_source_bound_drc_receipt(
            self.root,
            native,
            board_path=self.island / "kicad/controller.kicad_pcb",
            kicad_version=summary.checks["toolchain"].observed_version,
        )

        contract_path = self.island / "tests/contract.json"
        contract = read_model(contract_path, ProjectTestContract)
        policy = contract.design_lint or DesignLintPolicy()
        overrides = {item.rule_id: item for item in policy.rules}
        overrides[RULE_ID] = DesignLintRuleOverride(
            rule_id=RULE_ID,
            mode="review",
            reason="Exercise synthetic CAN TX on a net with a global COM power symbol.",
        )
        write_model(
            contract_path,
            contract.model_copy(
                update={
                    "design_lint": policy.model_copy(
                        update={"rules": tuple(overrides[key] for key in sorted(overrides))}
                    )
                }
            ),
        )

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
        findings = tuple(item for item in cli.findings if item.rule_id == RULE_ID)
        assert tuple(item.subject for item in findings) == ("U1.1: CAN1_TX on return-like net COM",)
        assert findings[0].evidence["contextual_power_symbol_name"] == ("COM",)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_can_module_named_rail_cli_mcp_parity() -> None:
    run_mcp_parity(
        _CanModuleNamedRailParity,
        "_case_can_module_named_rail_cli_mcp_parity",
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_can_com_power_symbol_cli_mcp_parity() -> None:
    run_mcp_parity(
        _CanModuleNamedRailParity,
        "_case_can_com_power_symbol_cli_mcp_parity",
    )
