"""Cross-check authored CAN pin maps against electrical requirements."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from kicad_tooling.hwrepo.can_termination_models import (
    CanTerminationAnalysis,
    CanTerminationBusRequirement,
    CanTerminationEndpointRequirement,
    CanTerminationResistorArrayChannelRequirement,
    CanTerminationResistorArrayRequirement,
)
from tests.electrical_can_support import (
    can_split_termination_requirement,
    can_termination_requirement,
)
from tests.electrical_contract_consistency_support import (
    component_voltage_ratings,
    component_voltage_requirement,
    electrical_analysis_contract,
    grounding_requirement,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.return_path_lint,
]


def _array_termination() -> CanTerminationAnalysis:
    return CanTerminationAnalysis(
        basis="Synthetic CAN termination pin map.",
        buses=(
            CanTerminationBusRequirement(
                id="fieldbus",
                basis="Synthetic controller CAN bus.",
                high_net="CAN_H",
                low_net="CAN_L",
                high_pins=("U1.1",),
                low_pins=("U1.2",),
                endpoints=(
                    CanTerminationEndpointRequirement(
                        id="local",
                        basis="Synthetic mapped resistor-array terminator.",
                        topology="direct",
                        resistor_arrays=(
                            CanTerminationResistorArrayRequirement(
                                reference="RN1",
                                expected_symbol="Synthetic:TwoResistorArray",
                                expected_footprint="Synthetic:R_Array",
                                expected_value="120R",
                                basis="Synthetic exact channel pin assignment.",
                                channels=(
                                    CanTerminationResistorArrayChannelRequirement(
                                        id="channel-1",
                                        first_pin="RN1.1",
                                        second_pin="RN1.2",
                                        first_net="CAN_H",
                                        second_net="CAN_L",
                                    ),
                                ),
                            ),
                        ),
                    ),
                ),
            ),
        ),
    )


def test_can_bus_pin_maps_cannot_conflict_with_grounding_contract() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("GND", ("U1.1",))),
            None,
            can_termination=can_termination_requirement(),
        )

    message = str(error.value)
    assert "Exact pin/net and grounding requirements conflict for pin 'U1.1'" in message
    assert "CAN termination bus 'fieldbus' high pin map" in message
    assert "'CAN_H'" in message
    assert "'GND'" in message


def test_can_resistor_array_pin_maps_cannot_conflict_with_rating_contract() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            None,
            component_voltage_ratings=component_voltage_ratings(
                component_voltage_requirement("RN1", ("OTHER_H", "OTHER_L"))
            ),
            can_termination=_array_termination(),
        )

    message = str(error.value)
    assert "Exact pin/net requirements conflict for pin 'RN1.1'" in message
    assert "CAN termination resistor array 'RN1' endpoint 'local'" in message
    assert "'CAN_H'" in message
    assert "'OTHER_H'" in message


def test_can_midpoint_capacitor_reference_pin_cannot_conflict_with_grounding() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("OTHER_RETURN", ("C1.2",))),
            None,
            can_termination=can_split_termination_requirement(),
        )

    message = str(error.value)
    assert "Exact pin/net and grounding requirements conflict for pin 'C1.2'" in message
    assert "CAN termination midpoint capacitor 'C1' reference pin map" in message


@pytest.mark.parametrize(
    "unresolved",
    (
        AnalysisPending(reason="Synthetic CAN map is pending."),
        AnalysisNotApplicable(
            mode="not_applicable",
            reason="Synthetic project has no CAN termination requirements.",
        ),
    ),
)
def test_unresolved_can_map_does_not_create_pin_net_assignments(unresolved) -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(("OTHER_RETURN", ("U1.1",))),
        None,
        can_termination=unresolved,
    )

    assert contract.can_termination is unresolved


def test_can_pin_maps_accept_matching_grounding_and_rating_contracts() -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(("GND", ("C1.2",))),
        None,
        component_voltage_ratings=component_voltage_ratings(
            component_voltage_requirement("U1", ("CAN_H", "CAN_L"))
        ),
        can_termination=can_termination_requirement(),
    )

    assert contract.can_termination == can_termination_requirement()
