"""Review direct bypasses of SPDT relay contacts."""

from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.component_relay_contacts import (
    relay_contact_candidates,
    relay_contact_joins,
)
from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from tests.design_lint_fixtures.relay_contacts import relay_contact_netlist

RULE_ID = "component.relay_contact_bypassed"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_bypassed_contact_requests_review():
    observed = relay_contact_netlist()
    (source,) = relay_contact_joins(observed)
    assert source.common_pin == "K1.11"
    assert source.switched_pins == ("K1.14",)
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


def test_separate_contacts_are_quiet():
    assert relay_contact_joins(relay_contact_netlist(bypass=False)) == ()


@pytest.mark.parametrize("pin", ("K1.11", "K1.14"))
def test_explicit_open_contact_cannot_establish_a_bypass(pin):
    observed = relay_contact_netlist().model_copy(update={"unconnected_nets": {"open": (pin,)}})
    assert relay_contact_joins(observed) == ()


def test_throws_without_common_do_not_trigger():
    observed = relay_contact_netlist(bypass=False)
    changed = observed.model_copy(update={"nets": {"C": ("K1.11",), "T": ("K1.12", "K1.14")}})
    assert relay_contact_joins(changed) == ()


def test_dnp_ambiguous_and_unknown_symbols_are_quiet():
    observed = relay_contact_netlist()
    for change in (
        {"dnp_components": ("K1",)},
        {"component_symbols": {"K1": "Relay:Relay_SPDT_Latching_1coil"}},
        {"nets": {**observed.nets, "OTHER": ("K1.11",)}},
        {"component_pin_numbers": {"K1": ("11", "12", "14")}},
    ):
        assert relay_contact_joins(observed.model_copy(update=change)) == ()


def test_reordering_and_renaming_preserve_join():
    observed = relay_contact_netlist()
    (source,) = relay_contact_joins(observed)
    changed = observed.model_copy(
        update={"nets": {"RENAMED": ("K1.14", "K1.11"), "NC": ("K1.12",)}}
    )
    assert relay_contact_joins(changed) == (replace(source, net="RENAMED"),)


def test_candidate_rejects_changed_evidence():
    (candidate,) = relay_contact_candidates(relay_contact_netlist())
    with pytest.raises(ValueError, match="fields must match"):
        replace(candidate, evidence={"net": ("OTHER",)})


@pytest.mark.parametrize("pin", ("K1.11", "K1.14"))
@pytest.mark.parametrize("fault", ("no-connect", "repeated"))
def test_unreliable_native_contact_cannot_establish_bypass(pin: str, fault: str) -> None:
    observed = relay_contact_netlist()
    if fault == "no-connect":
        observed = observed.model_copy(update={"pin_electrical_types": {pin: "no_connect"}})
    else:
        net = next(net for net, pins in observed.nets.items() if pin in pins)
        observed = observed.model_copy(
            update={"nets": {**observed.nets, net: (*observed.nets[net], pin)}}
        )
    assert not relay_contact_joins(observed)


def test_case_variant_dnp_relay_cannot_establish_bypass() -> None:
    observed = relay_contact_netlist().model_copy(update={"dnp_components": ("k1",)})
    assert not relay_contact_joins(observed)


def test_ambiguous_relay_symbol_cannot_establish_bypass() -> None:
    observed = relay_contact_netlist()
    observed = observed.model_copy(
        update={"component_symbols": {**observed.component_symbols, "k1": "Relay:Other"}}
    )
    assert not relay_contact_joins(observed)
