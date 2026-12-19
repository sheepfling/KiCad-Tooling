"""Malformed native records cannot establish an exact pin assignment."""

import pytest

from kicad_tooling.hwrepo.native_pin_evidence import exact_native_pin_assignments
from kicad_tooling.hwrepo.native_pin_identity import is_native_pin_reference, native_pin_key
from tests.test_connector_contact_ratings import netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize("pin", ("J1", ".1", "J1.", "J1.1.2"))
def test_malformed_native_pin_is_not_an_exact_assignment(pin: str) -> None:
    observed = netlist()
    observed = observed.model_copy(update={"nets": {**observed.nets, "OTHER": (pin,)}})
    assert not is_native_pin_reference(pin)
    assignments = exact_native_pin_assignments(observed)
    if pin == "J1.":
        assert ("j1", "1") not in assignments
    else:
        assert assignments[("j1", "1")] == "VBUS"


def test_reference_folding_preserves_number() -> None:
    assert native_pin_key("U1.A") == ("u1", "A")
    assert native_pin_key("u1.a") != native_pin_key("U1.A")
