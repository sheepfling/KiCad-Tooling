"""Connector voltage references participate in authored net consistency."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_contact_voltage import ConnectorContactVoltageLimit
from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract
from tests.electrical_contract_consistency_support import (
    electrical_analysis_contract,
    grounding_requirement,
)
from tests.test_connector_contact_ratings import contact, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize("ground,status", [("GND", True), ("OTHER", False)])
def test_voltage_reference_matches_other_authored_net_maps(ground: str, status: bool) -> None:
    limit = ConnectorContactVoltageLimit(
        reference_pin_number="2",
        expected_reference_net="GND",
        rated_voltage_v=30,
        allowable_voltage_v=20,
        maximum_expected_voltage_v=16,
        maximum_utilization_fraction=0.8,
        rating_basis="Synthetic rating",
        conditions="Synthetic conditions",
        load_basis="Synthetic load",
    )
    spec = requirement(contacts=(contact().model_copy(update={"voltage_limit": limit}),))

    def contract() -> ElectricalAnalysisContract:
        return electrical_analysis_contract(
            grounding_requirement((ground, ("J1.2",))),
            None,
            connector_contact_ratings=spec,
        )

    if status:
        assert contract().connector_contact_ratings is not None
    else:
        with pytest.raises(ValidationError, match="connector voltage reference"):
            contract()
