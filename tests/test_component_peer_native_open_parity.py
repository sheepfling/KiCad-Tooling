"""Native open evidence is handled consistently by CLI and MCP."""

# pyright: reportPrivateUsage=false, reportUnknownVariableType=false

from pathlib import Path

import pytest

from tests.component_peer_power_input_support import (
    NAMED_PEER_POWER_INPUT_OPEN_RULE_ID,
    named_peer_power_input_netlist,
)
from tests.test_peer_power_assignment_cli_mcp import (  # pyright: ignore[reportPrivateUsage]
    _run_cli_and_mcp,
    _synthetic_parity_project,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.parity_lint,
    pytest.mark.slow,
]


def test_peer_open_and_connected_controls_match_surfaces(tmp_path: Path) -> None:
    root, summary = _synthetic_parity_project(tmp_path)
    for assignments, expected in ((("RAIL", None), True), (("RAIL", "RAIL"), False)):
        report = _run_cli_and_mcp(
            tmp_path, root, summary, named_peer_power_input_netlist(assignments=assignments)
        )
        findings = [f for f in report.findings if f.rule_id == NAMED_PEER_POWER_INPUT_OPEN_RULE_ID]
        assert bool(findings) is expected
