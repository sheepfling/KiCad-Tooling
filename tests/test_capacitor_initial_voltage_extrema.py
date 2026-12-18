"""Verify correlated precharge extrema against ideal charge redistribution."""

from itertools import product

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


def test_bounds_match_independent_corner_enumeration() -> None:
    spec, _ = discharge_stack(3)
    group = spec.series_sharing[0]
    ratings = {item.id.casefold(): item for item in spec.requirements}
    forward = {row.id: row.observed for row in initial_voltage_checks(group, ratings, True)}
    reverse = {row.id: row.observed for row in discharge_reverse_checks(group, ratings, True)}
    members = group.members
    for index, member in enumerate(members):
        forward_corners, reverse_corners = [], []
        for capacitances in product(
            *((m.minimum_capacitance_f, m.maximum_capacitance_f) for m in members)
        ):
            inverses = [1 / capacitance for capacitance in capacitances]
            share = inverses[index] / sum(inverses)
            for initial in product(
                *((m.initial_voltage_min_v, m.initial_voltage_max_v) for m in members)
            ):
                stack = sum(initial)
                forward_corners.append(
                    initial[index] + (group.maximum_stack_voltage_v - stack) * share
                )
                reverse_corners.append(
                    max(
                        0,
                        (stack - group.minimum_discharge_stack_voltage_v) * share - initial[index],
                    )
                )
        prefix = f"capacitor-series/{group.id}/{member.requirement_id}"
        assert forward[f"{prefix}/initial-voltage-bound"] == pytest.approx(max(forward_corners))
        assert reverse[f"{prefix}/discharge-reverse-voltage"] == pytest.approx(max(reverse_corners))
