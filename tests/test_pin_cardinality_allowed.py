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
