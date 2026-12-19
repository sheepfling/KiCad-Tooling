"""Exact membership must include independently forced net participants."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize("named", (False, True))
def test_exact_members_reject_forced_extra_pin(named: bool) -> None:
    exact = PinRelationshipRule(
        id="exact",
        basis="Synthetic",
        topology="common_net",
        pins=("J1.1", "J2.1"),
        net="A",
        exact_net_members=("J1.1", "J2.1"),
    )
    extra = (
        PinRelationshipRule(
            id="extra", basis="Synthetic", topology="common_net", pins=("U1.1", "U2.1"), net="A"
        )
        if named
        else PinRelationshipRule(
            id="extra", basis="Synthetic", topology="assigned", pins=("U1.1",), allowed_nets=("A",)
        )
    )
    for rules in ((exact, extra), (extra, exact)):
        with pytest.raises(ValidationError, match="exclude (required pins|pins forced)"):
            PinConnectivityAnalysis(basis="Synthetic", rules=rules)
    separate = PinRelationshipRule(
        id="extra", basis="Synthetic", topology="assigned", pins=("U1.1",), allowed_nets=("B",)
    )
    assert PinConnectivityAnalysis(basis="Synthetic", rules=(exact, separate))
