"""Keep authored component rating maps compatible with grounding and power maps."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from kicad_tooling.hwrepo.component_rating_models import (
    ComponentPowerRatingAnalysis,
    ComponentVoltageRatingAnalysis,
)
from kicad_tooling.hwrepo.power_connectivity_models import PowerConnectivityAnalysis
from tests.electrical_contract_consistency_support import (
    component_power_ratings,
    component_power_requirement,
    component_voltage_ratings,
    component_voltage_requirement,
    electrical_analysis_contract,
    grounding_requirement,
)
from tests.electrical_power_connectivity_support import power_connectivity_requirement

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.evidence_lint,
    pytest.mark.power_lint,
    pytest.mark.return_path_lint,
]


@pytest.mark.parametrize("rating_kind", ("voltage", "power"))
def test_component_rating_pin_nets_cannot_conflict_with_grounding(rating_kind: str) -> None:
    rating = (
        component_voltage_ratings(component_voltage_requirement("R50", ("SIGNAL", "RETURN")))
        if rating_kind == "voltage"
        else component_power_ratings(component_power_requirement("R50", ("SIGNAL", "RETURN")))
    )
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("OTHER_RETURN", ("R50.2",))),
            None,
            component_voltage_ratings=rating
            if isinstance(rating, ComponentVoltageRatingAnalysis)
            else None,
            component_power_ratings=rating
            if isinstance(rating, ComponentPowerRatingAnalysis)
            else None,
        )

    message = str(error.value)
    assert "Exact pin/net and grounding requirements conflict" in message
    assert "R50.2" in message
    assert "'RETURN'" in message
    assert "'OTHER_RETURN'" in message


@pytest.mark.parametrize("rating_kind", ("voltage", "power"))
def test_component_rating_pin_nets_cannot_conflict_with_mandatory_power_endpoints(
    rating_kind: str,
) -> None:
    rating = (
        component_voltage_ratings(
            component_voltage_requirement("U40", ("OTHER", "RETURN")).model_copy(
                update={
                    "expected_symbol": "Synthetic:PowerRegulator",
                    "expected_footprint": "Package_SO:SOIC-8",
                }
            )
        )
        if rating_kind == "voltage"
        else component_power_ratings(
            component_power_requirement("U40", ("OTHER", "RETURN")).model_copy(
                update={
                    "expected_symbol": "Synthetic:PowerRegulator",
                    "expected_footprint": "Package_SO:SOIC-8",
                }
            )
        )
    )
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            None,
            power_connectivity_requirement(),
            component_voltage_ratings=rating
            if isinstance(rating, ComponentVoltageRatingAnalysis)
            else None,
            component_power_ratings=rating
            if isinstance(rating, ComponentPowerRatingAnalysis)
            else None,
        )

    message = str(error.value)
    assert "Exact pin/net and power-connectivity requirements conflict" in message
    assert "U40.1" in message
    assert "'OTHER'" in message
    assert "'VIN_IN'" in message


def test_component_ratings_and_grounding_accept_matching_exact_nets() -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(("RETURN", ("R50.2",)), ("UNUSED", ("J99.1",))),
        None,
        component_voltage_ratings=component_voltage_ratings(
            component_voltage_requirement("R50", ("SIGNAL", "RETURN"))
        ),
    )

    assert isinstance(contract.component_voltage_ratings, ComponentVoltageRatingAnalysis)


def test_any_power_source_group_accepts_a_viable_rating_alternative() -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(("UNUSED", ("J99.1",))),
        None,
        power_connectivity_requirement(source_selection="any"),
        component_voltage_ratings=component_voltage_ratings(
            component_voltage_requirement("J40", ("OTHER", "RETURN")).model_copy(
                update={
                    "expected_symbol": "Synthetic:PowerInput",
                    "expected_footprint": "Connector_BarrelJack:BarrelJack_Horizontal",
                }
            )
        ),
    )

    assert isinstance(contract.power_connectivity, PowerConnectivityAnalysis)


def test_any_power_source_group_is_rejected_when_all_rating_alternatives_conflict() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            None,
            power_connectivity_requirement(source_selection="any"),
            component_power_ratings=component_power_ratings(
                component_power_requirement("J40", ("OTHER", "RETURN")).model_copy(
                    update={
                        "expected_symbol": "Synthetic:PowerInput",
                        "expected_footprint": "Connector_BarrelJack:BarrelJack_Horizontal",
                    }
                ),
                component_power_requirement("J41", ("OTHER", "RETURN")).model_copy(
                    update={
                        "expected_symbol": "Synthetic:PowerInput",
                        "expected_footprint": "Connector_Generic:Conn_01x02",
                    }
                ),
            ),
        )

    message = str(error.value)
    assert "every alternative endpoint conflicts" in message
    assert "'barrel-input': J40.1 is assigned to 'OTHER'" in message
    assert "'terminal-input': J41.1 is assigned to 'OTHER'" in message


def test_voltage_and_power_rating_maps_cannot_assign_conflicting_nets_to_one_pin() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            None,
            component_voltage_ratings=component_voltage_ratings(
                component_voltage_requirement("R50", ("SIGNAL", "RETURN"), identifier="voltage-r50")
            ),
            component_power_ratings=component_power_ratings(
                component_power_requirement("R50", ("SIGNAL", "OTHER"), identifier="power-r50")
            ),
        )

    message = str(error.value)
    assert "Exact pin/net requirements conflict for pin 'R50.2'" in message
    assert "component voltage rating 'voltage-r50'" in message
    assert "component power rating 'power-r50'" in message


def test_pending_or_not_applicable_rating_maps_do_not_create_conflicts() -> None:
    not_applicable = AnalysisNotApplicable(
        mode="not_applicable",
        reason="Synthetic rating map is not in scope.",
    )
    contract = electrical_analysis_contract(
        AnalysisPending(reason="Synthetic grounding review is not complete."),
        None,
        AnalysisPending(reason="Synthetic power map is not complete."),
        component_voltage_ratings=AnalysisPending(
            reason="Synthetic voltage rating review is not complete."
        ),
        component_power_ratings=not_applicable,
    )

    assert isinstance(contract.component_voltage_ratings, AnalysisPending)
