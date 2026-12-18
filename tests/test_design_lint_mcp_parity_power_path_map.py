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
from tests.test_power_paths import RULE_ID as POWER_PATH_RULE_ID
from tests.test_power_paths import power_path_map as synthetic_power_path_map


class _DesignLintMcpParityPowerPathsCases(SyntheticPowerParityHarness):
    async def _case_test_power_path_map_parity(self) -> None:
        """Compare a required ferrite path fault through the CLI and MCP adapters."""
        native = self.native_evidence()
        netlist = native.parent / "netlist.xml"

        def write_netlist(*, open_ferrite: bool) -> None:
            if open_ferrite:
                downstream_nets = (
                    '<net name="VLOAD"><node ref="U1" pin="3"/></net>'
                    '<net name="FLOATING"><node ref="FB1" pin="2"/></net>'
                )
            else:
                downstream_nets = (
                    '<net name="VLOAD"><node ref="FB1" pin="2"/><node ref="U1" pin="3"/></net>'
                )
            netlist.write_text(
                "<export><components>"
                '<comp ref="J1"><value>Synthetic source</value>'
                "<footprint>Synthetic:Conn2</footprint>"
                '<libsource lib="Synthetic" part="PowerInput"/></comp>'
                '<comp ref="FB1"><value>Ferrite bead</value>'
                "<footprint>Synthetic:0603</footprint>"
                '<libsource lib="Device" part="FerriteBead"/></comp>'
                '<comp ref="U1"><value>Synthetic controller</value>'
                "<footprint>Synthetic:QFN</footprint>"
                '<libsource lib="Synthetic" part="Controller"/></comp>'
                "</components><libparts>"
                '<libpart lib="Synthetic" part="PowerInput"><pins>'
                '<pin num="1" name="1" type="passive"/>'
                '<pin num="2" name="2" type="passive"/>'
                "</pins></libpart>"
                '<libpart lib="Device" part="FerriteBead"><pins>'
                '<pin num="1" name="1" type="passive"/>'
                '<pin num="2" name="2" type="passive"/>'
                "</pins></libpart>"
                '<libpart lib="Synthetic" part="Controller"><pins>'
                '<pin num="1" name="1" type="passive"/>'
                '<pin num="2" name="2" type="passive"/>'
                '<pin num="3" name="VDD" type="passive"/>'
                "</pins></libpart></libparts><nets>"
                '<net name="VIN"><node ref="J1" pin="1"/>'
                '<node ref="FB1" pin="1"/></net>'
                f"{downstream_nets}"
                "</nets></export>",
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

        self._isolate_synthetic_power_project(connector_references=("J1",))
        contract_path = self.island / "tests/contract.json"
        contract = read_model(contract_path, ProjectTestContract)
        write_model(
            contract_path,
            contract.model_copy(
                update={
                    "design_lint": _synthetic_power_policy(
                        power_path_map=synthetic_power_path_map()
                    )
                }
            ),
        )

        async with Client(create_server(self.root), mode="legacy") as client:

            async def compare(*, fault: bool) -> DesignLintReport:
                write_netlist(open_ferrite=fault)
                exit_code = 1 if fault else 0
                cli = await self.cli(
                    "kicad_tooling.design_lint",
                    DesignLintReport,
                    "--project",
                    "controller",
                    "--native-summary",
                    str(native),
                    expected_exit=exit_code,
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
                return mcp

            control = await compare(fault=False)
            self.assertEqual(control.status, "PASS", control.issues)
            self.assertNotIn(POWER_PATH_RULE_ID, {item.rule_id for item in control.findings})

            fault = await compare(fault=True)
            self.assertEqual(fault.status, "REVIEW", fault.issues)
            finding = next(item for item in fault.findings if item.rule_id == POWER_PATH_RULE_ID)
            self.assertEqual(finding.subject, "input-to-controller: required power path differs")


def test_power_path_map_parity() -> None:
    run_mcp_parity(_DesignLintMcpParityPowerPathsCases, "_case_test_power_path_map_parity")
