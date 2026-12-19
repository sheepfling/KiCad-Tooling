"""Check isolation against independently authored net restrictions."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize("named", (False, True))
def test_forced_peer_isolation(named: bool) -> None:
    isolation = PinRelationshipRule(
        id="isolation",
        basis="Synthetic",
        topology="assigned",
        pins=("J1.1",),
        forbidden_peer_pins=("U1.2",),
    )
    first = (
        PinRelationshipRule(
            id="first", basis="Synthetic", topology="common_net", pins=("J1.1", "J2.1"), net="A"
        )
        if named
        else PinRelationshipRule(
            id="first", basis="Synthetic", topology="assigned", pins=("J1.1",), allowed_nets=("A",)
        )
    )
    second = PinRelationshipRule(
        id="second", basis="Synthetic", topology="assigned", pins=("U1.2",), allowed_nets=("A", "B")
    )
    exclusion = PinRelationshipRule(
        id="exclude", basis="Synthetic", topology="assigned", pins=("U1.2",), forbidden_nets=("B",)
    )
    for rules in ((isolation, first, second, exclusion), (exclusion, second, first, isolation)):
        with pytest.raises(ValidationError, match="Forbidden peer.*required on the same net"):
            PinConnectivityAnalysis(basis="Synthetic", rules=rules)
    assert PinConnectivityAnalysis(basis="Synthetic", rules=(isolation, first, second))
