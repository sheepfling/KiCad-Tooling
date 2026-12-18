"""Keep mapped power-sequence gate tests available to focused rule selectors."""

from __future__ import annotations

import pytest

from tests.design_lint_rule_selector_support import collect_rule_nodes
from tests.power_sequence_support import RULE_ID

GATE_PATH = "tests/test_verify_mapped_power_sequence.py"
DIRECT_PATHS = (
    "tests/test_power_sequences.py",
    "tests/test_power_sequence_cycles.py",
    "tests/test_power_sequence_open_pins.py",
    "tests/test_power_sequence_timing.py",
    "tests/test_power_sequence_shutdown.py",
    "tests/test_power_sequence_shutdown_parity.py",
    "tests/test_power_sequence_pullup.py",
    "tests/test_power_sequence_voltage.py",
    "tests/test_power_sequence_sink.py",
    "tests/test_power_sequence_rise.py",
    "tests/test_power_sequence_fall.py",
    "tests/test_power_sequence_high_leakage.py",
    "tests/test_power_sequence_high_source_load.py",
    "tests/test_power_sequence_resistance_tolerance.py",
    "tests/test_power_sequence_resistor_power.py",
    "tests/test_power_sequence_resistor_voltage.py",
    "tests/test_power_sequence_low_source_load.py",
    "tests/test_power_sequence_clamp.py",
    "tests/test_power_sequence_off_source_load.py",
    "tests/test_power_sequence_power_off.py",
    "tests/test_power_sequence_map_consistency.py",
)
NATIVE_PATH = "tests/test_power_sequence_native_fixture_lane.py"
TAG_PATH = "tests/test_lint_tag_selection_mapped_power_sequence.py"

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.architecture,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_selector_collects_project_gate_faults_controls_and_native_fixture() -> None:
    result = collect_rule_nodes(
        RULE_ID,
        test_paths=(GATE_PATH, *DIRECT_PATHS, NATIVE_PATH, TAG_PATH),
    )
    assert result.returncode == 0, result.stdout + result.stderr
    for expected_node in (
        f"{GATE_PATH}::test_mapped_sequence_mismatch_reaches_project_gates[verify]",
        f"{GATE_PATH}::test_project_policy_controls_mapped_sequence_finding[exact-ignore-check_all]",
        f"{GATE_PATH}::test_satisfied_sequence_map_remains_quiet[check_all]",
        f"{GATE_PATH}::test_unconfigured_sequence_check_does_not_infer_requirements[verify]",
        f"{NATIVE_PATH}::test_control_fault_and_cycle_repeat_on_pinned_kicad_versions[controller-kicad-10-0-0]",
        f"{TAG_PATH}::test_mapped_power_sequence_tag_requires_its_native_fixture",
        "tests/test_power_sequence_timing.py::test_reviewed_timing_bounds_and_decimal_boundary[0.29-True]",
        "tests/test_power_sequence_off_source_load.py::test_power_off_clamp_includes_simultaneous_source[0.1-True]",
        "tests/test_power_sequence_high_source_load.py::test_high_source_load_includes_resistance_tolerance[10-True]",
        "tests/test_power_sequence_fall.py::test_fall_time_limit[0.01-True]",
        "tests/test_power_sequence_resistor_voltage.py::test_working_voltage_inclusive_boundary[6.59-True]",
    ):
        assert expected_node in result.stdout
