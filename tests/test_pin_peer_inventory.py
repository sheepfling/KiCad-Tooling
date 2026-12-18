"""Require complete native evidence for external fanout members."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)
from kicad_tooling.hwrepo.pin_relationship_checks import pin_relationship_checks

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.return_path_lint]


def _rule() -> PinRelationshipRule:
    return PinRelationshipRule(
        id="fanout",
        basis="Synthetic",
        topology="assigned",
        pins=("J1.1",),
        minimum_external_pins=1,
        maximum_external_pins=1,
        require_complete_peer_inventories=True,
    )


@pytest.mark.parametrize(
    ("complete", "peer_numbers", "status"),
    ((("J2",), ("1",), "PASS"), ((), ("1",), "FAIL"), (("J2",), ("2",), "FAIL")),
)
def test_external_inventory_evidence(
    complete: tuple[str, ...], peer_numbers: tuple[str, ...], status: str
) -> None:
    observed = NetlistContract(
        components={
            ref: ComponentContract(value="Synthetic", footprint="") for ref in ("J1", "J2")
        },
        component_symbols={"J1": "Synthetic:A", "J2": "Synthetic:B"},
        component_pin_numbers={"J1": ("1",), "J2": peer_numbers},
        complete_symbol_inventories=complete,
        nets={"RETURN": ("J1.1", "J2.1")},
    )
    spec = PinConnectivityAnalysis(basis="Synthetic", rules=(_rule(),))
    check = pin_relationship_checks(spec, observed)[0]
    assert check.status == status
    if status == "FAIL":
        assert "incomplete native peer inventories" in check.detail


def test_peer_inventory_policy_requires_a_peer_constraint() -> None:
    with pytest.raises(ValidationError, match="peer or fanout constraint"):
        PinRelationshipRule(
            id="none",
            basis="Synthetic",
            topology="assigned",
            pins=("J1.1",),
            require_complete_peer_inventories=True,
        )
