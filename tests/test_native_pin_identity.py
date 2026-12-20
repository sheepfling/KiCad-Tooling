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


@pytest.mark.parametrize("fault", ("none", "open", "duplicate", "unknown", "no-connect"))
def test_case_distinct_native_numbers_remain_separate(fault: str) -> None:
    observed = netlist()
    nets = {**observed.nets, "VBUS": ("j1.A",), "GND": ("J1.a",)}
    if fault == "duplicate":
        nets["OTHER"] = ("J1.a",)
    if fault == "unknown":
        nets["OTHER"] = ("J1.Z",)
    observed = observed.model_copy(
        update={
            "component_pin_numbers": {**observed.component_pin_numbers, "J1": ("A", "a")},
            "nets": nets,
            "unconnected_nets": {"open": ("J1.a",)} if fault == "open" else {},
            "pin_electrical_types": {"J1.a": "no_connect"} if fault == "no-connect" else {},
        }
    )
    assignments = exact_native_pin_assignments(observed)
    assert (("j1", "A") in assignments) is (fault != "unknown")
    assert (("j1", "a") in assignments) is (fault == "none")
