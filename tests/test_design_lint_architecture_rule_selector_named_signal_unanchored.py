"""Guard focused selection for the unanchored named-signal connector rule."""

from __future__ import annotations

import pytest

from tests.design_lint_rule_selector_support import collect_rule_nodes

RULE_ID = "connector.footprint_named_signal_all_open_unanchored"
pytestmark = [pytest.mark.design_lint, pytest.mark.architecture]


def test_rule_selector_collects_only_its_named_signal_regressions() -> None:
    result = collect_rule_nodes(RULE_ID)
    assert result.returncode == 0, result.stdout + result.stderr
    selected = {line for line in result.stdout.splitlines() if line.startswith("tests/")}

    expected = {
        (
            "tests/test_connector_footprint_named_signal_all_open_unanchored.py::"
            "test_unanchored_named_signal_all_open_is_default_off_review_candidate"
        ),
        (
            "tests/test_connector_footprint_all_open_candidate_evidence.py::"
            "test_unanchored_named_signal_all_open_retains_exact_peer_scan"
        ),
        (
            "tests/test_design_lint_mcp_parity_named_signal_unanchored_all_open.py::"
            "test_unanchored_named_signal_all_open_matches_cli_and_mcp"
        ),
        (
            "tests/test_connector_footprint_named_signal_all_open_native_fixture_lane.py::"
            "test_native_unanchored_named_signal_all_open_fault_control_repeatably[controller-10.0.0]"
        ),
        (
            "tests/test_connector_footprint_named_signal_all_open_native_fixture_lane.py::"
            "test_native_unanchored_named_signal_all_open_fault_control_repeatably[raspberry-pi-status-led-10.0.5]"
        ),
    }
    allowed_modules = {
        "tests/test_connector_footprint_named_signal_all_open_unanchored.py",
        "tests/test_connector_footprint_all_open_candidate_evidence.py",
        "tests/test_design_lint_mcp_parity_named_signal_unanchored_all_open.py",
        "tests/test_connector_footprint_named_signal_all_open_native_fixture_lane.py",
    }

    assert expected <= selected
    assert all(item.split("::", 1)[0] in allowed_modules for item in selected)
    assert not any(
        "test_connector_footprint_named_signal_all_open.py::" in item for item in selected
    )
