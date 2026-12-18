"""Verify correlated precharge extrema against ideal charge redistribution."""

import pytest

from kicad_tooling.hwrepo.capacitor_initial_voltage import initial_voltage_checks
from tests.test_capacitor_series_sharing import initial_voltage_stack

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
