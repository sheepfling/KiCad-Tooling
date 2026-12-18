"""Mandatory named connector peers must agree with authored net requirements."""

import pytest

from kicad_tooling.hwrepo.connector_electrical_connectivity import (
    validate_connector_electrical_connectivity,
)
from tests.connector_power_peer_disposition_support import reviews
from tests.electrical_contract_consistency_support import (
    electrical_analysis_contract,
    grounding_requirement,
    pin_connectivity_requirement,
    pin_relationship_rule,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("all_pins", (False, True))
@pytest.mark.parametrize("same_net", (False, True))
def test_named_peer_exact_net_consistency(all_pins: bool, same_net: bool) -> None:
    source, peer, other = reviews(open_first=False, open_second=False, all_pins=all_pins)
    rule = pin_relationship_rule("terminal", "assigned", ("U2.1",))
    grounding = grounding_requirement(
        ("GND", ("J1.1",)), ("GND2", ("U1.1",)) if not same_net else ("OTHER", ("U2.1",))
    )
    contract = electrical_analysis_contract(grounding, pin_connectivity_requirement(rule))
    if all_pins and not same_net:
        with pytest.raises(ValueError, match="conflict"):
            validate_connector_electrical_connectivity(contract, (source, peer, other))
    else:
        validate_connector_electrical_connectivity(contract, (source, peer, other))


def test_single_named_peer_cannot_have_a_different_net() -> None:
    source, peer, other = reviews(open_first=False, open_second=False, all_pins=True)
    source = source.model_copy(update={"required_power_peer_pins": {"1": ("U1.1",)}})
    contract = electrical_analysis_contract(
        grounding_requirement(("GND", ("J1.1",)), ("OTHER", ("U1.1",))),
        pin_connectivity_requirement(pin_relationship_rule("terminal", "assigned", ("U2.1",))),
    )
    with pytest.raises(ValueError, match="conflict"):
        validate_connector_electrical_connectivity(contract, (source, peer, other))
