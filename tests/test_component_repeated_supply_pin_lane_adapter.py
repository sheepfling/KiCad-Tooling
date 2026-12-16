"""Test the synthetic adapter around the repeated supply-pin native lane."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_component_repeated_supply_pin import (
    REPEATED_SUPPLY_PIN_CASES,
    RULE_ID,
)
from kicad_tooling.hwrepo.models import NetlistContract
from tests.component_power_pin_native_support import assert_mocked_component_power_pin_lane
from tests.design_lint_fixtures.repeated_supply_pin_native import (
    native_repeated_supply_pin_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def _observed_cases() -> dict[str, NetlistContract]:
    return {
        REPEATED_SUPPLY_PIN_CASES[0]: native_repeated_supply_pin_netlist(),
        REPEATED_SUPPLY_PIN_CASES[1]: native_repeated_supply_pin_netlist(split=False),
    }


def test_repeated_supply_pin_lane_exports_only_fault_and_control(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from kicad_tooling.ci_hosted_component_repeated_supply_pin_lane import (
        repeated_supply_pin_fixture_lane,
    )

    assert_mocked_component_power_pin_lane(
        tmp_path,
        monkeypatch,
        lane=repeated_supply_pin_fixture_lane,
        cases=REPEATED_SUPPLY_PIN_CASES,
        observed_contracts=_observed_cases(),
        stage_prefix="repeated-supply-pin-fixture",
        fault_case=REPEATED_SUPPLY_PIN_CASES[0],
        expected_rule_id=RULE_ID,
        expected_subject="U1 (Lint:MultiSupplyIC): VDD supply pins",
        expected_control_status="REVIEW",
        expected_control_findings="power.ic_rail_without_fitted_capacitor",
    )
