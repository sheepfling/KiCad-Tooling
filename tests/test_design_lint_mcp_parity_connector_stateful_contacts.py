"""CLI/MCP parity for source-mapped stateful connector contact review."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    DesignLintPolicy,
    DesignLintReport,
)
from tests.electrical_parity_support import contract_netlist_xml
from tests.mcp_parity_support import parity_design_lint_policy, semantic_design_lint_report
from tests.synthetic_design_lint_project import (
    install_synthetic_netlist,
    run_design_lint_cli,
    synthetic_design_lint_project,
)
from tests.test_connector_stateful_contacts import _map, _observed

RULE_ID = "connector.stateful_contact_topology_mismatch"
IMPLEMENTATION_OWNER = (
    "kicad_tooling/hwrepo/connector_stateful_contacts.py#stateful_connector_contact_findings"
)

pytestmark = [
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
]


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(
    ("shorted", "part_id", "expected_state"),
    (
        pytest.param(True, "SYNTH-AUDIO-JACK-001", "permanently_bypassed", id="shorted"),
        pytest.param(False, "SYNTH-AUDIO-JACK-001", None, id="distinct-control"),
        pytest.param(True, "OTHER-PART", "identity", id="stale-map"),
    ),
)
def test_stateful_contact_rule_matches_between_cli_and_mcp(
    tmp_path: Path, shorted: bool, part_id: str, expected_state: str | None
) -> None:
    policy = parity_design_lint_policy(DesignLintPolicy(connector_stateful_contact_map=_map()))
    root, native = synthetic_design_lint_project(tmp_path, policy)
    observed = _observed(tip_pair_same_net=shorted, part_id=part_id)
    install_synthetic_netlist(native, contract_netlist_xml(observed))

    process = run_design_lint_cli(tmp_path, root, native)
    assert process.returncode in {0, 1}, process.stderr + process.stdout
    cli_report = DesignLintReport.model_validate_json(process.stdout)

    async def inspect_mcp() -> DesignLintReport:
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

    mcp_report = asyncio.run(inspect_mcp())

    assert semantic_design_lint_report(cli_report) == semantic_design_lint_report(mcp_report)
    assert process.returncode == (0 if cli_report.status == "PASS" else 1)
    assert cli_report.rule_catalog is not None
    catalog_rule = next(rule for rule in cli_report.rule_catalog.rules if rule.rule_id == RULE_ID)
    assert catalog_rule.implementation_owner == IMPLEMENTATION_OWNER

    findings = tuple(item for item in cli_report.findings if item.rule_id == RULE_ID)
    if expected_state is None:
        assert findings == ()
        return
    (finding,) = findings
    assert finding.mode == "review"
    if expected_state == "identity":
        assert "part_id" in str(finding.evidence).lower()
    else:
        assert finding.evidence["topology_state"] == (expected_state,)
        assert finding.evidence["first_nets"] == finding.evidence["second_nets"] == ("AUDIO_TIP",)
