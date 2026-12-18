"""Bind series-capacitor nominal values to source evidence."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_capacitor_series_sharing import series_netlist, series_spec

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def _spec():
    spec = series_spec()
    group = spec.series_sharing[0]
    member = type(group.members[0]).model_validate(
        {
            **group.members[0].model_dump(),
            "minimum_nominal_capacitance_f": 1e-6,
            "maximum_nominal_capacitance_f": 2e-6,
            "nominal_capacitance_basis": "Synthetic nominal range",
        }
    )
    group = group.model_copy(update={"members": (member, group.members[1])})
    return spec.model_copy(update={"series_sharing": (group,)})


@pytest.mark.parametrize(
    ("value", "status"), [("1uF", "PASS"), ("2uF", "PASS"), ("3uF", "FAIL"), ("unknown", "FAIL")]
)
def test_series_nominal_value_gates_sharing(value: str, status: str) -> None:
    observed = series_netlist()
    part = observed.components["C1"].model_copy(update={"value": value})
    observed = observed.model_copy(update={"components": {**observed.components, "C1": part}})
    checks = component_voltage_rating_checks(_spec(), observed)
    assert next(c for c in checks if c.id.endswith("/nominal-capacitance")).status == status
    assert next(c for c in checks if c.id == "capacitor-series/stack/topology").status == status


def test_nominal_bounds_require_basis_and_order() -> None:
    member = _spec().series_sharing[0].members[0]
    for update in ({"nominal_capacitance_basis": None}, {"minimum_nominal_capacitance_f": 3e-6}):
        with pytest.raises(ValidationError):
            type(member).model_validate({**member.model_dump(), **update})


@pytest.mark.parametrize(("value", "status"), (("1.5uF", "PASS"), ("1uF", "FAIL"), ("2uF", "FAIL")))
def test_native_nominal_tolerance_must_fit_effective_bounds(value, status):
    spec = _spec()
    group = spec.series_sharing[0]
    member = type(group.members[0]).model_validate(
        {
            **group.members[0].model_dump(),
            "minimum_capacitance_f": 1.2e-6,
            "maximum_capacitance_f": 1.8e-6,
            "capacitance_tolerance_fraction": 0.2,
            "capacitance_tolerance_basis": "Synthetic tolerance",
        }
    )
    spec = spec.model_copy(
        update={
            "series_sharing": (group.model_copy(update={"members": (member, group.members[1])}),)
        }
    )
    observed = series_netlist()
    observed = observed.model_copy(
        update={
            "components": {
                **observed.components,
                "C1": observed.components["C1"].model_copy(update={"value": value}),
            }
        }
    )
    checks = component_voltage_rating_checks(spec, observed)
    assert next(c for c in checks if c.id.endswith("/nominal-capacitance")).status == status
    assert next(c for c in checks if c.id == "capacitor-series/stack/topology").status == status


def test_tolerance_requires_feasible_nominal_and_effective_bounds():
    member = _spec().series_sharing[0].members[0]
    for update in (
        {"capacitance_tolerance_fraction": 0.2},
        {
            "capacitance_tolerance_fraction": 0.2,
            "capacitance_tolerance_basis": "Synthetic",
            "minimum_capacitance_f": 2e-6,
            "maximum_capacitance_f": 2.1e-6,
        },
    ):
        with pytest.raises(ValidationError, match="tolerance"):
            type(member).model_validate({**member.model_dump(), **update})
