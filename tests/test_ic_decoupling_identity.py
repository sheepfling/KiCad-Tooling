"""Shared IC identities and return pins must agree across decoupling maps."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.ic_decoupling_models import IcDecouplingMap
from tests.design_lint_fixtures.ic_decoupling import ic_decoupling_map

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


def _two_supplies():
    data = ic_decoupling_map().model_dump()
    first = data["requirements"][0]
    first["return_pin"] = "U1.2"
    second = {
        **first,
        "id": "second-supply",
        "power_pin": "U1.3",
        "capacitors": (
            {
                **first["capacitors"][0],
                "reference": "C2",
                "power_pin": "C2.1",
                "return_pin": "C2.2",
            },
        ),
    }
    data["requirements"] = (first, second)
    return data


def test_shared_ic_and_return_are_consistent():
    assert IcDecouplingMap.model_validate(_two_supplies())


@pytest.mark.parametrize(
    ("field", "value", "message"),
    (
        ("expected_ic_symbol", "Synthetic:Other", "shared IC identity"),
        ("expected_ic_footprint", "Synthetic:Other", "shared IC identity"),
        ("expected_ic_value", "Other", "shared IC identity"),
        ("expected_ic_part_id", "OTHER", "shared IC identity"),
        ("return_net", "OTHER_RETURN", "disagree on net"),
    ),
)
def test_conflicting_shared_ic_declarations_are_rejected(field, value, message):
    data = _two_supplies()
    data["requirements"][1][field] = value
    with pytest.raises(ValidationError, match=message):
        IcDecouplingMap.model_validate(data)
