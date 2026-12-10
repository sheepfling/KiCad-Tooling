"""Focused design-lint selector cases for the power theme."""

from __future__ import annotations

POWER_RULE_NODE_CASES = (
    (
        "power.pin_function_net_role_conflict",
        "tests/test_power_pin_net_roles.py::test_positive_supply_pin_on_return_net",
    ),
    (
        "power.regulator_required_passive_topology_mismatch",
        "tests/test_regulator_required_passives.py::test_missing_required_compensation_passive_is_reviewed",
    ),
    (
        "power.named_supply_pin_on_negative_rail",
        "tests/test_power_negative_rail.py::test_named_supply_pin_on_negative_rail_is_reviewed",
    ),
    (
        "power.mapped_sequence_dependency_mismatch",
        "tests/test_power_sequence_native_fixture_lane.py::test_control_fault_and_cycle_repeat_on_pinned_kicad_versions",
    ),
)
