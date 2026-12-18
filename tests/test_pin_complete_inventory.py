"""Opt-in complete native symbol evidence for pin relationships."""

import pytest

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)
from kicad_tooling.hwrepo.pin_relationship_checks import pin_relationship_checks

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize(
    ("complete", "numbers", "expected"),
    (
        (("J1",), ("1", "2"), "PASS"),
        ((), ("1", "2"), "FAIL"),
        (("J1",), ("1", "1"), "FAIL"),
        (("J1",), (), "FAIL"),
    ),
)
def test_complete_inventory_is_required_only_when_requested(
    complete: tuple[str, ...], numbers: tuple[str, ...], expected: str
) -> None:
    observed = NetlistContract(
        components={"J1": ComponentContract(value="Synthetic", footprint="")},
        component_symbols={"J1": "Synthetic:Connector"},
        nets={"RAIL": ("J1.1",)},
        component_pin_numbers={"J1": numbers},
        complete_symbol_inventories=complete,
    )
    rule = PinRelationshipRule(
        id="return",
        basis="Synthetic",
        topology="assigned",
        pins=("J1.1",),
        require_complete_symbol_inventory=True,
    )
    spec = PinConnectivityAnalysis(basis="Synthetic", rules=(rule,))
    result = pin_relationship_checks(spec, observed)[0]
    assert result.status == expected
    if expected == "FAIL":
        assert "incomplete native symbol inventories" in result.detail
    relaxed = rule.model_copy(update={"require_complete_symbol_inventory": False})
    relaxed_result = pin_relationship_checks(
        spec.model_copy(update={"rules": (relaxed,)}), observed
    )[0]
    assert relaxed_result.status == ("PASS" if numbers == ("1", "2") else "FAIL")


def test_required_peer_inventory_is_included() -> None:
    observed = NetlistContract(
        components={
            ref: ComponentContract(value="Synthetic", footprint="") for ref in ("J1", "J2")
        },
        component_symbols={"J1": "Synthetic:Connector", "J2": "Synthetic:Connector"},
        component_pin_numbers={"J1": ("1",), "J2": ("1",)},
        complete_symbol_inventories=("J1",),
        nets={"RETURN": ("J1.1", "J2.1")},
    )
    rule = PinRelationshipRule(
        id="return",
        basis="Synthetic",
        topology="common_net",
        pins=("J1.1", "J1.2"),
        required_peer_pins=("J2.1",),
        require_complete_symbol_inventory=True,
    )
    observed = observed.model_copy(
        update={
            "component_pin_numbers": {"J1": ("1", "2"), "J2": ("1",)},
            "nets": {"RETURN": ("J1.1", "J1.2", "J2.1")},
        }
    )
    spec = PinConnectivityAnalysis(basis="Synthetic", rules=(rule,))
    result = pin_relationship_checks(spec, observed)[0]
    assert result.status == "FAIL" and "J2" in result.detail
    complete = observed.model_copy(update={"complete_symbol_inventories": ("J1", "J2")})
    assert pin_relationship_checks(spec, complete)[0].status == "PASS"


def test_explicit_forbidden_peer_requires_inventory_when_enabled() -> None:
    observed = NetlistContract(
        components={
            ref: ComponentContract(value="Synthetic", footprint="") for ref in ("J1", "J2")
        },
        component_symbols={"J1": "Synthetic:A", "J2": "Synthetic:B"},
        component_pin_numbers={"J1": ("1",), "J2": ("1",)},
        complete_symbol_inventories=("J1",),
        nets={"RETURN": ("J1.1",), "OTHER": ("J2.1",)},
    )
    rule = PinRelationshipRule(
        id="isolation",
        basis="Synthetic",
        topology="assigned",
        pins=("J1.1",),
        forbidden_peer_pins=("J2.1",),
        require_complete_symbol_inventory=True,
    )
    spec = PinConnectivityAnalysis(basis="Synthetic", rules=(rule,))
    assert pin_relationship_checks(spec, observed)[0].status == "FAIL"
    complete = observed.model_copy(update={"complete_symbol_inventories": ("J1", "J2")})
    assert pin_relationship_checks(spec, complete)[0].status == "PASS"
