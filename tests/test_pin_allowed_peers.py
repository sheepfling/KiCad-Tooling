"""Exact external pin allowlist fault and control cases."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)
from kicad_tooling.hwrepo.pin_relationship_checks import pin_relationship_checks

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize(("peer", "status"), (("U1.1", "PASS"), ("U1.2", "FAIL")))
def test_allowed_external_pin_identity(peer: str, status: str) -> None:
    observed = NetlistContract(
        components={
            ref: ComponentContract(value="Synthetic", footprint="") for ref in ("J1", "U1")
        },
        component_symbols={ref: "Synthetic:Part" for ref in ("J1", "U1")},
        component_pin_numbers={"J1": ("1",), "U1": ("1", "2")},
        nets={"RAIL": ("J1.1", peer)},
    )
    rule = PinRelationshipRule(
        id="allowed",
        basis="Synthetic",
        topology="assigned",
        pins=("J1.1",),
        allowed_peer_pins=("U1.1",),
    )
    (check,) = pin_relationship_checks(
        PinConnectivityAnalysis(basis="Synthetic", rules=(rule,)), observed
    )
    assert check.status == status
    if status == "FAIL":
        assert "unexpected external peers" in check.detail


@pytest.mark.parametrize(
    "updates",
    (
        {"allowed_peer_pins": ("J1.2",)},
        {"allowed_peer_pins": ("U1.1", "u1.1")},
        {"allowed_peer_pins": ("U1.1",), "forbidden_peer_pins": ("U1.1",)},
        {"allowed_peer_pins": ("U1.1",), "minimum_peer_components": 2},
    ),
)
def test_invalid_allowed_peer_contract(updates: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        PinRelationshipRule.model_validate(
            {
                "id": "allowed",
                "basis": "Synthetic",
                "topology": "assigned",
                "pins": ("J1.1",),
                **updates,
            }
        )


def test_allowlist_rejects_transitively_required_external_pin() -> None:
    rules = (
        PinRelationshipRule(
            id="allow",
            basis="Synthetic",
            topology="assigned",
            pins=("J1.1",),
            allowed_peer_pins=("J2.1",),
        ),
        PinRelationshipRule(
            id="common", basis="Synthetic", topology="common_net", pins=("J1.1", "J2.1")
        ),
        PinRelationshipRule(
            id="bridge", basis="Synthetic", topology="common_net", pins=("J2.1", "U1.1")
        ),
    )
    with pytest.raises(ValidationError, match="excludes guaranteed common-net peers"):
        PinConnectivityAnalysis(basis="Synthetic", rules=rules)
