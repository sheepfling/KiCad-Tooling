"""Cross-check authored USB-C pin maps against electrical requirements."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from tests.electrical_contract_consistency_support import (
    component_voltage_ratings,
    component_voltage_requirement,
    electrical_analysis_contract,
    grounding_requirement,
)
from tests.electrical_usb_c_support import usb_c_requirement

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.return_path_lint,
]


@pytest.mark.parametrize(
    ("requirement", "reference", "nets", "pins", "pin", "source"),
    (
        (
            usb_c_requirement(),
            "U1",
            ("OTHER_VBUS", "GND"),
            None,
            "U1.1",
            "USB-C port 'host-port' VBUS pin map",
        ),
        (
            usb_c_requirement(controller=True),
            "U2",
            ("OTHER_CC", "CC2"),
            ("U2.5", "U2.6"),
            "U2.5",
            "USB-C port 'host-port' CC1 controller pin map",
        ),
        (
            usb_c_requirement(),
            "D1",
            ("CC1", "OTHER_RETURN"),
            None,
            "D1.2",
            "USB-C protection component 'D1' pin map",
        ),
        (
            usb_c_requirement(vbus_path=True),
            "F1",
            ("VBUS_PORT", "OTHER_VBUS"),
            None,
            "F1.2",
            "USB-C VBUS path 'input-path' component 'F1' pin map",
        ),
        (
            usb_c_requirement(vbus_capacitance=True),
            "C1",
            ("VBUS_PORT", "OTHER_RETURN"),
            None,
            "C1.2",
            "USB-C VBUS capacitor 'C1' pin map",
        ),
    ),
)
def test_usb_c_component_pin_assignments_cannot_conflict_with_rating_maps(
    requirement,
    reference: str,
    nets: tuple[str, str],
    pins: tuple[str, str] | None,
    pin: str,
    source: str,
) -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            None,
            component_voltage_ratings=component_voltage_ratings(
                component_voltage_requirement(reference, nets, pins=pins)
            ),
            usb_c=requirement,
        )

    message = str(error.value)
    assert f"Exact pin/net requirements conflict for pin '{pin}'" in message
    assert source in message


def test_usb_c_ground_pins_cannot_conflict_with_grounding_contract() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("OTHER_RETURN", ("J1.2",))),
            None,
            usb_c=usb_c_requirement(),
        )

    message = str(error.value)
    assert "Exact pin/net and grounding requirements conflict for pin 'J1.2'" in message
    assert "USB-C port 'host-port' ground pin map" in message
    assert "'GND'" in message
    assert "'OTHER_RETURN'" in message


@pytest.mark.parametrize(
    "unresolved",
    (
        AnalysisPending(reason="Synthetic USB-C map is pending."),
        AnalysisNotApplicable(
            mode="not_applicable",
            reason="Synthetic project has no USB-C port requirements.",
        ),
    ),
)
def test_unresolved_usb_c_map_does_not_create_pin_net_assignments(unresolved) -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(("OTHER_RETURN", ("J1.2",))),
        None,
        usb_c=unresolved,
    )

    assert contract.usb_c is unresolved


def test_usb_c_exact_pin_maps_accept_matching_grounding_and_rating_maps() -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(("GND", ("J1.2", "J1.3", "U1.5", "D1.2"))),
        None,
        component_voltage_ratings=component_voltage_ratings(
            component_voltage_requirement("U1", ("VBUS_SYSTEM", "GND"))
        ),
        usb_c=usb_c_requirement(),
    )

    assert contract.usb_c == usb_c_requirement()
