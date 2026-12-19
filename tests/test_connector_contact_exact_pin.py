"""Rated connector contact identity includes the native pin number's case."""

import pytest

from kicad_tooling.hwrepo.connector_contact_ratings import connector_contact_rating_checks
from tests.test_connector_contact_ratings import contact, netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("requested", ("A", "a"))
def test_contact_number_case_is_preserved(requested: str) -> None:
    observed = netlist()
    observed = observed.model_copy(
        update={
            "component_pin_numbers": {"J1": ("A", "2")},
            "nets": {"VBUS": ("J1.A",), "GND": ("J1.2",)},
            "pin_functions": {"J1.A": "VBUS", "J1.2": "GND"},
        }
    )
    spec = (
        requirement()
        .requirements[0]
        .model_copy(
            update={
                "native_pin_numbers": ("A", "2"),
                "contacts": (contact(pin_number=requested),),
            }
        )
    )
    analysis = requirement().model_copy(update={"requirements": (spec,)})
    rows = connector_contact_rating_checks(analysis, observed)
    assignment = next(row for row in rows if row.id.endswith("/assignment"))
    assert assignment.status == ("PASS" if requested == "A" else "FAIL")
