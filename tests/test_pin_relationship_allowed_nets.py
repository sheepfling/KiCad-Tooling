"""Check explicitly permitted pin rails and their transitive constraints."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.electrical import pin_relationship_checks
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize(("net", "passed"), (("RAIL_A", True), ("RAIL_B", True), ("OTHER", False)))
def test_allowed_assignment(net: str, passed: bool) -> None:
    rule = PinRelationshipRule(
        id="supply",
        basis="Reviewed synthetic rails",
        topology="assigned",
        pins=("J1.1",),
        allowed_nets=("RAIL_A", "RAIL_B"),
        forbidden_nets=("RETURN",),
    )
    spec = PinConnectivityAnalysis(basis="Synthetic", rules=(rule,))
    observed = NetlistContract(
        components={"J1": ComponentContract(value="Synthetic", footprint="")},
        component_pin_numbers={"J1": ("1",)},
        nets={net: ("J1.1",)},
    )
    (check,) = pin_relationship_checks(spec, observed)
    assert (check.status == "PASS") == passed
    if not passed:
        assert "outside allowed nets" in check.detail


def test_allowed_rails_intersect_across_common_net_chain() -> None:
    rules = (
        PinRelationshipRule(
            id="first",
            basis="Synthetic",
            topology="assigned",
            pins=("J1.1",),
            allowed_nets=("A", "B"),
        ),
        PinRelationshipRule(
            id="second",
            basis="Synthetic",
            topology="assigned",
            pins=("J2.1",),
            allowed_nets=("B", "C"),
        ),
        PinRelationshipRule(
            id="link",
            basis="Synthetic",
            topology="common_net",
            pins=("J1.1", "J2.1"),
        ),
    )
    assert len(PinConnectivityAnalysis(basis="Synthetic", rules=rules).rules) == 3
    bad = rules[1].model_copy(update={"forbidden_nets": ("B",), "allowed_nets": ("C",)})
    with pytest.raises(ValidationError, match="conflicting allowed nets"):
        PinConnectivityAnalysis(basis="Synthetic", rules=(rules[0], bad, rules[2]))
    from kicad_tooling.hwrepo.pin_relationship_closure import validate_pin_relationship_closure

    with pytest.raises(ValueError, match="conflicting allowed nets"):
        validate_pin_relationship_closure(rules, {"J2.1": "A"})


@pytest.mark.parametrize(
    "updates",
    (
        {"allowed_nets": ("A", "A")},
        {"allowed_nets": ("/A",)},
        {"allowed_nets": ("A",), "forbidden_nets": ("A",)},
        {"topology": "unconnected", "allowed_nets": ("A",)},
    ),
)
def test_allowed_rail_policy_validation(updates: dict[str, object]) -> None:
    data = {"id": "supply", "basis": "Synthetic", "topology": "assigned", "pins": ("J1.1",)}
    with pytest.raises(ValidationError):
        PinRelationshipRule.model_validate({**data, **updates})


@pytest.mark.parametrize("second", (("A",), ("A", "B")))
def test_separation_respects_forced_allowed_nets(second: tuple[str, ...]) -> None:
    rules = (
        PinRelationshipRule(
            id="first",
            basis="Synthetic",
            topology="assigned",
            pins=("J1.1",),
            allowed_nets=("A",),
        ),
        PinRelationshipRule(
            id="second",
            basis="Synthetic",
            topology="assigned",
            pins=("J2.1",),
            allowed_nets=second,
        ),
        PinRelationshipRule(
            id="separate",
            basis="Synthetic",
            topology="separate_nets",
            pins=("J1.1", "J2.1"),
        ),
    )
    if len(second) == 1:
        with pytest.raises(ValidationError, match="distinct nets"):
            PinConnectivityAnalysis(basis="Synthetic", rules=rules)
    else:
        assert len(PinConnectivityAnalysis(basis="Synthetic", rules=rules).rules) == 3


def test_separation_requires_enough_distinct_allowed_nets() -> None:
    pins = ("J1.1", "J2.1", "J3.1")
    rules = (
        PinRelationshipRule(
            id="allowed",
            basis="Synthetic",
            topology="assigned",
            pins=pins,
            allowed_nets=("A", "B"),
        ),
        PinRelationshipRule(
            id="separate",
            basis="Synthetic",
            topology="separate_nets",
            pins=pins,
        ),
    )
    with pytest.raises(ValidationError, match="distinct nets"):
        PinConnectivityAnalysis(basis="Synthetic", rules=rules)
    expanded = rules[0].model_copy(update={"allowed_nets": ("A", "B", "C")})
    assert len(PinConnectivityAnalysis(basis="Synthetic", rules=(expanded, rules[1])).rules) == 2


def test_separation_can_reassign_an_earlier_choice() -> None:
    from kicad_tooling.hwrepo.pin_relationship_closure import distinct_net_choices_possible

    assert distinct_net_choices_possible([{"A", "B"}, {"A"}, {"B", "C"}, None])
    assert not distinct_net_choices_possible([{"A", "B"}, {"A"}, {"B"}, None])


def test_unnamed_common_net_cannot_be_separated() -> None:
    rules = (
        PinRelationshipRule(
            id="link",
            basis="Synthetic",
            topology="common_net",
            pins=("J1.1", "J2.1"),
        ),
        PinRelationshipRule(
            id="bridge",
            basis="Synthetic",
            topology="common_net",
            pins=("J2.1", "J3.1"),
        ),
        PinRelationshipRule(
            id="separate",
            basis="Synthetic",
            topology="separate_nets",
            pins=("J1.1", "J3.1"),
        ),
    )
    with pytest.raises(ValidationError, match="must share a net"):
        PinConnectivityAnalysis(basis="Synthetic", rules=rules)
