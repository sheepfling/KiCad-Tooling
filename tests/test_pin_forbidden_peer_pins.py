"""Reviewed pin isolation and native identity controls."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)
from kicad_tooling.hwrepo.pin_relationship_checks import pin_relationship_checks

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.return_path_lint]


def isolation_rule() -> PinRelationshipRule:
    return PinRelationshipRule(
        id="return",
        basis="Synthetic isolation",
        topology="common_net",
        pins=("J1.1", "J2.1"),
        forbidden_peer_pins=("U1.2",),
    )


@pytest.mark.parametrize("case", ("separate", "open", "short", "unknown", "ambiguous"))
def test_forbidden_peer_isolation(case: str) -> None:
    refs = ("J1", "J2", "U1")
    nets: dict[str, tuple[str, ...]] = {"RETURN": ("J1.1", "J2.1")}
    if case == "short":
        nets["RETURN"] += ("U1.2",)
    elif case in {"separate", "ambiguous"}:
        nets["OTHER"] = ("U1.2",)
        if case == "ambiguous":
            nets["THIRD"] = ("U1.2",)
    observed = NetlistContract(
        components={ref: ComponentContract(value="Synthetic", footprint="") for ref in refs},
        component_symbols={ref: "Synthetic:Part" for ref in refs},
        component_pin_numbers={
            "J1": ("1",),
            "J2": ("1",),
            "U1": ("1",) if case == "unknown" else ("1", "2"),
        },
        complete_symbol_inventories=("U1",) if case == "open" else (),
        nets=nets,
    )
    (check,) = pin_relationship_checks(
        PinConnectivityAnalysis(basis="Synthetic", rules=(isolation_rule(),)), observed
    )
    assert check.status == ("PASS" if case in {"separate", "open"} else "FAIL")


def test_open_forbidden_pin_requires_complete_inventory() -> None:
    observed = NetlistContract(
        components={
            ref: ComponentContract(value="Synthetic", footprint="") for ref in ("J1", "J2", "U1")
        },
        component_symbols={ref: "Synthetic:Part" for ref in ("J1", "J2", "U1")},
        component_pin_numbers={"J1": ("1",), "J2": ("1",), "U1": ("2",)},
        nets={"RETURN": ("J1.1", "J2.1")},
    )
    spec = PinConnectivityAnalysis(basis="Synthetic", rules=(isolation_rule(),))
    assert pin_relationship_checks(spec, observed)[0].status == "FAIL"
    complete = observed.model_copy(update={"complete_symbol_inventories": ("U1",)})
    assert pin_relationship_checks(spec, complete)[0].status == "PASS"


@pytest.mark.parametrize("fault", ("repeated", "no-connect"))
def test_forbidden_peer_rejects_contradictory_native_assignments(fault: str) -> None:
    source = NetlistContract(
        components={
            ref: ComponentContract(value="Synthetic", footprint="") for ref in ("J1", "J2", "U1")
        },
        component_symbols={ref: "Synthetic:Part" for ref in ("J1", "J2", "U1")},
        component_pin_numbers={"J1": ("1",), "J2": ("1",), "U1": ("2",)},
        nets={"RETURN": ("J1.1", "J2.1"), "OTHER": ("U1.2",)},
    )
    spec = PinConnectivityAnalysis(basis="Synthetic", rules=(isolation_rule(),))
    assert pin_relationship_checks(spec, source)[0].status == "PASS"
    updates = (
        {"nets": {**source.nets, "OTHER": ("U1.2", "U1.2")}}
        if fault == "repeated"
        else {"pin_electrical_types": {"U1.2": "no_connect"}}
    )
    assert pin_relationship_checks(spec, source.model_copy(update=updates))[0].status == "FAIL"


@pytest.mark.parametrize("pins", (("J1.1",), ("U1.2", "u1.2"), ("U1",)))
def test_forbidden_peer_rejects_invalid_identifiers(pins: tuple[str, ...]) -> None:
    with pytest.raises(ValidationError):
        PinRelationshipRule.model_validate(
            {**isolation_rule().model_dump(), "forbidden_peer_pins": pins}
        )


def test_forbidden_peer_rejects_transitive_common_net() -> None:
    bridge = PinRelationshipRule(
        id="bridge", basis="Synthetic", topology="common_net", pins=("J2.1", "U1.2")
    )
    with pytest.raises(ValidationError, match="required on the same net"):
        PinConnectivityAnalysis(basis="Synthetic", rules=(isolation_rule(), bridge))


def test_forbidden_peer_rejects_contradictory_open_evidence() -> None:
    observed = NetlistContract.model_construct(
        components={
            ref: ComponentContract(value="Synthetic", footprint="") for ref in ("J1", "J2", "U1")
        },
        component_symbols={ref: "Synthetic:Part" for ref in ("J1", "J2", "U1")},
        component_pin_numbers={"J1": ("1",), "J2": ("1",), "U1": ("2",)},
        nets={"RETURN": ("J1.1", "J2.1"), "OTHER": ("U1.2",)},
        unconnected_nets={"OPEN": ("U1.2",)},
    )
    (check,) = pin_relationship_checks(
        PinConnectivityAnalysis(basis="Synthetic", rules=(isolation_rule(),)), observed
    )
    assert check.status == "FAIL" and "ambiguous native identity" in check.detail
