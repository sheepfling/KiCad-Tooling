"""Review direct optocoupler side joins without assuming isolation intent."""

from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.component_optocoupler_isolation import (
    optocoupler_join_candidates,
    optocoupler_side_joins,
)
from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from tests.design_lint_fixtures.optocoupler_join import optocoupler_netlist

RULE_ID = "component.optocoupler_sides_share_net"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_joined_sides_request_review():
    observed = optocoupler_netlist()
    (source,) = optocoupler_side_joins(observed)
    assert source.led_pins == ("U1.2",)
    assert source.transistor_pins == ("U1.3",)
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic",
        observed=observed,
        netlist_sha256="a" * 64,
    )
    report = evaluate("synthetic", coach, DesignLintPolicy())
    assert any(f.rule_id == RULE_ID and f.mode == "review" for f in report.findings)


def test_separate_sides_are_quiet():
    assert optocoupler_side_joins(optocoupler_netlist(joined=False)) == ()


@pytest.mark.parametrize("pin", ("U1.2", "U1.3"))
def test_explicit_open_side_cannot_establish_a_join(pin):
    observed = optocoupler_netlist().model_copy(update={"unconnected_nets": {"open": (pin,)}})
    assert optocoupler_side_joins(observed) == ()


def test_unsupported_dnp_and_ambiguous_assignments_are_quiet():
    observed = optocoupler_netlist()
    for change in (
        {"component_symbols": {"U1": "Isolator:PC827"}},
        {"dnp_components": ("U1",)},
        {"component_pin_numbers": {"U1": ("1", "2", "3")}},
        {"nets": {**observed.nets, "OTHER": ("U1.3",)}},
    ):
        assert optocoupler_side_joins(observed.model_copy(update=change)) == ()


def test_net_and_pin_order_do_not_change_join():
    observed = optocoupler_netlist()
    (source,) = optocoupler_side_joins(observed)
    nets = {
        ("RENAMED" if key == "COMMON" else key): tuple(reversed(pins))
        for key, pins in reversed(tuple(observed.nets.items()))
    }
    changed = observed.model_copy(
        update={"nets": nets, "component_pin_numbers": {"U1": tuple("4321")}}
    )
    assert optocoupler_side_joins(changed) == (replace(source, net="RENAMED"),)


def test_candidate_rejects_changed_evidence():
    (candidate,) = optocoupler_join_candidates(optocoupler_netlist())
    with pytest.raises(ValueError, match="fields must match"):
        replace(candidate, evidence={"net": ("OTHER",)})
