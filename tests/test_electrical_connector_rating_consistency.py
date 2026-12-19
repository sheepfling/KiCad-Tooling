"""Keep connector contact nets consistent with authored grounding and power maps."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from kicad_tooling.hwrepo.connector_contact_rating_models import (
    ConnectorContactCurrentRequirement,
    ConnectorContactRatingAnalysis,
    ConnectorContactRatingRequirement,
)
from kicad_tooling.hwrepo.power_connectivity_models import PowerConnectivityAnalysis
from tests.electrical_contract_consistency_support import (
    component_voltage_ratings,
    component_voltage_requirement,
    electrical_analysis_contract,
    grounding_requirement,
    pin_connectivity_requirement,
    pin_relationship_rule,
)
from tests.electrical_power_connectivity_support import power_connectivity_requirement

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.component_lint,
    pytest.mark.evidence_lint,
    pytest.mark.power_lint,
    pytest.mark.return_path_lint,
]


def contact_ratings(*assignments: tuple[str, str, str]) -> ConnectorContactRatingAnalysis:
    grouped: dict[str, list[ConnectorContactCurrentRequirement]] = {}
    for reference, pin_number, expected_net in assignments:
        grouped.setdefault(reference, []).append(
            ConnectorContactCurrentRequirement(
                id=f"{reference}-{pin_number}-rating",
                pin_number=pin_number,
                expected_function="POWER_RETURN",
                expected_net=expected_net,
                rated_current_a=1.0,
                derated_allowable_current_a=0.8,
                maximum_expected_current_a=0.1,
                maximum_utilization_fraction=0.125,
                rating_source="Synthetic connector contact rating source",
                rating_conditions="Synthetic contact operating conditions",
                derating_basis="Synthetic connector derating basis",
                load_basis="Synthetic connector contact load allocation",
            )
        )

    requirements = tuple(
        ConnectorContactRatingRequirement(
            id=f"{reference.casefold()}-contacts",
            reference=reference,
            expected_symbol="Synthetic:PowerInput"
            if reference in {"J40", "J41"}
            else "Synthetic:Connector",
            expected_footprint={
                "J40": "Connector_BarrelJack:BarrelJack_Horizontal",
                "J41": "Connector_Generic:Conn_01x02",
            }.get(reference, "Synthetic:Connector_2Pin"),
            expected_part_id=f"SYN-{reference}",
            native_pin_numbers=tuple(contact.pin_number for contact in contacts),
            contacts=tuple(contacts),
        )
        for reference, contacts in grouped.items()
    )
    return ConnectorContactRatingAnalysis(
        basis="Synthetic reviewed connector contact net map",
        requirements=requirements,
    )


def test_connector_contact_net_cannot_conflict_with_grounding() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("OTHER_RETURN", ("J1.2",))),
            None,
            connector_contact_ratings=contact_ratings(("J1", "2", "RETURN")),
        )

    message = str(error.value)
    assert "Exact pin/net and grounding requirements conflict" in message
    assert "J1.2" in message
    assert "connector contact rating 'j1-contacts'/'J1-2-rating'" in message


def test_connector_contact_net_cannot_conflict_with_mandatory_power_endpoint() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            None,
            power_connectivity_requirement(),
            connector_contact_ratings=contact_ratings(("J40", "1", "OTHER")),
        )

    message = str(error.value)
    assert "Exact pin/net and power-connectivity requirements conflict" in message
    assert "J40.1" in message
    assert "'OTHER'" in message
    assert "'VIN_IN'" in message


def test_connector_contact_and_component_rating_cannot_assign_different_nets() -> None:
    connector = contact_ratings(("J1", "1", "OTHER"))
    identity = connector.requirements[0]
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            None,
            component_voltage_ratings=component_voltage_ratings(
                component_voltage_requirement("J1", ("SIGNAL", "RETURN")).model_copy(
                    update={
                        "expected_symbol": identity.expected_symbol,
                        "expected_footprint": identity.expected_footprint,
                        "expected_part_id": identity.expected_part_id,
                    }
                )
            ),
            connector_contact_ratings=connector,
        )

    message = str(error.value)
    assert "Exact pin/net requirements conflict for pin 'J1.1'" in message
    assert "component voltage rating 'j1-voltage'" in message
    assert "connector contact rating 'j1-contacts'/'J1-1-rating'" in message


def test_connector_contact_maps_cannot_contradict_shared_return_requirement() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            pin_connectivity_requirement(
                pin_relationship_rule(
                    "shared-connector-return",
                    "common_net",
                    ("J1.2", "J2.2"),
                    net="RETURN",
                )
            ),
            connector_contact_ratings=contact_ratings(
                ("J1", "2", "RETURN_A"), ("J2", "2", "RETURN_B")
            ),
        )

    message = str(error.value)
    assert "Exact pin/net and pin-connectivity requirements conflict" in message
    assert "shared-connector-return" in message
    assert "different exact nets" in message


def test_matching_connector_contact_maps_satisfy_shared_return_requirement() -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(("UNUSED", ("J99.1",))),
        pin_connectivity_requirement(
            pin_relationship_rule(
                "shared-connector-return",
                "common_net",
                ("J1.2", "J2.2"),
                net="RETURN",
            )
        ),
        connector_contact_ratings=contact_ratings(("J1", "2", "RETURN"), ("J2", "2", "RETURN")),
    )

    assert isinstance(contract.connector_contact_ratings, ConnectorContactRatingAnalysis)


def test_connector_contact_rating_accepts_matching_exact_ground_net() -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(("RETURN", ("J1.2",))),
        None,
        connector_contact_ratings=contact_ratings(("J1", "2", "RETURN")),
    )

    assert isinstance(contract.connector_contact_ratings, ConnectorContactRatingAnalysis)


def test_any_source_group_accepts_an_unrated_viable_connector_alternative() -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(("UNUSED", ("J99.1",))),
        None,
        power_connectivity_requirement(source_selection="any"),
        connector_contact_ratings=contact_ratings(("J40", "1", "OTHER")),
    )

    assert isinstance(contract.power_connectivity, PowerConnectivityAnalysis)


def test_any_source_group_fails_when_all_contact_rated_alternatives_conflict() -> None:
    with pytest.raises(ValidationError) as error:
        electrical_analysis_contract(
            grounding_requirement(("UNUSED", ("J99.1",))),
            None,
            power_connectivity_requirement(source_selection="any"),
            connector_contact_ratings=contact_ratings(
                ("J40", "1", "OTHER"),
                ("J41", "1", "OTHER"),
            ),
        )

    message = str(error.value)
    assert "every alternative endpoint conflicts" in message
    assert "'barrel-input': J40.1 is assigned to 'OTHER'" in message
    assert "'terminal-input': J41.1 is assigned to 'OTHER'" in message


@pytest.mark.parametrize(
    "state",
    (
        AnalysisPending(reason="Synthetic connector contact map is pending."),
        AnalysisNotApplicable(
            mode="not_applicable",
            reason="Synthetic project has no in-scope connector contact rating map.",
        ),
    ),
)
def test_pending_or_not_applicable_contact_map_does_not_invent_conflicts(
    state: AnalysisPending | AnalysisNotApplicable,
) -> None:
    contract = electrical_analysis_contract(
        grounding_requirement(("OTHER_RETURN", ("J1.2",))),
        None,
        connector_contact_ratings=state,
    )

    assert contract.connector_contact_ratings is state
