"""Keep control-signal pin maps consistent with authored electrical maps."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from kicad_tooling.hwrepo.control_input_models import ControlInputsAnalysis
from kicad_tooling.hwrepo.power_connectivity_models import (
    PowerConnectivityAnalysis,
    PowerPinEndpointRequirement,
)
from tests.electrical_contract_consistency_support import (
    component_voltage_ratings,
    component_voltage_requirement,
    electrical_analysis_contract,
    grounding_requirement,
)
from tests.electrical_power_connectivity_support import power_connectivity_requirement
from tests.test_control_inputs import control_requirement
from tests.test_design_lint_control_input_arrays import control_array_spec

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
]


def _power_map_with_array_bias_pin() -> PowerConnectivityAnalysis:
    power = power_connectivity_requirement()
    rail = power.rails[0]
    load = rail.loads[0]
    array_pin = PowerPinEndpointRequirement(
        id="control-array-bias",
        reference="RN1",
        symbol="Synthetic:ResistorArray",
        footprint="Synthetic:RA4",
        pins=("RN1.2",),
    )
    updated_load = load.model_copy(update={"endpoints": (array_pin, *load.endpoints)})
    updated_rail = rail.model_copy(update={"loads": (updated_load, *rail.loads[1:])})
    return power.model_copy(update={"rails": (updated_rail, *power.rails[1:])})


def test_control_endpoint_pin_net_cannot_conflict_with_grounding_map() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("RETURN", ("J1.9",))),
            None,
            control_inputs=control_requirement(bias_mode="external"),
        )

    message = str(error.value)
    assert "Exact pin/net and grounding requirements conflict" in message
    assert "J1.9" in message
    assert "control signal 'main-reset' external_interface endpoint map" in message
    assert "'RESET_N'" in message
    assert "'RETURN'" in message


def test_control_array_bias_pin_net_cannot_conflict_with_power_map() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            None,
            power_connectivity=_power_map_with_array_bias_pin(),
            control_inputs=control_array_spec(),
        )

    message = str(error.value)
    assert "Exact pin/net and power-connectivity requirements conflict" in message
    assert "RN1.2" in message
    assert "control bias array 'RN1' channel 'reset' bias pin map" in message
    assert "'+3V3'" in message
    assert "'VIN_IN'" in message


def test_control_endpoint_pin_net_cannot_conflict_with_rating_map() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            None,
            component_voltage_ratings=component_voltage_ratings(
                component_voltage_requirement("U1", ("OTHER_SIGNAL", "RETURN"))
            ),
            control_inputs=control_requirement(bias_mode="external"),
        )

    message = str(error.value)
    assert "Exact pin/net requirements conflict for pin 'U1.1'" in message
    assert "component voltage rating 'u1-voltage'" in message
    assert "control signal 'main-reset' controlled_input endpoint map" in message


def test_control_array_pin_nets_cannot_conflict_with_grounding_map() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("OTHER_BIAS", ("RN1.2",))),
            None,
            control_inputs=control_array_spec(),
        )

    message = str(error.value)
    assert "Exact pin/net and grounding requirements conflict" in message
    assert "RN1.2" in message
    assert "control bias array 'RN1' channel 'reset' bias pin map" in message


def test_control_array_signal_pin_net_cannot_conflict_with_grounding_map() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("OTHER_SIGNAL", ("RN1.1",))),
            None,
            control_inputs=control_array_spec(),
        )

    message = str(error.value)
    assert "Exact pin/net and grounding requirements conflict" in message
    assert "RN1.1" in message
    assert "control bias array 'RN1' channel 'reset' signal pin map" in message


def test_control_endpoints_accept_matching_exact_component_ratings() -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(("UNUSED", ("J99.1",))),
        None,
        component_voltage_ratings=component_voltage_ratings(
            component_voltage_requirement("U1", ("RESET_N", "RETURN"))
        ),
        control_inputs=control_requirement(bias_mode="external"),
    )

    assert isinstance(contract.control_inputs, ControlInputsAnalysis)


def test_control_array_signal_pin_net_cannot_conflict_with_component_rating_map() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            None,
            component_voltage_ratings=component_voltage_ratings(
                component_voltage_requirement("RN1", ("OTHER_SIGNAL", "+3V3"))
            ),
            control_inputs=control_array_spec(),
        )

    message = str(error.value)
    assert "Exact pin/net requirements conflict for pin 'RN1.1'" in message
    assert "control bias array 'RN1' channel 'reset' signal pin map" in message


def test_control_array_pins_accept_matching_component_ratings() -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(("UNUSED", ("J99.1",))),
        None,
        component_voltage_ratings=component_voltage_ratings(
            component_voltage_requirement("RN1", ("RESET_N", "+3V3"))
        ),
        control_inputs=control_array_spec(),
    )

    assert isinstance(contract.control_inputs, ControlInputsAnalysis)


@pytest.mark.parametrize(
    "unresolved",
    (
        AnalysisPending(reason="Synthetic control-input map is pending."),
        AnalysisNotApplicable(
            mode="not_applicable",
            reason="Synthetic fixture has no authored control-input requirements.",
        ),
    ),
)
def test_unresolved_control_input_map_does_not_create_pin_net_assignments(
    unresolved: AnalysisPending | AnalysisNotApplicable,
) -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(("OTHER_SIGNAL", ("U1.1",))),
        None,
        control_inputs=unresolved,
    )

    assert contract.control_inputs is unresolved
