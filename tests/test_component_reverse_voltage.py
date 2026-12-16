"""Check reviewed reverse-voltage envelopes for exact two-pin components."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_rating_models import ComponentVoltageRatingRequirement
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_component_voltage_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def reverse_voltage_spec(stress: float, allowance: float):
    spec = requirement()
    (item,) = spec.requirements
    item = ComponentVoltageRatingRequirement.model_validate(
        {
            **item.model_dump(),
            "maximum_expected_reverse_voltage_v": stress,
            "allowable_reverse_voltage_v": allowance,
            "reverse_voltage_basis": "Synthetic operating and transient envelope",
        }
    )
    return spec.model_copy(update={"requirements": (item,)})


@pytest.mark.parametrize(
    "stress,expected", ((0.0, "PASS"), (0.1, "PASS"), (0.10000000000000002, "FAIL"))
)
def test_reverse_voltage_limit_is_inclusive(stress: float, expected: str) -> None:
    checks = component_voltage_rating_checks(reverse_voltage_spec(stress, 0.1), netlist())
    assert checks[-1].id.endswith("/reverse-voltage")
    assert checks[-1].status == expected
    assert "Synthetic operating" in checks[-1].detail


@pytest.mark.parametrize("fault", ("wrong-part-id", "wrong-net", "dnp"))
def test_reverse_voltage_requires_current_component_evidence(fault: str) -> None:
    assert (
        component_voltage_rating_checks(reverse_voltage_spec(1.0, 0.1), netlist(fault=fault))[
            -1
        ].status
        == "NOT_APPLICABLE"
    )


@pytest.mark.parametrize(
    "fields",
    (
        {"maximum_expected_reverse_voltage_v": 1.0},
        {"allowable_reverse_voltage_v": 0.0, "reverse_voltage_basis": "basis"},
        {
            "maximum_expected_reverse_voltage_v": -1.0,
            "allowable_reverse_voltage_v": 0.0,
            "reverse_voltage_basis": "basis",
        },
        {
            "maximum_expected_reverse_voltage_v": float("inf"),
            "allowable_reverse_voltage_v": 0.0,
            "reverse_voltage_basis": "basis",
        },
    ),
)
def test_reverse_voltage_requires_complete_finite_nonnegative_fields(
    fields: dict[str, object],
) -> None:
    (item,) = requirement().requirements
    with pytest.raises(ValidationError):
        ComponentVoltageRatingRequirement.model_validate({**item.model_dump(), **fields})


def test_unconfigured_reverse_voltage_preserves_existing_checks() -> None:
    assert not any(
        check.id.endswith("/reverse-voltage")
        for check in component_voltage_rating_checks(requirement(), netlist())
    )


def test_rating_pin_requires_a_component_and_pin_number() -> None:
    (item,) = requirement().requirements
    with pytest.raises(ValidationError, match="pins must belong"):
        ComponentVoltageRatingRequirement.model_validate(
            {**item.model_dump(), "pins": ("C1", "C1.2")}
        )


@pytest.mark.parametrize("reverse", (False, True))
def test_nonzero_voltage_cannot_be_declared_across_one_net(reverse: bool) -> None:
    (item,) = reverse_voltage_spec(0.1, 0.1).requirements
    fields = {
        **item.model_dump(),
        "nets": ("GND", "GND"),
        "maximum_expected_voltage_v": 0.0 if reverse else 1.0,
        "maximum_expected_reverse_voltage_v": 0.1 if reverse else 0.0,
    }
    with pytest.raises(ValidationError, match="distinct declared nets"):
        ComponentVoltageRatingRequirement.model_validate(fields)
    fields["maximum_expected_voltage_v"] = 0.0
    fields["maximum_expected_reverse_voltage_v"] = 0.0
    assert ComponentVoltageRatingRequirement.model_validate(fields).nets == ("GND", "GND")
