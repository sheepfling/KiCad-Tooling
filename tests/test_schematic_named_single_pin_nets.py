"""Review named nets with a single reliable physical pin."""

import pytest

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.schematic_named_single_pin_nets import (
    schematic_named_single_pin_net_candidates,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.schematic_lint]


def singleton_fixture() -> NetlistContract:
    return NetlistContract(
        components={
            ref: ComponentContract(value="Synthetic", footprint="") for ref in ("J1", "U1")
        },
        component_symbols={"J1": "Synthetic:Connector", "U1": "Synthetic:Part"},
        component_pin_numbers={"J1": ("1", "2"), "U1": ("1",)},
        nets={"DATA": ("J1.1",), "RETURN": ("J1.2", "U1.1")},
    )


def test_named_singleton_requires_review() -> None:
    (finding,) = schematic_named_single_pin_net_candidates(singleton_fixture())
    assert finding.rule_id == "schematic.named_single_pin_net"
    assert finding.evidence == {
        "net": ("DATA",),
        "pin": ("J1.1",),
        "symbol": ("Synthetic:Connector",),
    }


@pytest.mark.parametrize(
    "net", ("Net-(J1-Pin_1)", "/Sheet/Net-(J1-Pin_1)", "unconnected-(J1-Pad1)")
)
def test_generated_names_are_quiet(net: str) -> None:
    observed = singleton_fixture().model_copy(update={"nets": {net: ("J1.1",)}})
    assert not schematic_named_single_pin_net_candidates(observed)


def test_connected_control_and_order_are_stable() -> None:
    observed = singleton_fixture()
    connected = observed.model_copy(update={"nets": {"DATA": ("J1.1", "U1.1")}})
    assert not schematic_named_single_pin_net_candidates(connected)
    reversed_nets = dict(reversed(tuple(observed.nets.items())))
    assert schematic_named_single_pin_net_candidates(observed) == (
        schematic_named_single_pin_net_candidates(
            observed.model_copy(update={"nets": reversed_nets})
        )
    )


@pytest.mark.parametrize(
    "updates",
    (
        {"dnp_components": ("J1",)},
        {"component_symbols": {"J1": "power:GND"}},
        {"component_symbols": {}},
        {"unconnected_nets": {"unconnected-(J1-Pad1)": ("J1.1",)}},
        {"component_pin_numbers": {"J1": ("2",)}},
        {"pin_electrical_types": {"J1.1": "no_connect"}},
        {"nets": {"DATA": ("J1.1",), "OTHER": ("J1.1",)}},
    ),
)
def test_unreliable_or_nonphysical_evidence_is_quiet(updates: dict) -> None:
    assert not schematic_named_single_pin_net_candidates(
        singleton_fixture().model_copy(update=updates)
    )


@pytest.mark.parametrize("reverse", (False, True))
def test_ambiguous_symbol_cannot_establish_singleton_evidence(reverse: bool) -> None:
    from dataclasses import replace

    entries = (("J1", "Synthetic:Connector"), ("j1", "power:GND"))
    (candidate,) = schematic_named_single_pin_net_candidates(singleton_fixture())
    source = singleton_fixture().model_copy(
        update={"component_symbols": dict(reversed(entries) if reverse else entries)}
    )
    assert not schematic_named_single_pin_net_candidates(source)
    with pytest.raises(ValueError, match="native scan"):
        replace(candidate.source_evidence, scan=type(candidate.source_evidence.scan)(source))


def test_singleton_evidence_rejects_changed_source_and_projection() -> None:
    from dataclasses import replace

    from kicad_tooling.hwrepo.schematic_named_single_pin_evidence import (
        NamedSinglePinCandidate,
        NamedSinglePinEvidence,
    )
    from kicad_tooling.hwrepo.schematic_named_single_pin_scan import NamedSinglePinScan

    observed = singleton_fixture()
    (candidate,) = schematic_named_single_pin_net_candidates(observed)
    assert isinstance(candidate, NamedSinglePinCandidate)
    observed.nets["DATA"] = ("U1.1",)
    assert candidate.source_evidence.scan.observed.nets["DATA"] == ("J1.1",)
    with pytest.raises(ValueError, match="native evidence"):
        replace(candidate, evidence={"net": ("DATA",), "pin": ("U1.1",)})
    with pytest.raises(ValueError, match="native scan"):
        NamedSinglePinEvidence(NamedSinglePinScan(observed), "DATA", "J1.1", "Synthetic:Connector")


def test_singleton_review_requires_an_explicit_project_decision() -> None:
    from tests.test_two_pin_passives import lint_report

    report = lint_report(singleton_fixture())
    assert not any(item.rule_id == "schematic.named_single_pin_net" for item in report.findings)
