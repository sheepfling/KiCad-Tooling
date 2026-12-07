"""CLI/MCP parity setup for source-bound global COM name clues."""

from __future__ import annotations

from pathlib import Path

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
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.project_source_hashes import hash_project_sources
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.mcp_parity_support import McpParityHarness
from tests.pcb_drc_parity_support import install_source_bound_drc_receipt


async def source_bound_com_named_rail_cli_mcp_parity(
    harness: McpParityHarness,
    *,
    rule_id: str,
    observed: NetlistContract,
    fixture_directory: str,
    reason: str,
) -> DesignLintReport:
    """Run both surfaces against one project with a placed global COM symbol."""
    native = harness.native_evidence()
    (native.parent / "netlist.xml").write_text(
        peer_pin_netlist_xml(observed),
        encoding="utf-8",
    )
    config = load_config(harness.root, harness.island / "project.json")
    schematic_relative = Path(config.project).with_suffix(".kicad_sch").as_posix()
    schematic = harness.root / schematic_relative
    fixture = Path(__file__).parent / "fixtures/design_lint" / fixture_directory / "fault.kicad_sch"
    schematic.write_bytes(fixture.read_bytes())
    current_sources = hash_project_sources(harness.root, config.source_roots)
    summary = read_model(native, ValidationSummary)
    checks = dict(summary.checks)
    for check_name in ("source_scope", "source_unchanged"):
        checks[check_name] = checks[check_name].model_copy(
            update={"source_hashes": current_sources}
        )
    write_model(native, summary.model_copy(update={"checks": checks}))
    harness.rehash_native_netlist(native)
    install_source_bound_drc_receipt(
        harness.root,
        native,
        board_path=harness.island / "kicad/controller.kicad_pcb",
        kicad_version=summary.checks["toolchain"].observed_version,
    )

    contract_path = harness.island / "tests/contract.json"
    contract = read_model(contract_path, ProjectTestContract)
    policy = contract.design_lint or DesignLintPolicy()
    overrides = {item.rule_id: item for item in policy.rules}
    overrides[rule_id] = DesignLintRuleOverride(
        rule_id=rule_id,
        mode="review",
        reason=reason,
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

    async with Client(create_server(harness.root), mode="legacy") as client:
        cli = await harness.cli(
            "kicad_tooling.design_lint",
            DesignLintReport,
            "--project",
            "controller",
            "--native-summary",
            str(native),
            expected_exit=1,
        )
        mcp = await harness.call(
            client,
            "inspect_design_lint",
            DesignLintReport,
            {
                "project_id": "controller",
                "native_summary": native.relative_to(harness.root).as_posix(),
            },
        )
    harness.assertEqual(cli, mcp)
    return cli
