"""Extra or conflicting native contact evidence invalidates ratings."""

import pytest

from kicad_tooling.hwrepo.connector_contact_ratings import connector_contact_rating_checks
from tests.test_connector_contact_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("field", ("net", "open", "function", "type", "spelling"))
def test_extra_or_conflicting_contact_evidence(field: str) -> None:
    source = netlist()
    updates = {
        "net": {"nets": {**source.nets, "EXTRA": ("J1.3",)}},
        "open": {"unconnected_nets": {"open": ("J1.3",)}},
        "function": {"pin_functions": {**source.pin_functions, "J1.3": "AUX"}},
        "type": {"pin_electrical_types": {"J1.3": "input"}},
        "spelling": {"pin_electrical_types": {"j1.1": "power_in"}},
    }
    observed = source.model_copy(update=updates[field])
    checks = connector_contact_rating_checks(requirement(), observed)
    assert checks[0].status == "FAIL"
    assert checks[-1].status == "NOT_APPLICABLE"


def test_unrelated_inventory_does_not_invalidate_connector() -> None:
    source = netlist()
    observed = source.model_copy(update={"pin_electrical_types": {"J2.3": "input"}})
    checks = connector_contact_rating_checks(requirement(), observed)
    assert checks[0].status == checks[-1].status == "PASS"


@pytest.mark.parametrize("fault", ("no-connect", "repeated", "extra-contact"))
def test_unreliable_native_contact_cannot_support_rating(fault: str) -> None:
    source = netlist()
    if fault == "no-connect":
        observed = source.model_copy(
            update={"pin_electrical_types": {**source.pin_electrical_types, "J1.1": "no_connect"}}
        )
    elif fault == "repeated":
        observed = source.model_copy(
            update={"nets": {**source.nets, "VBUS": (*source.nets["VBUS"], "J1.1")}}
        )
    else:
        observed = source.model_copy(update={"nets": {**source.nets, "EXTRA": ("J1.3",)}})
    checks = connector_contact_rating_checks(requirement(), observed)
    assert checks[-1].status == "NOT_APPLICABLE"
