"""CLI and MCP parity for mapped voltage label review."""

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    ComponentContract,
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
    DesignLintPolicy,
    DesignLintReport,
    InterfacePin,
    InterfaceRecord,
    InterfacesCatalog,
    NetlistContract,
    ProjectManifest,
)
from tests.electrical_parity_support import contract_netlist_xml
from tests.mcp_parity_support import semantic_design_lint_report
from tests.synthetic_design_lint_project import (
    install_synthetic_netlist,
    run_design_lint_cli,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="connector.mapped_return_function_voltage_mismatch"),
]


def test_mapped_return_function_voltage_cli_mcp_parity(tmp_path: Path) -> None:
    root, native = synthetic_design_lint_project(tmp_path, DesignLintPolicy())
    interface = InterfaceRecord(
        id="synthetic-port",
        revision="1",
        pins=tuple(
            InterfacePin(
                number=str(i),
                signal=f"SUPPLY_{i}",
                role="return",
                direction="passive",
                voltage_domain="0V",
                mating="synthetic",
                orientation="straight",
                mechanical_clearance="synthetic",
            )
            for i in (1, 2)
        ),
    )
    write_model(
        root / "catalog/interfaces.json",
        InterfacesCatalog(schema_version="1", interfaces=(interface,)),
    )
    path = root / "projects/controller/project.json"
    manifest = read_model(path, ProjectManifest)
    write_model(
        path,
        manifest.model_copy(
            update={
                "interfaces": (interface.id,),
                "connector_reviews": (
                    ConnectorInterfaceReview(
                        reference="J1",
                        disposition="interface",
                        basis="Synthetic reviewed map",
                        interface_id=interface.id,
                        pin_map={"1": "1", "2": "2"},
                    ),
                ),
                "connector_inventory_review": ConnectorInventoryReview(
                    basis="Synthetic complete inventory"
                ),
            }
        ),
    )
    observed = NetlistContract(
        components={"J1": ComponentContract(value="Synthetic", footprint="Synthetic:Port")},
        nets={"OPAQUE_A": ("J1.1",), "OPAQUE_B": ("J1.2",)},
        component_symbols={"J1": "Synthetic:Port"},
        component_pin_numbers={"J1": ("1", "2")},
        pin_functions={"J1.1": "-5V", "J1.2": "0V"},
        pin_electrical_types={"J1.1": "passive", "J1.2": "passive"},
    )
    install_synthetic_netlist(native, contract_netlist_xml(observed))
    result = run_design_lint_cli(tmp_path, root, native)
    assert result.returncode in {0, 1}, result.stderr + result.stdout
    cli = DesignLintReport.model_validate_json(result.stdout)

    async def inspect() -> DesignLintReport:
        async with Client(create_server(root), mode="legacy") as client:
            response = await client.call_tool(
                "inspect_design_lint",
                {"project_id": "controller", "native_summary": native.relative_to(root).as_posix()},
            )
            assert not response.is_error, response.content
            assert response.structured_content is not None
            return DesignLintReport.model_validate_json(json.dumps(response.structured_content))

    assert semantic_design_lint_report(cli) == semantic_design_lint_report(asyncio.run(inspect()))
    assert any(
        item.rule_id == "connector.mapped_return_function_voltage_mismatch" for item in cli.findings
    )
