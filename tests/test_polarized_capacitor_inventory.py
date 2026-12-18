"""Extra native terminals cannot establish capacitor polarity."""

import pytest

from kicad_tooling.hwrepo.component_polarized_capacitor_orientation import (
    polarized_capacitors_on_reversed_named_rails,
)
from tests.design_lint_fixtures.polarized_capacitor import netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="component.polarized_capacitor_reversed_on_named_rails"),
]


def test_uninventoried_terminal_cannot_establish_reversed_polarity() -> None:
    source = netlist()
    contradictory = source.model_copy(update={"nets": {**source.nets, "OTHER": ("C1.3",)}})
    assert not polarized_capacitors_on_reversed_named_rails(contradictory)
    assert len(polarized_capacitors_on_reversed_named_rails(source)) == 1


def test_open_peer_cannot_supply_a_named_rail_role() -> None:
    source = netlist(
        positive_terminal_net="LOCAL_A",
        negative_terminal_net="LOCAL_B",
        positive_peer_function="GND",
        negative_peer_function="VCC",
    )
    assert len(polarized_capacitors_on_reversed_named_rails(source)) == 1
    for pin in ("U1.1", "U2.1"):
        observed = source.model_copy(update={"unconnected_nets": {"open": (pin.lower(),)}})
        assert not polarized_capacitors_on_reversed_named_rails(observed)


def test_ambiguous_peer_cannot_supply_a_named_rail_role() -> None:
    source = netlist(
        positive_terminal_net="LOCAL_A",
        negative_terminal_net="LOCAL_B",
        positive_peer_function="GND",
        negative_peer_function="VCC",
    )
    for pin in ("U1.1", "U2.1"):
        observed = source.model_copy(update={"nets": {**source.nets, "OTHER": (pin,)}})
        assert not polarized_capacitors_on_reversed_named_rails(observed)


@pytest.mark.parametrize("fault", ("no-connect", "repeated", "duplicate-component"))
def test_unreliable_capacitor_terminals_cannot_establish_polarity(fault: str) -> None:
    source = netlist()
    if fault == "no-connect":
        observed = source.model_copy(update={"pin_electrical_types": {"C1.1": "no_connect"}})
    elif fault == "repeated":
        first_net = next(net for net, pins in source.nets.items() if "C1.1" in pins)
        observed = source.model_copy(
            update={"nets": {**source.nets, first_net: (*source.nets[first_net], "C1.1")}}
        )
    else:
        observed = source.model_copy(
            update={"components": {**source.components, "c1": source.components["C1"]}}
        )
    assert not polarized_capacitors_on_reversed_named_rails(observed)


def test_polarity_projection_rejects_stale_native_source() -> None:
    from kicad_tooling.hwrepo.design_lint_component_polarity_candidate_evidence import (
        project_component_polarity_evidence,
    )

    (candidate,) = polarized_capacitors_on_reversed_named_rails(netlist())
    source = candidate.source_evidence
    object.__setattr__(
        source, "observed", netlist(positive_terminal_net="GND", negative_terminal_net="+5V")
    )
    with pytest.raises(ValueError):
        project_component_polarity_evidence(source)


def test_duplicate_symbol_identity_cannot_establish_polarity() -> None:
    source = netlist()
    observed = source.model_copy(
        update={"component_symbols": {**source.component_symbols, "c1": "Device:C_Polarized"}}
    )
    assert not polarized_capacitors_on_reversed_named_rails(observed)


def test_unfitted_peer_cannot_establish_a_rail_role() -> None:
    source = netlist(
        positive_terminal_net="LOCAL_A",
        negative_terminal_net="LOCAL_B",
        positive_peer_function="GND",
        negative_peer_function="VCC",
    )
    assert polarized_capacitors_on_reversed_named_rails(source)
    for reference in ("U1", "U2"):
        observed = source.model_copy(update={"dnp_components": (reference,)})
        assert not polarized_capacitors_on_reversed_named_rails(observed)
