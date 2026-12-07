"""CLI and MCP parity for USB signal pins on AVSS/DVSS labels."""

from __future__ import annotations

from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.discovery import load_config
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    DesignLintPolicy,
    DesignLintReport,
    DesignLintRuleOverride,
    ProjectTestContract,
    ValidationSummary,
)
from kicad_tooling.hwrepo.project_source_hashes import hash_project_sources
from kicad_tooling.hwrepo.schematic_power_symbols import schematic_power_symbol_names
from kicad_tooling.hwrepo.schematic_source_tree import verified_schematic_sources
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.design_lint_fixtures.usb_signal_named_rail import usb_signal_on_named_rail_netlist
from tests.mcp_parity_support import McpParityHarness, run_mcp_parity
from tests.pcb_drc_parity_support import install_source_bound_drc_receipt

RULE_ID = "bus.usb_signal_on_named_rail"

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.template_checkout,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


class _UsbSignalNamedRailParity(McpParityHarness):
    async def _case_usb_signal_named_rail_cli_mcp_parity(self) -> None:
        native = self.native_evidence()
        netlist = native.parent / "netlist.xml"
        source = usb_signal_on_named_rail_netlist(rail_name="VMOT")
        netlist.write_text(peer_pin_netlist_xml(source), encoding="utf-8")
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
            reason="Exercise the synthetic VMOT USB signal alias.",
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
        assert tuple(item.subject for item in findings) == ("U1.1: USB_DP on supply-like net VMOT",)

    async def _case_usb_com_global_power_symbol_cli_mcp_parity(self) -> None:
        native = self.native_evidence()
        netlist = native.parent / "netlist.xml"
        observed = usb_signal_on_named_rail_netlist(rail_name="COM")
        connector = usb_signal_on_named_rail_netlist(pin="J1.1", rail_name="COM")
        observed = observed.model_copy(
            update={
                "components": {**observed.components, **connector.components},
                "nets": {"COM": ("J1.1", "U1.1"), "USB_D-": ("J1.2", "U1.2")},
                "component_symbols": {
                    **observed.component_symbols,
                    **connector.component_symbols,
                },
                "component_pin_numbers": {
                    **observed.component_pin_numbers,
                    **connector.component_pin_numbers,
                },
                "pin_functions": {
                    **observed.pin_functions,
                    **connector.pin_functions,
                    "J1.1": "D+",
                    "J1.2": "D-",
                },
            }
        )
        netlist.write_text(peer_pin_netlist_xml(observed), encoding="utf-8")

        fixture = (
            Path(__file__).parent
            / "fixtures/design_lint/usb-com-global-power-label/fault.kicad_sch"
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

        project_directory = schematic.parent.relative_to(self.root).as_posix()
        source_tree = verified_schematic_sources(
            self.root,
            schematic_relative,
            project_directory,
            current_sources,
        )
        context = schematic_power_symbol_names(source_tree, netlist_sha256=digest(netlist))
        assert context.names == ("COM",)

        contract_path = self.island / "tests/contract.json"
        contract = read_model(contract_path, ProjectTestContract)
        policy = contract.design_lint or DesignLintPolicy()
        overrides = {item.rule_id: item for item in policy.rules}
        overrides[RULE_ID] = DesignLintRuleOverride(
            rule_id=RULE_ID,
            mode="review",
            reason="Exercise synthetic USB data on a net with a global COM power symbol.",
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
        assert tuple(item.subject for item in findings) == (
            "J1.1: D+ on return-like net COM",
            "U1.1: USB_DP on return-like net COM",
        )
        for finding in findings:
            assert finding.evidence["contextual_power_symbol_name"] == ("COM",)
            assert finding.evidence["schematic_power_symbol_source_tree_sha256"] == (
                context.source_tree_sha256,
            )


def test_usb_signal_named_rail_cli_mcp_parity() -> None:
    run_mcp_parity(_UsbSignalNamedRailParity, "_case_usb_signal_named_rail_cli_mcp_parity")


def test_usb_com_global_power_symbol_cli_mcp_parity() -> None:
    run_mcp_parity(
        _UsbSignalNamedRailParity,
        "_case_usb_com_global_power_symbol_cli_mcp_parity",
    )
