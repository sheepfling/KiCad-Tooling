"""CLI/MCP fixture reachability for open active component-pin review."""

from types import MappingProxyType

from tests.design_lint_fixture_ref_support import _refs

COMPONENT_OPEN_ACTIVE_PIN_PARITY_FIXTURES = MappingProxyType(
    {
        "oscillator.output_load_path_mismatch": MappingProxyType(
            {
                "fault_fixtures": _refs(
                    "tests.test_design_lint_mcp_parity_oscillator_output_paths",
                    "test_oscillator_output_path_matches_cli_and_mcp",
                ),
                "valid_control_fixtures": _refs(
                    "tests.test_design_lint_mcp_parity_oscillator_output_paths",
                    "test_oscillator_output_path_matches_cli_and_mcp",
                ),
            }
        ),
        "component.unreviewed_open_named_active_pin": MappingProxyType(
            {
                "fault_fixtures": _refs(
                    "tests.test_design_lint_mcp_parity_unreviewed_open_active_component_pin",
                    "test_open_active_component_pin_has_cli_mcp_parity",
                ),
                "valid_control_fixtures": _refs(
                    "tests.test_design_lint_mcp_parity_unreviewed_open_active_component_pin",
                    "test_open_active_component_pin_has_cli_mcp_parity",
                ),
            }
        ),
    }
)
