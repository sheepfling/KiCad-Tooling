"""One-of named power peers must have a consistent net choice."""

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


@pytest.mark.parametrize(
    ("peer_nets", "compatible"),
    ((("A", "B"), False), (("A", "GND"), True), (("GND", "GND"), True)),
)
def test_alternative_named_peers_require_one_compatible_net(
    peer_nets: tuple[str, str], compatible: bool
) -> None:
    source, peer, other = reviews(open_first=False, open_second=False, all_pins=False)
    by_net: dict[str, list[str]] = {}
    for pin, net in zip(("J1.1", "J2.1", "U1.1"), ("GND", *peer_nets), strict=True):
        by_net.setdefault(net, []).append(pin)
    contract = electrical_analysis_contract(
        grounding_requirement(*((net, tuple(pins)) for net, pins in by_net.items())),
        pin_connectivity_requirement(pin_relationship_rule("terminal", "assigned", ("U3.1",))),
    )
    if compatible:
        validate_connector_electrical_connectivity(contract, (source, peer, other))
    else:
        with pytest.raises(ValueError, match="no compatible net combination"):
            validate_connector_electrical_connectivity(contract, (source, peer, other))


@pytest.mark.parametrize("shared_peer_only", (False, True))
def test_multiple_peer_policies_must_share_one_consistent_assignment(
    shared_peer_only: bool,
) -> None:
    source, peer, other = reviews(open_first=False, open_second=False, all_pins=False)
    second = source.model_copy(
        update={
            "reference": "J3",
            "required_power_peer_pins": {"1": ("U1.1", "U2.1")},
        }
    )
    source = source.model_copy(update={"required_power_peer_pins": {"1": ("U1.1", "U2.1")}})
    ground = [("GND", ("J1.1",)), ("RETURN", ("J3.1",))]
    if shared_peer_only:
        ground.append(("OTHER", ("U2.1",)))
    contract = electrical_analysis_contract(
        grounding_requirement(*ground),
        pin_connectivity_requirement(pin_relationship_rule("terminal", "assigned", ("U3.1",))),
    )
    if shared_peer_only:
        with pytest.raises(ValueError, match="no compatible net combination"):
            validate_connector_electrical_connectivity(contract, (source, second, peer, other))
    else:
        validate_connector_electrical_connectivity(contract, (source, second, peer, other))


@pytest.mark.parametrize("can_share", (False, True))
def test_peer_choices_respect_separate_net_rules(can_share: bool) -> None:
    source, peer, other = reviews(open_first=False, open_second=False, all_pins=False)
    source = source.model_copy(update={"required_power_peer_pins": {"1": ("U1.1", "U2.1")}})
    separate = pin_relationship_rule("separate", "separate_nets", ("J1.1", "U1.1"))
    second = pin_relationship_rule("other", "separate_nets", ("J1.1", "U2.1"))
    rules = (separate,) if can_share else (separate, second)
    contract = electrical_analysis_contract(
        grounding_requirement(("GND", ("J1.1",))),
        pin_connectivity_requirement(*rules),
    )
    if can_share:
        validate_connector_electrical_connectivity(contract, (source, peer, other))
    else:
        with pytest.raises(ValueError, match="no compatible net combination"):
            validate_connector_electrical_connectivity(contract, (source, peer, other))
