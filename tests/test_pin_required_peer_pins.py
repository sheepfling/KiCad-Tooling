"""Require all reviewed external pins on one common net."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.electrical import pin_relationship_checks
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize("case", ("complete", "wrong-net", "open", "dnp"))
def test_all_required_peer_pins(case: str) -> None:
    nets: dict[str, tuple[str, ...]] = {"RAIL": ("J1.1", "J2.1", "U1.1", "U1.2")}
    if case in {"wrong-net", "open"}:
        nets["RAIL"] = ("J1.1", "J2.1", "U1.1")
        if case == "wrong-net":
            nets["OTHER"] = ("U1.2",)
    observed = NetlistContract(
        components={
            ref: ComponentContract(value="Synthetic", footprint="") for ref in ("J1", "J2", "U1")
        },
        component_symbols={ref: "Synthetic:Part" for ref in ("J1", "J2", "U1")},
        component_pin_numbers={"J1": ("1",), "J2": ("1",), "U1": ("1", "2")},
        nets=nets,
        dnp_components=("U1",) if case == "dnp" else (),
    )
    rule = PinRelationshipRule(
        id="common",
        basis="Synthetic complete pin requirement",
        topology="common_net",
        pins=("J1.1", "J2.1"),
        required_peer_pins=("U1.1", "U1.2"),
    )
    (check,) = pin_relationship_checks(
        PinConnectivityAnalysis(basis="Synthetic", rules=(rule,)), observed
    )
    assert check.status == ("PASS" if case == "complete" else "FAIL")
    if case != "complete":
        assert "missing required peer pins" in check.detail


@pytest.mark.parametrize(
    "updates",
    (
        {"topology": "assigned", "required_peer_pins": ("U1.1",)},
        {"required_peer_pins": ("J1.2",)},
        {"required_peer_pins": ("U1.1", "u1.1")},
        {"required_peer_pins": ("U1",)},
    ),
)
def test_required_peer_policy_validation(updates: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        PinRelationshipRule.model_validate(
            {
                "id": "common",
                "basis": "Synthetic",
                "topology": "common_net",
                "pins": ("J1.1", "J2.1"),
                **updates,
            }
        )


def test_required_peer_pins_participate_in_contract_closure() -> None:
    common = PinRelationshipRule(
        id="common",
        basis="Synthetic common net",
        topology="common_net",
        pins=("J1.1", "J2.1"),
        required_peer_pins=("U1.1",),
    )
    exclude = PinRelationshipRule(
        id="exclude",
        basis="Synthetic exclusion",
        topology="assigned",
        pins=("U1.1",),
        forbidden_nets=("RETURN",),
    )
    named = PinRelationshipRule(
        id="named",
        basis="Synthetic rail",
        topology="common_net",
        pins=("J1.1", "J3.1"),
        net="RETURN",
    )
    with pytest.raises(ValidationError, match="forbidden nets"):
        PinConnectivityAnalysis(basis="Synthetic", rules=(common, exclude, named))


def test_required_peer_cannot_be_required_separate() -> None:
    common = PinRelationshipRule(
        id="common",
        basis="Synthetic common net",
        topology="common_net",
        pins=("J1.1", "J2.1"),
        required_peer_pins=("U1.1",),
    )
    separate = PinRelationshipRule(
        id="separate",
        basis="Synthetic isolation",
        topology="separate_nets",
        pins=("J1.1", "U1.1"),
    )
    with pytest.raises(ValidationError, match="must share a net"):
        PinConnectivityAnalysis(basis="Synthetic", rules=(common, separate))


def test_required_peer_cannot_be_declared_unconnected() -> None:
    common = PinRelationshipRule(
        id="common",
        basis="Synthetic common net",
        topology="common_net",
        pins=("J1.1", "J2.1"),
        required_peer_pins=("U1.1",),
    )
    unused = PinRelationshipRule(
        id="unused",
        basis="Synthetic unused",
        topology="unconnected",
        pins=("U1.1",),
    )
    with pytest.raises(ValidationError, match="required connected"):
        PinConnectivityAnalysis(basis="Synthetic", rules=(common, unused))
