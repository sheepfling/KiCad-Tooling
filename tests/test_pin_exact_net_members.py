"""Exact common-net membership including additional same-component pins."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)
from kicad_tooling.hwrepo.pin_exact_net_members import exact_net_member_issues
from kicad_tooling.hwrepo.pin_relationship_checks import pin_relationship_checks

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize(
    ("extra", "status"), (((), "PASS"), (("J1.2",), "FAIL"), (("U1.2",), "FAIL"))
)
def test_exact_common_net_members(extra: tuple[str, ...], status: str) -> None:
    observed = NetlistContract(
        components={
            ref: ComponentContract(value="Synthetic", footprint="") for ref in ("J1", "U1")
        },
        nets={"RAIL": ("J1.1", "U1.1", *extra)},
    )
    rule = PinRelationshipRule(
        id="rail",
        basis="Synthetic",
        topology="common_net",
        pins=("J1.1", "U1.1"),
        exact_net_members=("J1.1", "U1.1"),
    )
    (check,) = pin_relationship_checks(
        PinConnectivityAnalysis(basis="Synthetic", rules=(rule,)), observed
    )
    assert check.status == status


@pytest.mark.parametrize("members", (("J1.1",), ("J1.1", "U1.1", "u1.1"), ("J1.1", "U1")))
def test_exact_members_require_unique_complete_rule_pins(members: tuple[str, ...]) -> None:
    with pytest.raises(ValidationError):
        PinRelationshipRule(
            id="rail",
            basis="Synthetic",
            topology="common_net",
            pins=("J1.1", "U1.1"),
            exact_net_members=members,
        )


def test_exact_members_reject_transitive_extra_pin() -> None:
    rules = (
        PinRelationshipRule(
            id="exact",
            basis="Synthetic",
            topology="common_net",
            pins=("J1.1", "J2.1"),
            exact_net_members=("J1.1", "J2.1"),
        ),
        PinRelationshipRule(
            id="bridge", basis="Synthetic", topology="common_net", pins=("J2.1", "U1.1")
        ),
    )
    with pytest.raises(ValidationError, match="exclude required pins"):
        PinConnectivityAnalysis(basis="Synthetic", rules=rules)


def test_exact_members_satisfy_reviewed_inventory_coverage() -> None:
    rule = PinRelationshipRule(
        id="rail",
        basis="Synthetic",
        topology="common_net",
        pins=("J1.1", "U1.1"),
        exact_net_members=("J1.1", "U1.1", "U1.2"),
    )
    analysis = PinConnectivityAnalysis(
        basis="Synthetic", rules=(rule,), reviewed_pin_inventories={"U1": ("1", "2")}
    )
    assert analysis.reviewed_pin_inventories["U1"] == ("1", "2")


@pytest.mark.parametrize(
    "limits",
    (
        {"minimum_external_pins": 2},
        {"minimum_peer_components": 2},
        {"minimum_peer_components": 1, "peer_references": ("U2",)},
        {"minimum_peer_components": 1, "peer_pins": ("U1.2",)},
    ),
)
def test_exact_members_reject_impossible_external_minima(limits: dict[str, object]) -> None:
    with pytest.raises(ValidationError, match="cannot satisfy"):
        PinRelationshipRule.model_validate(
            {
                "id": "rail",
                "basis": "Synthetic",
                "topology": "common_net",
                "pins": ("J1.1", "J1.2"),
                "exact_net_members": ("J1.1", "J1.2", "U1.1"),
                **limits,
            }
        )


def test_exact_members_allow_multiple_contacts_on_one_external_component() -> None:
    rule = PinRelationshipRule(
        id="rail",
        basis="Synthetic",
        topology="common_net",
        pins=("J1.1", "J1.2"),
        exact_net_members=("J1.1", "J1.2", "U1.1", "U1.2"),
        minimum_external_pins=2,
        minimum_peer_components=1,
    )
    assert rule.minimum_external_pins == 2


@pytest.mark.parametrize("inventory", (("2",), ("1", "1")))
def test_exact_members_reject_inconsistent_native_inventory(inventory: tuple[str, ...]) -> None:
    observed = NetlistContract(
        components={
            ref: ComponentContract(value="Synthetic", footprint="") for ref in ("J1", "U1")
        },
        nets={"RAIL": ("J1.1", "U1.1")},
        component_pin_numbers={"U1": inventory},
    )
    issues = exact_net_member_issues(observed, {"J1.1": "RAIL", "U1.1": "RAIL"}, ("J1.1", "U1.1"))
    assert issues and "u1.1" in issues[0]


def test_exact_members_reject_pin_assigned_to_multiple_nets() -> None:
    observed = NetlistContract(
        components={
            ref: ComponentContract(value="Synthetic", footprint="") for ref in ("J1", "U1")
        },
        nets={"RAIL": ("J1.1", "U1.1"), "OTHER": ("U1.1",)},
    )
    issues = exact_net_member_issues(observed, {"J1.1": "RAIL", "U1.1": "RAIL"}, ("J1.1", "U1.1"))
    assert issues and "u1.1" in issues[0]
