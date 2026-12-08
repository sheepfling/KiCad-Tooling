"""CLI/MCP fixture references for NC-named component pin review."""

from types import MappingProxyType

from tests.design_lint_fixture_ref_support import _refs

COMPONENT_NC_PIN_PARITY_FIXTURES = MappingProxyType(
    {
        "component.nc_named_pin_assigned": MappingProxyType(
            {
                "fault_fixtures": _refs(
                    "tests.test_design_lint_mcp_parity_nc_named_pin_assigned",
                    "test_nc_named_pin_assignment_matches_cli_and_mcp",
                ),
                "valid_control_fixtures": _refs(
                    "tests.test_design_lint_mcp_parity_nc_named_pin_assigned",
                    "test_nc_named_pin_assignment_matches_cli_and_mcp",
                ),
            }
        )
    }
)
