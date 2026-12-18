"""Exclude reviewed rails without prescribing a final pin assignment."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.electrical import pin_relationship_checks
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.return_path_lint]


def test_assigned_pin_excludes_forbidden_rails() -> None:
    rule = PinRelationshipRule(
        id="supply",
        basis="Synthetic supply must avoid return",
        topology="assigned",
        pins=("J1.1",),
        forbidden_nets=("RETURN", "CHASSIS"),
    )
    spec = PinConnectivityAnalysis(basis="Synthetic pin review", rules=(rule,))
    observed = NetlistContract(
        components={"J1": ComponentContract(value="Synthetic", footprint="")},
        component_pin_numbers={"J1": ("1",)},
        nets={"SUPPLY": ("J1.1",)},
    )
    assert pin_relationship_checks(spec, observed)[0].status == "PASS"
    wrong = observed.model_copy(update={"nets": {"RETURN": ("J1.1",)}})
    (finding,) = pin_relationship_checks(spec, wrong)
    assert finding.status == "FAIL" and "forbidden net" in finding.detail
    assert (
        pin_relationship_checks(spec, observed.model_copy(update={"nets": {}}))[0].status == "FAIL"
    )


def test_forbidden_net_conflicts_through_common_net_chain() -> None:
    rules = (
        PinRelationshipRule(
            id="exclude",
            basis="Synthetic",
            topology="assigned",
            pins=("J1.1",),
            forbidden_nets=("RETURN",),
        ),
        PinRelationshipRule(
            id="link",
            basis="Synthetic",
            topology="common_net",
            pins=("J1.1", "J2.1"),
        ),
        PinRelationshipRule(
            id="rail",
            basis="Synthetic",
            topology="common_net",
            pins=("J2.1", "J3.1"),
            net="RETURN",
        ),
    )
    with pytest.raises(ValidationError, match="forbidden nets"):
        PinConnectivityAnalysis(basis="Synthetic", rules=rules)
    allowed = rules[-1].model_copy(update={"net": "SUPPLY"})
    assert len(PinConnectivityAnalysis(basis="Synthetic", rules=(*rules[:-1], allowed)).rules) == 3


@pytest.mark.parametrize("nets", (("A", "A"), ("/RETURN",)))
def test_forbidden_net_names_are_validated(nets: tuple[str, ...]) -> None:
    with pytest.raises(ValidationError, match="Forbidden nets"):
        PinRelationshipRule(
            id="exclude",
            basis="Synthetic",
            topology="assigned",
            pins=("J1.1",),
            forbidden_nets=nets,
        )


def test_forbidden_nets_only_apply_to_assignment_rules() -> None:
    with pytest.raises(ValidationError, match="Only assigned"):
        PinRelationshipRule(
            id="exclude",
            basis="Synthetic",
            topology="unconnected",
            pins=("J1.1",),
            forbidden_nets=("RETURN",),
        )


def test_fixed_assignments_cannot_bypass_forbidden_net() -> None:
    from kicad_tooling.hwrepo.pin_relationship_closure import validate_pin_relationship_closure

    rules = (
        PinRelationshipRule(
            id="exclude",
            basis="Synthetic",
            topology="assigned",
            pins=("J1.1",),
            forbidden_nets=("RETURN",),
        ),
        PinRelationshipRule(
            id="link",
            basis="Synthetic",
            topology="common_net",
            pins=("J1.1", "J2.1"),
        ),
    )
    validate_pin_relationship_closure(rules, {"J2.1": "SUPPLY"})
    with pytest.raises(ValueError, match="forbidden nets"):
        validate_pin_relationship_closure(rules, {"J2.1": "RETURN"})
