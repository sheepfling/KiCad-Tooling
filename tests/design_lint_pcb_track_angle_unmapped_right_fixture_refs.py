"""CLI/MCP parity fixtures for unconfigured near-right-angle review."""

from types import MappingProxyType

from tests.design_lint_fixture_ref_support import _refs

PCB_TRACK_ANGLE_UNMAPPED_RIGHT_PARITY_FIXTURES = MappingProxyType(
    {
        "pcb.unmapped_right_angle_track_corner_review": MappingProxyType(
            {
                "fault_fixtures": _refs(
                    "tests.test_pcb_track_angle_geometry_mcp_parity",
                    "test_unmapped_right_angle_corner_finding_matches_cli_and_mcp",
                ),
                "valid_control_fixtures": _refs(
                    "tests.test_pcb_track_angle_geometry_mcp_parity",
                    "test_unmapped_right_angle_corner_finding_matches_cli_and_mcp",
                ),
            }
        ),
    }
)
