"""CLI and MCP agree on opt-in connector power-contact coverage."""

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
    DesignLintPolicy,
    DesignLintReport,
    InterfacesCatalog,
    ProjectManifest,
)
from tests.design_lint_fixtures.connector_coverage import uart_header_interface, uart_peer_netlist
from tests.electrical_parity_support import contract_netlist_xml
from tests.mcp_parity_support import parity_design_lint_policy, semantic_design_lint_report
from tests.synthetic_design_lint_project import (
    install_synthetic_netlist,
    run_design_lint_cli,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


@pytest.mark.parametrize("connected", (False, True))
@pytest.mark.parametrize(
    "external_peer,peer_policy",
    ((False, "none"), (True, "none"), (True, "component"), (True, "pin"), (True, "all")),
)
def test_power_role_coverage_cli_mcp_parity(
    tmp_path: Path, connected: bool, external_peer: bool, peer_policy: str
) -> None:
    root, native = synthetic_design_lint_project(
        tmp_path, parity_design_lint_policy(DesignLintPolicy())
    )
    interface = uart_header_interface("uart")
    write_model(
        root / "catalog/interfaces.json",
        InterfacesCatalog(schema_version="1", interfaces=(interface,)),
    )
    manifest_path = root / "projects/controller/project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic reviewed pinout",
        interface_id="uart",
        pin_map={"1": "1", "2": "2", "3": "3"},
        require_connected_power_roles=True,
        require_external_power_peer=external_peer,
        required_power_peer_components={"3": ("U1",)} if peer_policy == "component" else {},
        required_power_peer_pins=(
            {"3": ("U1.1",)}
            if peer_policy == "pin"
            else {"3": ("U1.1", "U1.2")}
            if peer_policy == "all"
            else {}
        ),
        require_all_power_peer_pins=peer_policy == "all",
    )
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "interfaces": ("uart",),
                "connector_reviews": (
                    review,
                    ConnectorInterfaceReview(
                        reference="J2", disposition="not_applicable", basis="Synthetic exclusion"
                    ),
                ),
            }
        ),
    )
    observed = uart_peer_netlist()
    observed = observed.model_copy(
        update={
            "components": {
                ref: ComponentContract(value="Synthetic", footprint="Synthetic:Port")
                for ref in ("J1", "J2")
            },
            "nets": observed.nets if connected else {**observed.nets, "GND": ("J2.3",)},
        }
    )
    install_synthetic_netlist(native, contract_netlist_xml(observed))
    process = run_design_lint_cli(tmp_path, root, native)
    cli = DesignLintReport.model_validate_json(process.stdout)

    async def inspect():
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "inspect_design_lint",
                {"project_id": "controller", "native_summary": native.relative_to(root).as_posix()},
            )
            assert not result.is_error, result.content
            return DesignLintReport.model_validate_json(json.dumps(result.structured_content))

    mcp = asyncio.run(inspect())
    assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
    assert cli.connector_coverage is not None
    entry = next(item for item in cli.connector_coverage.entries if item.reference == "J1")
    assert (entry.status == "COVERED") == (connected and peer_policy == "none")
