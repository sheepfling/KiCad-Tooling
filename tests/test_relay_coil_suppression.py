"""Review relay coils with no visible direct suppression diode."""

import pytest

from kicad_tooling.hwrepo.component_relay_suppression import (
    relay_coil_candidates,
    relay_coils_without_direct_diode,
)
from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from tests.design_lint_fixtures.relay_coil import relay_coil_netlist

RULE_ID = "component.relay_coil_without_direct_diode"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_missing_direct_diode_requests_review():
    observed = relay_coil_netlist()
    (source,) = relay_coils_without_direct_diode(observed)
    assert source.coil_pins == ("K1.A1", "K1.A2")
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


def test_direct_diode_is_quiet():
    assert relay_coils_without_direct_diode(relay_coil_netlist(diode=True)) == ()


@pytest.mark.parametrize("pin", ("D1.1", "D1.2"))
def test_explicit_open_diode_cannot_clear_coil_review(pin):
    observed = relay_coil_netlist(diode=True)
    contradictory = observed.model_copy(update={"unconnected_nets": {"open": (pin,)}})
    assert len(relay_coils_without_direct_diode(contradictory)) == 1


@pytest.mark.parametrize("pin", ("K1.A1", "K1.A2"))
def test_explicit_open_coil_cannot_establish_two_net_coil(pin):
    observed = relay_coil_netlist().model_copy(update={"unconnected_nets": {"open": (pin,)}})
    assert relay_coils_without_direct_diode(observed) == ()


def test_unfitted_and_ambiguous_diodes_do_not_clear_review():
    observed = relay_coil_netlist(diode=True)
    for change in (
        {"dnp_components": ("D1",)},
        {"nets": {**observed.nets, "OTHER": ("D1.1",)}},
        {"component_symbols": {**observed.component_symbols, "D1": "Device:D_TVS"}},
    ):
        assert len(relay_coils_without_direct_diode(observed.model_copy(update=change))) == 1


def test_incomplete_or_shortened_coil_is_not_classified():
    observed = relay_coil_netlist()
    for change in (
        {"dnp_components": ("K1",)},
        {"component_symbols": {"K1": "Relay:Relay_SPDT_Latching_1coil"}},
        {"nets": {"COMMON": ("K1.A1", "K1.A2")}},
        {"component_pin_numbers": {"K1": ("A1", "A2")}},
    ):
        assert relay_coils_without_direct_diode(observed.model_copy(update=change)) == ()


def test_reordering_and_diode_direction_do_not_change_review():
    observed = relay_coil_netlist(diode=True)
    changed = observed.model_copy(
        update={
            "nets": {
                key: tuple(reversed(value)) for key, value in reversed(tuple(observed.nets.items()))
            },
            "pin_functions": {"D1.1": "A", "D1.2": "K"},
        }
    )
    assert relay_coils_without_direct_diode(changed) == ()


def test_candidate_rejects_changed_evidence():
    from dataclasses import replace

    (candidate,) = relay_coil_candidates(relay_coil_netlist())
    with pytest.raises(ValueError, match="fields must match"):
        replace(candidate, evidence={"coil_nets": ("OTHER",)})


@pytest.mark.parametrize("pin", ("D1.1", "D1.2"))
def test_no_connect_diode_cannot_clear_suppression_review(pin: str) -> None:
    observed = relay_coil_netlist(diode=True)
    observed = observed.model_copy(update={"pin_electrical_types": {pin: "no_connect"}})
    assert relay_coils_without_direct_diode(observed)


def test_case_variant_dnp_relay_cannot_establish_coil_review() -> None:
    observed = relay_coil_netlist().model_copy(update={"dnp_components": ("k1",)})
    assert not relay_coils_without_direct_diode(observed)


def test_ambiguous_relay_symbol_cannot_establish_coil_review() -> None:
    observed = relay_coil_netlist()
    observed = observed.model_copy(
        update={"component_symbols": {**observed.component_symbols, "k1": "Relay:Other"}}
    )
    assert not relay_coils_without_direct_diode(observed)
