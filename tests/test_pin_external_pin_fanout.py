"""Distinguish external pin fanout from external component fanout."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)
from kicad_tooling.hwrepo.pin_relationship_checks import pin_relationship_checks

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize(("maximum", "status"), ((2, "PASS"), (1, "FAIL"), (0, "FAIL")))
def test_external_pin_ceiling_counts_pins_on_same_component(maximum: int, status: str) -> None:
    observed = NetlistContract(
        components={
            ref: ComponentContract(value="Synthetic", footprint="") for ref in ("J1", "U1")
        },
        component_symbols={ref: "Synthetic:Part" for ref in ("J1", "U1")},
        component_pin_numbers={"J1": ("1",), "U1": ("1", "2")},
        nets={"RAIL": ("J1.1", "U1.1", "U1.2")},
    )
    rule = PinRelationshipRule(
        id="fanout",
        basis="Synthetic",
        topology="assigned",
        pins=("J1.1",),
        maximum_external_references=1,
        maximum_external_pins=maximum,
    )
    (check,) = pin_relationship_checks(
        PinConnectivityAnalysis(basis="Synthetic", rules=(rule,)), observed
    )
    assert check.status == status
    if status == "FAIL":
        assert "excessive external pin fanout" in check.detail


def test_pin_ceiling_cannot_violate_peer_minimum() -> None:
    with pytest.raises(ValidationError, match="below the fitted peer minimum"):
        PinRelationshipRule(
            id="fanout",
            basis="Synthetic",
            topology="assigned",
            pins=("J1.1",),
            minimum_peer_components=2,
            maximum_external_pins=1,
        )


@pytest.mark.parametrize(("minimum", "status"), ((1, "PASS"), (2, "PASS"), (3, "FAIL")))
def test_minimum_counts_multiple_pins_on_one_component(minimum: int, status: str) -> None:
    observed = NetlistContract(
        components={
            ref: ComponentContract(value="Synthetic", footprint="") for ref in ("J1", "U1")
        },
        component_symbols={ref: "Synthetic:Part" for ref in ("J1", "U1")},
        component_pin_numbers={"J1": ("1",), "U1": ("1", "2")},
        nets={"RAIL": ("J1.1", "U1.1", "U1.2")},
    )
    rule = PinRelationshipRule(
        id="minimum",
        basis="Synthetic",
        topology="assigned",
        pins=("J1.1",),
        minimum_external_pins=minimum,
    )
    (check,) = pin_relationship_checks(
        PinConnectivityAnalysis(basis="Synthetic", rules=(rule,)), observed
    )
    assert check.status == status


@pytest.mark.parametrize("ceiling", ("maximum_external_pins", "maximum_external_references"))
def test_fanout_rejects_transitive_required_members(ceiling: str) -> None:
    rules = (
        PinRelationshipRule.model_validate(
            {
                "id": "limit",
                "basis": "Synthetic",
                "topology": "assigned",
                "pins": ("J1.1",),
                ceiling: 1,
            }
        ),
        PinRelationshipRule(
            id="bridge", basis="Synthetic", topology="common_net", pins=("J1.1", "J2.1")
        ),
        PinRelationshipRule(
            id="peer", basis="Synthetic", topology="common_net", pins=("J2.1", "U1.1")
        ),
    )
    with pytest.raises(ValidationError, match="conflicting external fanout ceiling"):
        PinConnectivityAnalysis(basis="Synthetic", rules=rules)
