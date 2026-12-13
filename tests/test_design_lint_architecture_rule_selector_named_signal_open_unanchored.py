"""Guard focused collection for unanchored named signal open review."""

from __future__ import annotations

import pytest

from tests.design_lint_rule_selector_support import collect_rule_nodes

RULE_ID = "connector.footprint_named_signal_open_outlier_unanchored"
pytestmark = [pytest.mark.design_lint, pytest.mark.architecture]


def test_rule_selector_collects_only_its_signal_open_regressions() -> None:
    result = collect_rule_nodes(RULE_ID)
    assert result.returncode == 0, result.stdout + result.stderr
    selected = {line for line in result.stdout.splitlines() if line.startswith("tests/")}

    expected = {
        (
            "tests/test_connector_footprint_named_signal_unanchored_open.py::"
            "test_unanchored_named_signal_open_is_opt_in_review_candidate"
        ),
        (
            "tests/test_connector_footprint_named_signal_unanchored_open.py::"
            "test_anchored_all_open_and_ineligible_signal_opens_are_controls"
        ),
        *{
            "tests/test_connector_footprint_named_signal_unanchored_open.py::"
            f"test_explicit_native_signal_electrical_types_are_supported[{electrical_type}]"
            for electrical_type in (
                "input",
                "output",
                "bidirectional",
                "tri_state",
                "open_collector",
                "open_emitter",
            )
        },
        (
            "tests/test_connector_footprint_named_signal_unanchored_open.py::"
            "test_unanchored_named_signal_open_obeys_mode_and_exact_ignore"
        ),
        (
            "tests/test_connector_footprint_named_signal_unanchored_open.py::"
            "test_unanchored_named_signal_open_is_stable_under_mapping_order"
        ),
        (
            "tests/test_connector_footprint_named_signal_unanchored_open_parity.py::"
            "test_unanchored_named_signal_open_matches_cli_and_mcp"
        ),
        (
            "tests/test_connector_footprint_named_signal_unanchored_open_native_fixture_lane.py::"
            "test_native_unanchored_named_signal_open_fault_control_repeatably[controller-10.0.0]"
        ),
        (
            "tests/test_connector_footprint_named_signal_unanchored_open_native_fixture_lane.py::"
            "test_native_unanchored_named_signal_open_fault_control_repeatably[raspberry-pi-status-led-10.0.5]"
        ),
    }
    allowed_modules = {
        "tests/test_connector_footprint_named_signal_unanchored_open.py",
        "tests/test_connector_footprint_named_signal_unanchored_open_parity.py",
        "tests/test_connector_footprint_named_signal_unanchored_open_native_fixture_lane.py",
    }

    assert expected <= selected
    assert all(item.split("::", 1)[0] in allowed_modules for item in selected)
    assert any(
        "test_unanchored_named_signal_fixture_sources_match_reviewed_hashes" in item
        for item in selected
    )
    assert any(
        "test_unanchored_named_signal_sources_are_registered_for_native_capture" in item
        for item in selected
    )
