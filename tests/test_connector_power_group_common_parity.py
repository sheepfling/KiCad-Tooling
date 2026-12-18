"""CLI and MCP preserve reviewed cross-connector common-domain policy."""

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
from tests.design_lint_fixtures.connector_coverage import (
    inventory_review,
    uart_header_interface,
    uart_peer_netlist,
)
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
    pytest.mark.power_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


@pytest.mark.parametrize("split", (False, True))
def test_common_group_cli_mcp(tmp_path: Path, split: bool) -> None:
    root, native = synthetic_design_lint_project(
        tmp_path, parity_design_lint_policy(DesignLintPolicy())
    )
    interfaces = tuple(
        item.model_copy(
            update={
                "pins": (
                    item.pins[0].model_copy(update={"role": "supply", "voltage_domain": item.id}),
                    *item.pins[1:],
                )
            }
        )
        for item in (uart_header_interface(name) for name in ("first", "second"))
    )
    write_model(
        root / "catalog/interfaces.json",
        InterfacesCatalog(schema_version="1", interfaces=interfaces),
    )
    path = root / "projects/controller/project.json"
    manifest = read_model(path, ProjectManifest)
    reviews = tuple(
        ConnectorInterfaceReview(
            reference=reference,
            disposition="interface",
            basis="Synthetic common return",
            interface_id=name,
            pin_map={"1": "1", "2": "2", "3": "3"},
            require_group_common_power_domains=True,
            require_group_separate_power_roles=True,
            power_domain_comparison_group="group",
            power_domain_comparison_basis="Synthetic shared return",
            power_domain_group_members=("J1", "J2"),
        )
        for reference, name in (("J1", "first"), ("J2", "second"))
    )
    write_model(
        path,
        manifest.model_copy(
            update={
                "interfaces": ("first", "second"),
                "connector_reviews": reviews,
                "connector_inventory_review": inventory_review(),
            }
        ),
    )
    observed = uart_peer_netlist(split_return=split)
    observed = observed.model_copy(
        update={
            "components": {
                ref: ComponentContract(value="Synthetic", footprint="Synthetic:Port")
                for ref in ("J1", "J2")
            }
        }
    )
    install_synthetic_netlist(native, contract_netlist_xml(observed))
    process = run_design_lint_cli(tmp_path, root, native)
    cli = DesignLintReport.model_validate_json(process.stdout)

    async def inspect() -> DesignLintReport:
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
    assert (cli.connector_coverage.status == "COMPLETE") == (not split)
