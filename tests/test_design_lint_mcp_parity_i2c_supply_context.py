"""CLI/MCP parity for native I2C supply-label review context."""

from __future__ import annotations

import pytest
from mcp import Client

from kicad_tooling.hwrepo.analysis_state_models import AnalysisPending
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    DesignLintReport,
    ElectricalAnalysisContract,
    ProjectManifest,
    ProjectTestContract,
    ValidationSummary,
)
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.electrical_i2c_support import i2c_series_pullup_netlist, i2c_series_pullup_requirement
from tests.mcp_parity_support import McpParityHarness, run_mcp_parity

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.template_checkout,
]

RULE_ID = "bus.i2c_pullup_input_limit_coverage"


class _I2cPullupSupplyContextParity(McpParityHarness):
    async def _case_test_i2c_supply_label_context_cli_mcp_parity(self) -> None:
        native = self.native_evidence()
        manifest = read_model(self.island / "project.json", ProjectManifest)
        checks_path = self.island / manifest.checks
        project_test = read_model(checks_path, ProjectTestContract)
        electrical_relative = "tests/i2c-supply-context.json"
        electrical_path = self.island / electrical_relative
        electrical_path.parent.mkdir(parents=True, exist_ok=True)
        write_model(
            checks_path,
            project_test.model_copy(update={"electrical": electrical_relative}),
        )
        write_model(
            electrical_path,
            ElectricalAnalysisContract(
                project_id="controller",
                ngspice_version="not run by synthetic parity fixture",
                grounding=AnalysisPending(
                    reason="Synthetic parity case does not exercise grounding."
                ),
                i2c_pullups=i2c_series_pullup_requirement(),
                power=AnalysisPending(reason="Synthetic parity case does not exercise power."),
                high_frequency=AnalysisPending(
                    reason="Synthetic parity case does not exercise high-frequency analysis."
                ),
            ),
        )

        observed = i2c_series_pullup_netlist()
        nets = {name: pins for name, pins in observed.nets.items() if name != "+3V3"}
        nets["+3V3"] = ("U1.3",)
        nets["+5V"] = observed.nets["+3V3"]
        observed = observed.model_copy(
            update={
                "nets": nets,
                "component_pin_numbers": {**observed.component_pin_numbers, "U1": ("1", "2", "3")},
                "pin_functions": {**observed.pin_functions, "U1.3": "VDD"},
                "pin_electrical_types": {
                    "U1.1": "bidirectional",
                    "U1.2": "bidirectional",
                    "U1.3": "power_in",
                },
            }
        )
        netlist = native.parent / "netlist.xml"
        netlist.write_text(peer_pin_netlist_xml(observed), encoding="utf-8")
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
        entries = mcp.i2c_pullup_heuristic_coverage.voltage_entries
        contexts = tuple(
            f"{entry.line}:{item.endpoint_pin}:{item.supply_net}->{item.pullup_rail}"
            for entry in entries
            for item in entry.supply_label_contexts
        )
        self.assertEqual(contexts, ("SDA:U1.1:+3V3->+5V", "SCL:U1.2:+3V3->+5V"))
        findings = tuple(item for item in mcp.findings if item.rule_id == RULE_ID)
        self.assertEqual(len(findings), 2)
        self.assertEqual(
            {item.evidence["supply_label_contexts"][0] for item in findings},
            {"U1.1: supply +3V3; pull-up +5V", "U1.2: supply +3V3; pull-up +5V"},
        )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_i2c_supply_label_context_cli_mcp_parity() -> None:
    run_mcp_parity(
        _I2cPullupSupplyContextParity,
        "_case_test_i2c_supply_label_context_cli_mcp_parity",
    )
