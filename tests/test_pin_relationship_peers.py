"""Check required external fitted peers for authored pin relationships."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.electrical import pin_relationship_checks
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize("case", ("connected", "singleton", "dnp", "ambiguous", "same-component"))
def test_external_fitted_component_minimum(case: str) -> None:
    rule = PinRelationshipRule(
        id="source",
        basis="Synthetic external source",
        topology="assigned",
        pins=("J1.1",),
        minimum_peer_components=1,
    )
    components = {
        ref: ComponentContract(value="Synthetic", footprint="") for ref in ("J1", "U1", "U2")
    }
    nets: dict[str, tuple[str, ...]] = {"RAIL": ("J1.1", "U1.1")}
    if case == "singleton":
        nets = {"RAIL": ("J1.1",)}
    elif case == "ambiguous":
        nets["OTHER"] = ("U1.1",)
    elif case == "same-component":
        nets = {"RAIL": ("J1.1", "J1.2")}
    observed = NetlistContract(
        components=components,
        component_symbols={ref: "Synthetic:Part" for ref in components},
        nets=nets,
        dnp_components=("U1",) if case == "dnp" else (),
    )
    (check,) = pin_relationship_checks(
        PinConnectivityAnalysis(basis="Synthetic", rules=(rule,)), observed
    )
    assert check.status == ("PASS" if case == "connected" else "FAIL")
    if case != "connected":
        assert "insufficient peers" in check.detail


def test_multiple_pins_on_one_peer_count_once() -> None:
    observed = NetlistContract(
        components={
            ref: ComponentContract(value="Synthetic", footprint="") for ref in ("J1", "U1")
        },
        component_symbols={"J1": "Synthetic:Port", "U1": "Synthetic:Part"},
        nets={"RAIL": ("J1.1", "J1.2", "U1.1", "U1.2")},
    )
    rule = PinRelationshipRule(
        id="source",
        basis="Synthetic",
        topology="common_net",
        pins=("J1.1", "J1.2"),
        minimum_peer_components=2,
    )
    (check,) = pin_relationship_checks(
        PinConnectivityAnalysis(basis="Synthetic", rules=(rule,)), observed
    )
    assert check.status == "FAIL" and "1 external fitted" in check.detail


def test_peer_requirement_only_for_assigned_or_common_rules() -> None:
    with pytest.raises(ValidationError, match="Only assigned or common-net"):
        PinRelationshipRule(
            id="unused",
            basis="Synthetic",
            topology="unconnected",
            pins=("J1.1",),
            minimum_peer_components=1,
        )


@pytest.mark.parametrize("case", ("known", "stale-pin", "ambiguous-reference", "ambiguous-pin"))
def test_peer_identity_must_match_available_native_inventory(case: str) -> None:
    components = {ref: ComponentContract(value="Synthetic", footprint="") for ref in ("J1", "U1")}
    if case == "ambiguous-reference":
        components["u1"] = ComponentContract(value="Synthetic", footprint="")
    observed = NetlistContract(
        components=components,
        component_symbols={ref: "Synthetic:Part" for ref in components},
        component_pin_numbers={"J1": ("1",), "U1": ("2",) if case == "stale-pin" else ("1",)},
        nets={"RAIL": ("J1.1", "U1.1")},
        pin_functions={"u1.1": "FUNCTION"} if case == "ambiguous-pin" else {},
    )
    rule = PinRelationshipRule(
        id="peer",
        basis="Synthetic",
        topology="assigned",
        pins=("J1.1",),
        minimum_peer_components=1,
    )
    (check,) = pin_relationship_checks(
        PinConnectivityAnalysis(basis="Synthetic", rules=(rule,)), observed
    )
    assert check.status == ("PASS" if case == "known" else "FAIL")


def test_unassigned_rule_component_never_counts_as_external() -> None:
    from kicad_tooling.hwrepo.pin_relationship_peers import insufficient_pin_peers

    observed = NetlistContract(
        components={
            ref: ComponentContract(value="Synthetic", footprint="") for ref in ("J1", "J2")
        },
        nets={"RAIL": ("J1.1", "J2.2")},
    )
    issues = insufficient_pin_peers(observed, {"J1.1": "RAIL"}, ("J1.1", "J2.1"), 1)
    assert len(issues) == 1 and "0 external fitted" in issues[0]


@pytest.mark.parametrize("expected", ("U1", "U2"))
def test_peer_reference_scope(expected: str) -> None:
    observed = NetlistContract(
        components={
            ref: ComponentContract(value="Synthetic", footprint="") for ref in ("J1", "U1", "U2")
        },
        component_symbols={ref: "Synthetic:Part" for ref in ("J1", "U1", "U2")},
        nets={"RAIL": ("J1.1", "U1.1")},
    )
    rule = PinRelationshipRule(
        id="source",
        basis="Synthetic reviewed peer",
        topology="assigned",
        pins=("J1.1",),
        minimum_peer_components=1,
        peer_references=(expected,),
    )
    (check,) = pin_relationship_checks(
        PinConnectivityAnalysis(basis="Synthetic", rules=(rule,)), observed
    )
    assert check.status == ("PASS" if expected == "U1" else "FAIL")


@pytest.mark.parametrize(
    "updates",
    (
        {"peer_references": ("U1",)},
        {"minimum_peer_components": 2, "peer_references": ("U1",)},
        {"minimum_peer_components": 1, "peer_references": ("J1",)},
        {"minimum_peer_components": 1, "peer_references": ("U1", "u1")},
    ),
)
def test_peer_inventory_policy_validation(updates: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        PinRelationshipRule.model_validate(
            {
                "id": "source",
                "basis": "Synthetic",
                "topology": "assigned",
                "pins": ("J1.1",),
                **updates,
            }
        )


@pytest.mark.parametrize(("peer", "passed"), (("U1.1", True), ("U1.2", False)))
def test_exact_peer_pin_scope(peer: str, passed: bool) -> None:
    observed = NetlistContract(
        components={
            ref: ComponentContract(value="Synthetic", footprint="") for ref in ("J1", "U1")
        },
        component_symbols={"J1": "Synthetic:Port", "U1": "Synthetic:Part"},
        component_pin_numbers={"J1": ("1",), "U1": ("1", "2")},
        nets={"RAIL": ("J1.1", "U1.1"), "OTHER": ("U1.2",)},
    )
    rule = PinRelationshipRule(
        id="source",
        basis="Synthetic exact peer",
        topology="assigned",
        pins=("J1.1",),
        minimum_peer_components=1,
        peer_pins=(peer,),
    )
    (check,) = pin_relationship_checks(
        PinConnectivityAnalysis(basis="Synthetic", rules=(rule,)), observed
    )
    assert (check.status == "PASS") == passed


@pytest.mark.parametrize(
    "updates",
    (
        {"peer_pins": ("U1.1",)},
        {"minimum_peer_components": 2, "peer_pins": ("U1.1", "U1.2")},
        {"minimum_peer_components": 1, "peer_pins": ("J1.2",)},
        {"minimum_peer_components": 1, "peer_pins": ("U1.1", "u1.1")},
        {"minimum_peer_components": 1, "peer_pins": ("U1.1",), "peer_references": ("U1",)},
        {"minimum_peer_components": 1, "peer_pins": ("U1",)},
    ),
)
def test_exact_peer_pin_policy_validation(updates: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        PinRelationshipRule.model_validate(
            {
                "id": "source",
                "basis": "Synthetic",
                "topology": "assigned",
                "pins": ("J1.1",),
                **updates,
            }
        )


def test_peer_inventory_is_built_once_for_multiple_rules(monkeypatch: pytest.MonkeyPatch) -> None:
    from kicad_tooling.hwrepo import pin_relationship_checks as checks_module

    observed = NetlistContract(
        components={
            ref: ComponentContract(value="Synthetic", footprint="") for ref in ("J1", "J2", "U1")
        },
        component_symbols={ref: "Synthetic:Part" for ref in ("J1", "J2", "U1")},
        nets={"RAIL": ("J1.1", "J2.1", "U1.1")},
    )
    rules = tuple(
        PinRelationshipRule(
            id=ref,
            basis="Synthetic",
            topology="assigned",
            pins=(f"{ref}.1",),
            minimum_peer_components=1,
            peer_pins=("U1.1",),
        )
        for ref in ("J1", "J2")
    )
    original = checks_module.fitted_peer_net_index
    calls: list[NetlistContract] = []

    def counted(value: NetlistContract) -> dict[str, set[tuple[str, str]]]:
        calls.append(value)
        return original(value)

    monkeypatch.setattr(checks_module, "fitted_peer_net_index", counted)
    results = pin_relationship_checks(
        PinConnectivityAnalysis(basis="Synthetic", rules=rules), observed
    )
    assert [result.status for result in results] == ["PASS", "PASS"]
    assert calls == [observed]


def test_ambiguous_peer_pin_inventory_is_excluded() -> None:
    observed = NetlistContract(
        components={
            ref: ComponentContract(value="Synthetic", footprint="") for ref in ("J1", "U1")
        },
        component_symbols={"J1": "Synthetic:Port", "U1": "Synthetic:Part"},
        component_pin_numbers={"J1": ("1",), "U1": ("1",), "u1": ("1",)},
        nets={"RAIL": ("J1.1", "U1.1")},
    )
    rule = PinRelationshipRule(
        id="peer",
        basis="Synthetic",
        topology="assigned",
        pins=("J1.1",),
        minimum_peer_components=1,
    )
    (check,) = pin_relationship_checks(
        PinConnectivityAnalysis(basis="Synthetic", rules=(rule,)), observed
    )
    assert check.status == "FAIL"


def test_virtual_power_symbol_cannot_supply_physical_peer() -> None:
    observed = NetlistContract(
        components={
            ref: ComponentContract(value="Synthetic", footprint="") for ref in ("J1", "PWR1")
        },
        component_symbols={"J1": "Synthetic:Port", "PWR1": "power:GND"},
        nets={"GND": ("J1.1", "PWR1.1")},
    )
    rule = PinRelationshipRule(
        id="peer",
        basis="Synthetic",
        topology="assigned",
        pins=("J1.1",),
        minimum_peer_components=1,
    )
    (check,) = pin_relationship_checks(
        PinConnectivityAnalysis(basis="Synthetic", rules=(rule,)), observed
    )
    assert check.status == "FAIL" and "0 external fitted" in check.detail


@pytest.mark.parametrize("symbols", ({}, {"U1": "Synthetic:Part", "u1": "Synthetic:Part"}))
def test_peer_requires_unique_native_symbol_identity(symbols: dict[str, str]) -> None:
    observed = NetlistContract(
        components={
            ref: ComponentContract(value="Synthetic", footprint="") for ref in ("J1", "U1")
        },
        component_symbols=symbols,
        nets={"RAIL": ("J1.1", "U1.1")},
    )
    rule = PinRelationshipRule(
        id="peer",
        basis="Synthetic",
        topology="assigned",
        pins=("J1.1",),
        minimum_peer_components=1,
    )
    (check,) = pin_relationship_checks(
        PinConnectivityAnalysis(basis="Synthetic", rules=(rule,)), observed
    )
    assert check.status == "FAIL"


@pytest.mark.parametrize("case", ("repeated", "no_connect"))
def test_invalid_peer_cannot_satisfy_component_minimum(case: str) -> None:
    observed = NetlistContract(
        components={
            ref: ComponentContract(value="Synthetic", footprint="") for ref in ("J1", "U1")
        },
        component_symbols={"J1": "Synthetic:Port", "U1": "Synthetic:Part"},
        component_pin_numbers={"J1": ("1",), "U1": ("1",)},
        nets={"RAIL": ("J1.1", "U1.1")},
    )
    rule = PinRelationshipRule(
        id="source",
        basis="Synthetic",
        topology="assigned",
        pins=("J1.1",),
        minimum_peer_components=1,
    )
    spec = PinConnectivityAnalysis(basis="Synthetic", rules=(rule,))
    assert pin_relationship_checks(spec, observed)[0].status == "PASS"
    if case == "repeated":
        observed = observed.model_copy(update={"nets": {"RAIL": ("J1.1", "U1.1", "U1.1")}})
    else:
        observed = observed.model_copy(update={"pin_electrical_types": {"U1.1": "no_connect"}})
    result = pin_relationship_checks(spec, observed)[0]
    assert result.status == "FAIL"
    assert "insufficient peers" in result.detail
