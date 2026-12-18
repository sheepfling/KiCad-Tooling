"""Verify correlated precharge extrema against ideal charge redistribution."""

import pytest

from kicad_tooling.hwrepo.capacitor_discharge import discharge_reverse_checks
from kicad_tooling.hwrepo.capacitor_initial_voltage import initial_voltage_checks
from tests.test_capacitor_series_sharing import discharge_stack, initial_voltage_stack

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def test_each_member_maximum_is_included_in_initial_stack() -> None:
    spec, _ = initial_voltage_stack(40)
    group = spec.series_sharing[0]
    requirements = {item.id.casefold(): item for item in spec.requirements}
    checks = {row.id: row for row in initial_voltage_checks(group, requirements, True)}
    assert checks["capacitor-series/stack/upper/initial-voltage-bound"].observed == pytest.approx(
        6 + (24 - 6 - 4) * 2 / 3
    )
    assert checks["capacitor-series/stack/lower/initial-voltage-bound"].observed == pytest.approx(
        6 + (24 - 6 - 4) / 2
    )


def test_discharge_uses_target_minimum_in_initial_stack() -> None:
    spec, _ = discharge_stack(3)
    checks = {
        row.id: row
        for row in discharge_reverse_checks(
            spec.series_sharing[0], {r.id.casefold(): r for r in spec.requirements}, True
        )
    }
    assert checks[
        "capacitor-series/stack/upper/discharge-reverse-voltage"
    ].observed == pytest.approx((4 + 6) * 2 / 3 - 4)
