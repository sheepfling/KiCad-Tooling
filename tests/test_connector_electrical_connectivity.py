"""Reviewed connector contact dispositions agree with electrical requirements."""

import pytest

from kicad_tooling.hwrepo.connector_coverage_models import ConnectorInterfaceReview
from kicad_tooling.hwrepo.connector_electrical_connectivity import (
    connector_contact_relationships,
    validate_connector_electrical_connectivity,
)
from tests.electrical_contract_consistency_support import (
    electrical_analysis_contract,
    grounding_requirement,
    pin_connectivity_requirement,
    pin_relationship_rule,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.evidence_lint]


def review(*, open_pin: bool, connected: bool) -> ConnectorInterfaceReview:
    return ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic connector review",
        interface_id="uart",
        pin_map={"1": "1", "2": "2"},
        unconnected_pin_reasons={"1": "Unused"} if open_pin else {},
        require_connected_mapped_contacts=connected,
    )


@pytest.mark.parametrize("source", ("ground", "assigned", "common_peer"))
@pytest.mark.parametrize("conflict", (False, True))
def test_reviewed_open_cannot_be_required_connected(source: str, conflict: bool) -> None:
    pin = "J1.1" if conflict else "J1.2"
    grounding = grounding_requirement(("GND", (pin if source == "ground" else "U1.1",)))
    rule = (
        pin_relationship_rule("terminal", "assigned", (pin,))
        if source == "assigned"
        else pin_relationship_rule("terminal", "common_net", ("U1.2", "U1.3")).model_copy(
            update={"required_peer_pins": (pin,)}
        )
        if source == "common_peer"
        else pin_relationship_rule("terminal", "assigned", ("U1.2",))
    )
    contract = electrical_analysis_contract(grounding, pin_connectivity_requirement(rule))
    if conflict:
        with pytest.raises(ValueError, match="[Uu]nconnected"):
            validate_connector_electrical_connectivity(
                contract, (review(open_pin=True, connected=True),)
            )
    else:
        validate_connector_electrical_connectivity(
            contract, (review(open_pin=True, connected=True),)
        )


@pytest.mark.parametrize("connected", (False, True))
def test_required_assignment_conflicts_with_unconnected_rule(connected: bool) -> None:
    rule = pin_relationship_rule("terminal", "unconnected", ("J1.2",))
    contract = electrical_analysis_contract(
        grounding_requirement(("GND", ("U1.1",))), pin_connectivity_requirement(rule)
    )
    if connected:
        with pytest.raises(ValueError, match="[Uu]nconnected"):
            validate_connector_electrical_connectivity(
                contract, (review(open_pin=True, connected=True),)
            )
    else:
        validate_connector_electrical_connectivity(
            contract, (review(open_pin=True, connected=False),)
        )


def test_no_implicit_assignment_without_opt_in() -> None:
    assert connector_contact_relationships((review(open_pin=False, connected=False),)) == ()
