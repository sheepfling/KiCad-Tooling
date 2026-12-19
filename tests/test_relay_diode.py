"""Review forward-biased relay suppression diodes on named rails."""

from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.component_rail_potentials import named_net_potential
from kicad_tooling.hwrepo.component_relay_diode_orientation import (
    relay_diode_candidates,
    reversed_relay_diodes,
)
from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from tests.design_lint_fixtures.relay_diode import relay_diode_netlist

RULE_ID = "component.relay_suppression_diode_reversed"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_reversed_diode_requests_review():
    observed = relay_diode_netlist()
    (source,) = reversed_relay_diodes(observed)
    assert source.anode == "D1.2"
    assert source.anode_net == "+12V"
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic",
        observed=observed,
        netlist_sha256="a" * 64,
    )
    assert any(
        f.rule_id == RULE_ID and f.mode == "review"
        for f in evaluate("synthetic", coach, DesignLintPolicy()).findings
    )


def test_correct_orientation_is_quiet():
    assert reversed_relay_diodes(relay_diode_netlist(reversed_diode=False)) == ()


@pytest.mark.parametrize("reverse", (False, True))
def test_ambiguous_pin_role_cannot_establish_named_rail_potential(reverse: bool) -> None:
    functions = {"U1.1": "+5V", "u1.1": "+5V"}
    if reverse:
        functions = dict(reversed(tuple(functions.items())))
    assert named_net_potential("UNLABELED", ("U1.1",), functions) is None


@pytest.mark.parametrize("pin", ("K1.A1", "K1.A2", "D1.1", "D1.2"))
def test_open_coil_or_diode_terminal_cannot_establish_orientation(pin):
    source = relay_diode_netlist()
    contradictory = source.model_copy(update={"unconnected_nets": {"open": (pin.lower(),)}})
    assert not reversed_relay_diodes(contradictory)
    assert reversed_relay_diodes(source)


def test_unknown_rails_dnp_and_ambiguous_paths_are_quiet():
    observed = relay_diode_netlist()
    for change in (
        {"nets": {"UNKNOWN_A": observed.nets["+12V"], "UNKNOWN_B": observed.nets["GND"]}},
        {"dnp_components": ("D1",)},
        {"dnp_components": ("K1",)},
        {"nets": {**observed.nets, "OTHER": ("D1.2",)}},
    ):
        assert reversed_relay_diodes(observed.model_copy(update=change)) == ()


def test_reordering_preserves_orientation():
    observed = relay_diode_netlist()
    (source,) = reversed_relay_diodes(observed)
    changed = observed.model_copy(
        update={
            "nets": {
                key: tuple(reversed(pins)) for key, pins in reversed(tuple(observed.nets.items()))
            }
        }
    )
    assert reversed_relay_diodes(changed) == (source,)


def test_candidate_rejects_changed_evidence():
    (candidate,) = relay_diode_candidates(relay_diode_netlist())
    with pytest.raises(ValueError, match="fields must match"):
        replace(candidate, evidence={"anode_net": ("OTHER",)})


@pytest.mark.parametrize("pin", ("K1.A1", "K1.A2", "D1.1", "D1.2"))
@pytest.mark.parametrize("fault", ("no-connect", "repeated"))
def test_unreliable_native_terminal_cannot_establish_relay_orientation(
    pin: str, fault: str
) -> None:
    observed = relay_diode_netlist()
    if fault == "no-connect":
        observed = observed.model_copy(update={"pin_electrical_types": {pin: "no_connect"}})
    else:
        net = next(net for net, pins in observed.nets.items() if pin in pins)
        observed = observed.model_copy(
            update={"nets": {**observed.nets, net: (*observed.nets[net], pin)}}
        )
    assert not reversed_relay_diodes(observed)


@pytest.mark.parametrize("pin", ("K1.A1", "K1.A2", "D1.1", "D1.2"))
def test_no_connect_terminal_cannot_establish_suppression_orientation(pin: str) -> None:
    observed = relay_diode_netlist()
    observed = observed.model_copy(update={"pin_electrical_types": {pin: "no_connect"}})
    assert not reversed_relay_diodes(observed)


def test_case_variant_dnp_relay_cannot_establish_orientation() -> None:
    observed = relay_diode_netlist().model_copy(update={"dnp_components": ("k1",)})
    assert not reversed_relay_diodes(observed)


def test_ambiguous_relay_symbol_cannot_establish_orientation() -> None:
    observed = relay_diode_netlist()
    observed = observed.model_copy(
        update={"component_symbols": {**observed.component_symbols, "k1": "Relay:Other"}}
    )
    assert not reversed_relay_diodes(observed)
