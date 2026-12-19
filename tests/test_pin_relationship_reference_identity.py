"""Reference identity and fitted-state controls for pin relationships."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.electrical import pin_relationship_checks
from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)
from tests.test_electrical_return_contracts import isolated_ground_inputs

pytestmark = [pytest.mark.design_lint, pytest.mark.return_path_lint, pytest.mark.evidence_lint]


def _spec(pins: tuple[str, ...] = ("u1.2", "j1.2")) -> PinConnectivityAnalysis:
    return PinConnectivityAnalysis(
        basis="Synthetic pinout",
        rules=(
            PinRelationshipRule(
                id="return", basis="Synthetic return", topology="common_net", pins=pins, net="GND"
            ),
        ),
    )


def test_reference_case_matches_native():
    _, observed = isolated_ground_inputs()
    assert pin_relationship_checks(_spec(), observed)[0].status == "PASS"


def test_dnp_pin_does_not_satisfy_required_connection():
    _, observed = isolated_ground_inputs()
    observed = observed.model_copy(update={"dnp_components": ("J1",)})
    result = pin_relationship_checks(_spec(), observed)[0]
    assert result.status == "FAIL"
    assert "DNP pins=['j1.2']" in result.detail


def test_case_variant_cannot_count_as_two_pins():
    with pytest.raises(ValidationError, match="pins must be unique"):
        _spec(("J1.2", "j1.2"))


@pytest.mark.parametrize("pin", ("J1", "J1.2.3"))
def test_relationship_rejects_non_pin_references(pin: str) -> None:
    with pytest.raises(ValidationError, match="exact reference.pin"):
        _spec((pin, "U1.2"))


def test_alphanumeric_pin_number_is_supported() -> None:
    assert _spec(("J1.A1", "U1.B2")).rules[0].pins == ("J1.A1", "U1.B2")


@pytest.mark.parametrize("case", ("component", "inventory", "pin", "inventory-number"))
def test_ambiguous_native_identity_cannot_satisfy_relationship(case: str) -> None:
    _, observed = isolated_ground_inputs()
    if case == "component":
        observed = observed.model_copy(
            update={"components": {**observed.components, "u1": observed.components["U1"]}}
        )
    elif case == "inventory":
        observed = observed.model_copy(
            update={"component_pin_numbers": {"U1": ("2",), "u1": ("2",)}}
        )
    elif case == "inventory-number":
        observed = observed.model_copy(
            update={
                "component_pin_numbers": {**observed.component_pin_numbers, "U1": ("2", "a", "A")}
            }
        )
    else:
        observed = observed.model_copy(update={"pin_functions": {"u1.2": "GND"}})
    assert pin_relationship_checks(_spec(), observed)[0].status == "FAIL"


@pytest.mark.parametrize("case", ("repeated", "no_connect"))
def test_invalid_native_assignment_cannot_satisfy_common_net(case: str) -> None:
    _, observed = isolated_ground_inputs()
    if case == "repeated":
        observed = observed.model_copy(
            update={"nets": {**observed.nets, "GND": (*observed.nets["GND"], "J1.2")}}
        )
    else:
        observed = observed.model_copy(update={"pin_electrical_types": {"J1.2": "no_connect"}})
    result = pin_relationship_checks(_spec(), observed)[0]
    assert result.status == "FAIL"
    assert "J1.2" in result.detail or "j1.2" in result.detail
