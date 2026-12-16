"""CLI/MCP parity for mapped supply and return split reviews."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Literal

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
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

_ROLE_RULES: tuple[tuple[Literal["supply", "return"], str], ...] = (
    ("supply", "connector.mapped_supply_contacts_split_nets"),
    ("return", "connector.mapped_return_contacts_split_nets"),
)


def _install_map(root: Path, role: Literal["supply", "return"], *, split: bool) -> Path:
    interface = InterfaceRecord(
        id="synthetic-role-port",
        revision="synthetic-1",
        pins=tuple(
            InterfacePin(
                number=str(index),
                signal=f"CONTACT_{index}",
                role=role,
                direction="passive",
                voltage_domain=f"{role}-{index}" if split else f"{role}-common",
                mating=f"CONTACT_{index}",
                orientation="straight",
                mechanical_clearance="synthetic",
            )
            for index in (1, 2)
        ),
    )
    path = root / "catalog/interfaces.json"
    write_model(path, InterfacesCatalog(schema_version="1", interfaces=(interface,)))
    manifest_path = root / "projects/controller/project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "interfaces": (interface.id,),
                "connector_reviews": (
                    ConnectorInterfaceReview(
                        reference="J1",
                        disposition="interface",
                        basis="Synthetic reviewed connector pinout",
                        interface_id=interface.id,
                        pin_map={"1": "1", "2": "2"},
                    ),
                ),
                "connector_inventory_review": ConnectorInventoryReview(
                    basis="Synthetic review covers the connector inventory"
                ),
            }
        ),
    )
    return path


@pytest.mark.design_lint_rule(rule_id="connector.mapped_supply_contacts_split_nets")
@pytest.mark.design_lint_rule(rule_id="connector.mapped_return_contacts_split_nets")
def test_mapped_power_and_return_split_reports_match(tmp_path: Path) -> None:
    root, native = synthetic_design_lint_project(
        tmp_path, parity_design_lint_policy(DesignLintPolicy())
    )
    observed = NetlistContract(
        components={"J1": ComponentContract(value="Synthetic port", footprint="Synthetic:2Pin")},
        nets={"NODE_A": ("J1.1",), "NODE_B": ("J1.2",)},
        component_symbols={"J1": "Synthetic:Port"},
        component_pin_numbers={"J1": ("1", "2")},
        pin_functions={"J1.1": "CONTACT_A", "J1.2": "CONTACT_B"},
        pin_electrical_types={"J1.1": "passive", "J1.2": "passive"},
    )

    async def inspect() -> DesignLintReport:
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "inspect_design_lint",
                {
                    "project_id": "controller",
                    "native_summary": native.relative_to(root).as_posix(),
                },
            )
            assert not result.is_error, result.content
            assert result.structured_content is not None
            return DesignLintReport.model_validate_json(json.dumps(result.structured_content))

    for role, rule in _ROLE_RULES:
        for split in (False, True):
            catalog = _install_map(root, role, split=split)
            install_synthetic_netlist(native, contract_netlist_xml(observed))
            process = run_design_lint_cli(tmp_path, root, native)
            assert process.returncode in {0, 1}, process.stderr + process.stdout
            cli = DesignLintReport.model_validate_json(process.stdout)
            mcp = asyncio.run(inspect())
            assert semantic_design_lint_report(cli) == semantic_design_lint_report(mcp)
            findings = tuple(item for item in cli.findings if item.rule_id == rule)
            assert len(findings) == (0 if split else 1)
            if findings:
                assert findings[0].evidence["component_pin"] == ("J1.1", "J1.2")
                assert findings[0].evidence["interface_catalog_sha256"] == (digest(catalog),)
