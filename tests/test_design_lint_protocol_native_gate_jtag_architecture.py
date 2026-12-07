"""Keep JTAG COM-context native cases attached to their active rule."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog

pytestmark = [pytest.mark.design_lint, pytest.mark.catalog_lint, pytest.mark.architecture]

RULE_ID = "bus.jtag_signal_on_named_rail"
NATIVE_FIXTURE = "KICAD_RUN_NATIVE_JTAG_SIGNAL_NAMED_RAIL_FIXTURES"
NATIVE_TEST = (
    "tests.test_jtag_signal_named_rail_native_fixture_lane."
    "test_native_jtag_com_global_power_symbol_fault_and_control_repeat"
)


def test_jtag_com_context_native_case_is_registered_with_the_rule() -> None:
    rule = next(entry for entry in rule_catalog().rules if entry.rule_id == RULE_ID)

    assert NATIVE_FIXTURE in rule.required_native_fixtures
    assert NATIVE_TEST in rule.fault_fixtures
    assert NATIVE_TEST in rule.valid_control_fixtures
