"""Review same-net native power input/output pairs."""

from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.component_power_input_output import (
    power_input_output_candidates,
    power_input_output_nets,
)
from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from tests.design_lint_fixtures.power_input_output import power_input_output_netlist

RULE_ID = "component.power_input_output_same_net"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_shared_input_output_requests_review():
    observed = power_input_output_netlist()
    groups = power_input_output_nets(observed)
    assert len(groups) == 1
    assert groups[0].inputs == ("U1.1",)
    assert groups[0].outputs == ("U1.2",)
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic",
        observed=observed,
        netlist_sha256="a" * 64,
    )
    report = evaluate("synthetic", coach, DesignLintPolicy())
    assert any(f.rule_id == RULE_ID and f.mode == "review" for f in report.findings)


def test_separate_nets_are_quiet():
    assert power_input_output_nets(power_input_output_netlist(shared=False)) == ()


@pytest.mark.parametrize("pin", ("U1.1", "U1.2"))
def test_explicitly_open_role_cannot_establish_shared_power_net(pin):
    observed = power_input_output_netlist().model_copy(
        update={"unconnected_nets": {"open": (pin,)}}
    )
    assert power_input_output_nets(observed) == ()


def test_dnp_ambiguous_and_generic_functions_are_quiet():
    observed = power_input_output_netlist()
    assert power_input_output_nets(observed.model_copy(update={"dnp_components": ("U1",)})) == ()
    assert power_input_output_nets(observed, ("U1",)) == ()
    assert (
        power_input_output_nets(
            observed.model_copy(update={"nets": {**observed.nets, "OTHER": ("U1.2",)}})
        )
        == ()
    )
    assert (
        power_input_output_nets(
            observed.model_copy(update={"pin_functions": {"U1.1": "Pin_1", "U1.2": "Pin_2"}})
        )
        == ()
    )


def test_renamed_net_and_pin_order_are_stable():
    observed = power_input_output_netlist()
    renamed = observed.model_copy(update={"nets": {"OTHER": ("U1.2", "U1.1")}})
    assert (
        replace(power_input_output_nets(observed)[0], net="OTHER")
        == power_input_output_nets(renamed)[0]
    )


def test_candidate_rejects_changed_projection():
    candidate = power_input_output_candidates(power_input_output_netlist())[0]
    with pytest.raises(ValueError, match="fields must match"):
        replace(candidate, evidence={"net": ("OTHER",)})
