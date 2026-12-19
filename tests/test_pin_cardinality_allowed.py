"""Net diversity requirements must fit the reviewed allowed-net domains."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.return_path_lint]


def test_diversity_cannot_exceed_allowed_net_union() -> None:
    pins = ("J1.1", "J2.1", "J3.1")
    diversity = PinRelationshipRule(
        id="diversity", basis="Synthetic", topology="assigned", pins=pins, minimum_distinct_nets=3
    )
    domain = PinRelationshipRule(
        id="domain", basis="Synthetic", topology="assigned", pins=pins, allowed_nets=("A", "B")
    )
    for rules in ((diversity, domain), (domain, diversity)):
        with pytest.raises(ValidationError, match="conflicts with allowed nets"):
            PinConnectivityAnalysis(basis="Synthetic", rules=rules)
    assert PinConnectivityAnalysis(
        basis="Synthetic",
        rules=(
            diversity,
            domain.model_copy(update={"allowed_nets": ("A", "B", "C")}),
        ),
    )


def test_diversity_accounts_for_each_pins_allowed_domain() -> None:
    pins = ("J1.1", "J2.1", "J3.1", "J4.1")
    diversity = PinRelationshipRule(
        id="diversity", basis="Synthetic", topology="assigned", pins=pins, minimum_distinct_nets=4
    )
    restricted = PinRelationshipRule(
        id="restricted",
        basis="Synthetic",
        topology="assigned",
        pins=pins[:3],
        allowed_nets=("A", "B"),
    )
    other = PinRelationshipRule(
        id="other",
        basis="Synthetic",
        topology="assigned",
        pins=pins[3:],
        allowed_nets=("C", "D"),
    )
    with pytest.raises(ValidationError, match="conflicts with allowed nets"):
        PinConnectivityAnalysis(basis="Synthetic", rules=(diversity, restricted, other))


def test_maximum_rejects_disjoint_allowed_domains() -> None:
    pins = ("J1.1", "J2.1", "J3.1")
    bound = PinRelationshipRule(
        id="bound", basis="Synthetic", topology="assigned", pins=pins, maximum_distinct_nets=1
    )
    first = PinRelationshipRule(
        id="first", basis="Synthetic", topology="assigned", pins=pins[:2], allowed_nets=("A", "B")
    )
    second = PinRelationshipRule(
        id="second", basis="Synthetic", topology="assigned", pins=pins[2:], allowed_nets=("C", "D")
    )
    for rules in ((bound, first, second), (second, first, bound)):
        with pytest.raises(ValidationError, match="maximum.*conflicts"):
            PinConnectivityAnalysis(basis="Synthetic", rules=rules)
    shared = second.model_copy(update={"allowed_nets": ("B", "C")})
    assert PinConnectivityAnalysis(basis="Synthetic", rules=(bound, first, shared))


def test_maximum_accounts_for_excluded_shared_net() -> None:
    pins = ("J1.1", "J2.1")
    bound = PinRelationshipRule(
        id="bound", basis="Synthetic", topology="assigned", pins=pins, maximum_distinct_nets=1
    )
    first = PinRelationshipRule(
        id="first",
        basis="Synthetic",
        topology="assigned",
        pins=pins[:1],
        allowed_nets=("A", "B"),
    )
    exclusion = PinRelationshipRule(
        id="exclude", basis="Synthetic", topology="assigned", pins=pins[:1], forbidden_nets=("B",)
    )
    second = PinRelationshipRule(
        id="second", basis="Synthetic", topology="assigned", pins=pins[1:], allowed_nets=("B", "C")
    )
    with pytest.raises(ValidationError, match="maximum.*conflicts"):
        PinConnectivityAnalysis(basis="Synthetic", rules=(bound, first, second, exclusion))


def test_single_net_bound_requires_global_domain_intersection() -> None:
    pins = ("J1.1", "J2.1", "J3.1")
    bound = PinRelationshipRule(
        id="bound", basis="Synthetic", topology="assigned", pins=pins, maximum_distinct_nets=1
    )
    domains = tuple(
        PinRelationshipRule(
            id=f"domain{i}", basis="Synthetic", topology="assigned", pins=(pin,), allowed_nets=nets
        )
        for i, (pin, nets) in enumerate(
            zip(pins, (("A", "B"), ("B", "C"), ("A", "C")), strict=True)
        )
    )
    with pytest.raises(ValidationError, match="maximum.*conflicts"):
        PinConnectivityAnalysis(basis="Synthetic", rules=(bound, *domains))
    shared = domains[-1].model_copy(update={"allowed_nets": ("B", "C")})
    assert PinConnectivityAnalysis(basis="Synthetic", rules=(bound, *domains[:-1], shared))
