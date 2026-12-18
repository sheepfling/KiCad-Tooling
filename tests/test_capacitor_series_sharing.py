"""Synthetic ideal series-capacitor voltage-sharing controls."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_series_models import (
    SeriesCapacitorMember,
    SeriesCapacitorSharing,
)
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_component_voltage_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def series_spec(stack_voltage=24.0):
    spec = requirement()
    first = spec.requirements[0].model_copy(
        update={
            "id": "upper",
            "nets": ("VINPUT", "MID"),
            "maximum_expected_voltage_v": round(stack_voltage * 2 / 3, 10),
        }
    )
    second = first.model_copy(
        update={"id": "lower", "reference": "C2", "pins": ("C2.1", "C2.2"), "nets": ("MID", "GND")}
    )
    group = SeriesCapacitorSharing(
        id="stack",
        maximum_stack_voltage_v=stack_voltage,
        basis="Synthetic ideal transient capacitive sharing, no midpoint load",
        members=(
            SeriesCapacitorMember(
                requirement_id="upper",
                minimum_capacitance_f=1,
                maximum_capacitance_f=1,
                basis="Synthetic upper",
            ),
            SeriesCapacitorMember(
                requirement_id="lower",
                minimum_capacitance_f=1,
                maximum_capacitance_f=2,
                basis="Synthetic lower",
            ),
        ),
    )
    return type(spec).model_validate(
        {**spec.model_dump(), "requirements": (first, second), "series_sharing": (group,)}
    )


def series_netlist():
    source = netlist()
    return source.model_copy(
        update={
            "components": {"C1": source.components["C1"], "C2": source.components["C1"]},
            "component_symbols": {"C1": "Device:C", "C2": "Device:C"},
            "component_pin_numbers": {"C1": ("1", "2"), "C2": ("1", "2")},
            "nets": {"VINPUT": ("C1.1",), "MID": ("C1.2", "C2.1"), "GND": ("C2.2",)},
        }
    )


def single_short_stack(rating: float):
    spec = series_spec(19.2)
    group = spec.series_sharing[0].model_copy(
        update={"single_short_fault_basis": "Synthetic single short"}
    )
    requirements = tuple(
        item.model_copy(
            update={"rated_working_voltage_v": rating, "maximum_expected_voltage_v": 19.2}
        )
        for item in spec.requirements
    )
    return spec.model_copy(
        update={"series_sharing": (group,), "requirements": requirements}
    ), series_netlist()


@pytest.mark.parametrize(("rating", "expected"), ((24, "PASS"), (23, "FAIL")))
def test_single_short_requires_full_stack_voltage(rating, expected):
    spec, observed = single_short_stack(rating)
    checks = component_voltage_rating_checks(spec, observed)
    faults = [c for c in checks if c.id.endswith("/single-short-voltage")]
    assert len(faults) == 2
    assert all(c.status == expected and c.observed == 19.2 for c in faults)


def test_single_short_requires_exactly_two_members():
    spec = series_spec()
    group = spec.series_sharing[0]
    with pytest.raises(ValidationError, match="exactly two"):
        type(group).model_validate(
            {
                **group.model_dump(),
                "members": (*group.members, group.members[0]),
                "single_short_fault_basis": "Synthetic",
            }
        )


def initial_voltage_stack(rating: float):
    spec = series_spec(24)
    group = spec.series_sharing[0]
    members = tuple(
        member.model_copy(
            update={
                "initial_voltage_min_v": 4,
                "initial_voltage_max_v": 6,
                "initial_voltage_basis": "Synthetic precharge range",
            }
        )
        for member in group.members
    )
    group = group.model_copy(update={"members": members})
    requirements = tuple(
        item.model_copy(
            update={"rated_working_voltage_v": rating, "maximum_expected_voltage_v": 16.67}
        )
        for item in spec.requirements
    )
    return spec.model_copy(
        update={"series_sharing": (group,), "requirements": requirements}
    ), series_netlist()


@pytest.mark.parametrize(("rating", "expected"), ((20, "PASS"), (19, "FAIL")))
def test_initial_voltage_bounds_include_precharge(rating, expected):
    spec, observed = initial_voltage_stack(rating)
    check = next(
        c
        for c in component_voltage_rating_checks(spec, observed)
        if c.id == "capacitor-series/stack/upper/initial-voltage-bound"
    )
    assert check.status == expected
    assert check.observed == pytest.approx(6 + 14 * 2 / 3)


def discharge_stack(allowance: float):
    spec, observed = initial_voltage_stack(40)
    group = spec.series_sharing[0].model_copy(
        update={
            "minimum_discharge_stack_voltage_v": 0,
            "discharge_basis": "Synthetic monotonic discharge",
        }
    )
    requirements = tuple(
        item.model_copy(
            update={
                "maximum_expected_reverse_voltage_v": 3,
                "allowable_reverse_voltage_v": allowance,
                "reverse_voltage_basis": "Synthetic reverse rating",
            }
        )
        for item in spec.requirements
    )
    return spec.model_copy(
        update={"series_sharing": (group,), "requirements": requirements}
    ), observed


@pytest.mark.parametrize(("allowance", "expected"), ((3, "PASS"), (2.6, "FAIL")))
def test_discharge_reverse_voltage(allowance, expected):
    spec, observed = discharge_stack(allowance)
    check = next(
        c
        for c in component_voltage_rating_checks(spec, observed)
        if c.id == "capacitor-series/stack/upper/discharge-reverse-voltage"
    )
    assert check.status == expected
    assert check.observed == pytest.approx(10 * 2 / 3 - 4)


@pytest.mark.parametrize(("voltage", "expected"), ((19.2, "PASS"), (24, "FAIL")))
def test_series_worst_case_uses_unequal_capacitance_bounds(voltage, expected):
    checks = {
        c.id: c for c in component_voltage_rating_checks(series_spec(voltage), series_netlist())
    }
    upper = checks["capacitor-series/stack/upper/voltage"]
    assert upper.status == expected
    assert upper.observed == pytest.approx(voltage * 2 / 3)
    assert checks["capacitor-series/stack/lower/voltage"].observed == pytest.approx(voltage / 2)


def test_series_requires_all_native_members_and_ordered_topology():
    spec = series_spec()
    observed = series_netlist().model_copy(update={"dnp_components": ("C2",)})
    checks = component_voltage_rating_checks(spec, observed)
    assert all(
        c.status == "NOT_APPLICABLE"
        for c in checks
        if c.id.startswith("capacitor-series/") and c.id.endswith("/voltage")
    )
    assert next(c for c in checks if c.id == "capacitor-series/stack/topology").status == "FAIL"
    source = series_netlist()
    branched = source.model_copy(update={"nets": {**source.nets, "MID": ("C1.2", "C2.1", "R1.1")}})
    checks = component_voltage_rating_checks(spec, branched)
    assert all(
        c.status == "NOT_APPLICABLE"
        for c in checks
        if c.id.startswith("capacitor-series/") and c.id.endswith("/voltage")
    )
    assert next(c for c in checks if c.id == "capacitor-series/stack/topology").status == "FAIL"
    group = spec.series_sharing[0]
    with pytest.raises(ValidationError, match="ordered net chain"):
        type(spec).model_validate(
            {
                **spec.model_dump(),
                "series_sharing": (
                    group.model_copy(update={"members": tuple(reversed(group.members))}),
                ),
            }
        )
    with pytest.raises(ValidationError, match="Minimum capacitance"):
        SeriesCapacitorMember(
            requirement_id="upper",
            minimum_capacitance_f=2,
            maximum_capacitance_f=1,
            basis="Synthetic",
        )
