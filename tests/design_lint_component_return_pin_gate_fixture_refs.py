"""Catalog references for split component-return project-gate fixtures."""

from types import MappingProxyType

COMPONENT_RETURN_PIN_GATE_FIXTURE_REFS = MappingProxyType(
    {
        "component.repeated_return_pin_function": MappingProxyType(
            {
                "fault_fixtures": (
                    "tests.test_component_return_pin_domains.test_split_component_return_pins_request_review_with_exact_evidence",
                    "tests.test_verify_component_return_pin_domains.test_project_gate_reviews_split_component_return_pins",
                    "tests.test_verify_component_return_pin_domains.test_project_policy_controls_split_component_return_review",
                    "tests.test_component_named_return_pin_native_fixture_lane.test_native_named_component_return_pin_fault_and_control_are_focused_and_repeatable",
                ),
                "valid_control_fixtures": (
                    "tests.test_component_return_pin_domains.test_common_return_pins_are_a_quiet_control",
                    "tests.test_verify_component_return_pin_domains.test_common_and_dnp_returns_are_quiet_gate_controls",
                    "tests.test_component_named_return_pin_native_fixture_lane.test_native_named_component_return_pin_fault_and_control_are_focused_and_repeatable",
                ),
            }
        )
    }
)
