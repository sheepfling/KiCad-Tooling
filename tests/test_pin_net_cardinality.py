"""Reviewed assigned-net diversity boundaries."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)
from kicad_tooling.hwrepo.pin_relationship_checks import pin_relationship_checks

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize(
    ("nets", "status"),
    (
        ({"A": ("J1.1", "J2.1", "J3.1")}, "FAIL"),
        ({"A": ("J1.1", "J2.1"), "B": ("J3.1",)}, "PASS"),
        ({"A": ("J1.1",), "B": ("J2.1",), "C": ("J3.1",)}, "FAIL"),
    ),
)
def test_assigned_net_cardinality(nets: dict[str, tuple[str, ...]], status: str) -> None:
    observed = NetlistContract(
        components={
            ref: ComponentContract(value="Synthetic", footprint="") for ref in ("J1", "J2", "J3")
        },
        nets=nets,
    )
    rule = PinRelationshipRule(
        id="diversity",
        basis="Synthetic",
        topology="assigned",
        pins=("J1.1", "J2.1", "J3.1"),
        minimum_distinct_nets=2,
        maximum_distinct_nets=2,
    )
    (check,) = pin_relationship_checks(
        PinConnectivityAnalysis(basis="Synthetic", rules=(rule,)), observed
    )
    assert check.status == status


@pytest.mark.parametrize(
    "bounds",
    (
        {"minimum_distinct_nets": 3},
        {"maximum_distinct_nets": 3},
        {"minimum_distinct_nets": 2, "maximum_distinct_nets": 1},
    ),
)
def test_invalid_net_cardinality_bounds(bounds: dict[str, int]) -> None:
    with pytest.raises(ValidationError):
        PinRelationshipRule.model_validate(
            {
                "id": "diversity",
                "basis": "Synthetic",
                "topology": "assigned",
                "pins": ("J1.1", "J2.1"),
                **bounds,
            }
        )


@pytest.mark.parametrize("topology", ("common_net", "separate_nets"))
def test_cardinality_rejects_contradictory_relationship(topology: str) -> None:
    diversity = PinRelationshipRule(
        id="diversity",
        basis="Synthetic",
        topology="assigned",
        pins=("J1.1", "J2.1"),
        minimum_distinct_nets=2 if topology == "common_net" else None,
        maximum_distinct_nets=1 if topology == "separate_nets" else None,
    )
    relationship = PinRelationshipRule.model_validate(
        {
            "id": "relationship",
            "basis": "Synthetic",
            "topology": topology,
            "pins": ("J1.1", "J2.1"),
        }
    )
    with pytest.raises(ValidationError, match="conflicts with"):
        PinConnectivityAnalysis(basis="Synthetic", rules=(diversity, relationship))
