"""CLI and MCP agree on mapped IC supply-pin coverage."""

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.ic_decoupling_models import IcDecouplingDeviceExclusion
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import ComponentContract, DesignLintPolicy, DesignLintReport
from tests.design_lint_fixtures.ic_decoupling import ic_decoupling_map, ic_decoupling_netlist
from tests.design_lint_fixtures.ic_decoupling_coverage import ic_decoupling_supply_netlist
from tests.electrical_parity_support import contract_netlist_xml
from tests.mcp_parity_support import semantic_design_lint_report
from tests.synthetic_design_lint_project import (
    install_synthetic_netlist,
    run_design_lint_cli,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="power.ic_decoupling_pin_unreviewed"),
]


def test_ic_decoupling_coverage_parity(tmp_path: Path) -> None:
    root, native = synthetic_design_lint_project(
        tmp_path, DesignLintPolicy(ic_decoupling_map=ic_decoupling_map())
    )
    install_synthetic_netlist(native, contract_netlist_xml(ic_decoupling_supply_netlist()))

    async def exercise() -> None:
        async with Client(create_server(root), mode="legacy") as client:
            process = run_design_lint_cli(tmp_path, root, native)
            assert process.returncode in {0, 1}, process.stderr + process.stdout
            cli = DesignLintReport.model_validate_json(process.stdout)
            result = await client.call_tool(
                "inspect_design_lint",
                {"project_id": "controller", "native_summary": native.relative_to(root).as_posix()},
            )
            assert not result.is_error, result.content
            assert result.structured_content is not None
            mcp = DesignLintReport.model_validate_json(json.dumps(result.structured_content))
            assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
            assert any(
                item.rule_id == "power.ic_decoupling_pin_unreviewed" for item in mcp.findings
            )

    asyncio.run(exercise())


@pytest.mark.parametrize("excluded", (False, True))
def test_ic_device_inventory_parity(tmp_path: Path, excluded: bool) -> None:
    mapping = ic_decoupling_map().model_copy(
        update={
            "review_all_ics": True,
            "excluded_ics": (
                IcDecouplingDeviceExclusion(
                    reference="U2",
                    expected_symbol="Synthetic:Other",
                    expected_footprint="Synthetic:QFN",
                    expected_value="Other",
                    basis="Synthetic reviewed internal decoupling",
                ),
            )
            if excluded
            else (),
        }
    )
    root, native = synthetic_design_lint_project(
        tmp_path, DesignLintPolicy(ic_decoupling_map=mapping)
    )
    observed = ic_decoupling_netlist(("100nF",))
    observed = observed.model_copy(
        update={
            "components": {
                **observed.components,
                "U2": ComponentContract(value="Other", footprint="Synthetic:QFN"),
            },
            "component_symbols": {**observed.component_symbols, "U2": "Synthetic:Other"},
        }
    )
    install_synthetic_netlist(native, contract_netlist_xml(observed))

    async def exercise() -> None:
        async with Client(create_server(root), mode="legacy") as client:
            process = run_design_lint_cli(tmp_path, root, native)
            assert process.returncode in {0, 1}, process.stderr + process.stdout
            cli = DesignLintReport.model_validate_json(process.stdout)
            result = await client.call_tool(
                "inspect_design_lint",
                {
                    "project_id": "controller",
                    "native_summary": native.relative_to(root).as_posix(),
                },
            )
            assert not result.is_error, result.content
            assert result.structured_content is not None
            mcp = DesignLintReport.model_validate_json(json.dumps(result.structured_content))
            assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
            findings = [
                item
                for item in mcp.findings
                if item.rule_id == "power.ic_decoupling_pin_unreviewed"
            ]
            assert len(findings) == int(not excluded)
            if findings:
                assert findings[0].evidence["ic_reference_review"] == ("U2",)

    asyncio.run(exercise())
