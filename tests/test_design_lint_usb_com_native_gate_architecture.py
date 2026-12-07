"""Keep contextual USB COM fixture wiring visible to the native-gate catalog."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.catalog_lint,
    pytest.mark.architecture,
]


def test_usb_com_context_fixture_is_registered_for_native_rule_gate() -> None:
    rule = next(
        entry for entry in rule_catalog().rules if entry.rule_id == "bus.usb_signal_on_named_rail"
    )
    fixture = (
        "tests.test_usb_com_global_power_symbol_native_fixture_lane."
        "test_native_usb_com_global_power_symbol_fault_and_control_repeat"
    )

    assert "KICAD_RUN_NATIVE_USB_COM_GLOBAL_POWER_SYMBOL_FIXTURES" in (
        rule.required_native_fixtures
    )
    assert fixture in rule.fault_fixtures
    assert fixture in rule.valid_control_fixtures
