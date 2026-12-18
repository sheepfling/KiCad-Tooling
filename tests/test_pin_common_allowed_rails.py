"""Require common pins to share an approved rail."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.electrical import pin_relationship_checks
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize(
    ("nets", "passed"),
    (
        ({"A": ("J1.1", "J2.1")}, True),
        ({"B": ("J1.1", "J2.1")}, True),
        ({"RETURN": ("J1.1", "J2.1")}, False),
        ({"A": ("J1.1",), "B": ("J2.1",)}, False),
    ),
)
def test_common_net_must_be_allowed(nets: dict[str, tuple[str, ...]], passed: bool) -> None:
    rule = PinRelationshipRule(
        id="common",
        basis="Synthetic shared supply",
        topology="common_net",
        pins=("J1.1", "J2.1"),
        allowed_nets=("A", "B"),
        forbidden_nets=("RETURN",),
    )
    observed = NetlistContract(
        components={
            ref: ComponentContract(value="Synthetic", footprint="") for ref in ("J1", "J2")
        },
        component_pin_numbers={"J1": ("1",), "J2": ("1",)},
        nets=nets,
    )
    (check,) = pin_relationship_checks(
        PinConnectivityAnalysis(basis="Synthetic", rules=(rule,)), observed
    )
    assert (check.status == "PASS") == passed


def test_named_common_net_must_be_allowed() -> None:
    rule = PinRelationshipRule(
        id="common",
        basis="Synthetic",
        topology="common_net",
        pins=("J1.1", "J2.1"),
        net="OTHER",
        allowed_nets=("A", "B"),
    )
    with pytest.raises(ValidationError, match="conflicting allowed nets"):
        PinConnectivityAnalysis(basis="Synthetic", rules=(rule,))
