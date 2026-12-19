"""Power-input-only net review and physical endpoint controls."""

from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.component_power_input_groups import (
    power_input_only_candidates,
    power_input_only_nets,
)
from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from tests.design_lint_fixtures.power_input_groups import power_input_group_netlist

RULE_ID = "component.power_inputs_without_source_peer"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_power_input_only_net_requests_review():
    observed = power_input_group_netlist()
    groups = power_input_only_nets(observed)
    assert len(groups) == 1
    assert groups[0].inputs == ("U1.1", "U2.1")
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic",
        observed=observed,
        netlist_sha256="a" * 64,
    )
    report = evaluate("synthetic", coach, DesignLintPolicy())
    assert any(f.rule_id == RULE_ID and f.mode == "review" for f in report.findings)


def test_fitted_source_or_passive_peer_is_quiet():
    observed = power_input_group_netlist("R1.1")
    assert power_input_only_nets(observed) == ()
    source = observed.model_copy(
        update={
            "component_symbols": {**observed.component_symbols, "R1": "Synthetic:Source"},
            "pin_electrical_types": {**observed.pin_electrical_types, "R1.1": "power_out"},
        }
    )
    assert power_input_only_nets(source) == ()


def test_explicit_open_input_cannot_establish_a_power_group():
    observed = power_input_group_netlist()
    contradictory = observed.model_copy(update={"unconnected_nets": {"open": ("U1.1",)}})
    assert power_input_only_nets(contradictory) == ()


def test_dnp_peer_does_not_clear_and_unknown_peer_suppresses():
    observed = power_input_group_netlist("R1.1")
    dnp = observed.model_copy(update={"dnp_components": ("R1",)})
    assert power_input_only_nets(dnp)[0].nonphysical_peers == ("R1.1",)
    unknown = observed.model_copy(
        update={"component_symbols": {"U1": "Synthetic:Device", "U2": "Synthetic:Device"}}
    )
    assert power_input_only_nets(unknown) == ()
    assert power_input_only_nets(observed, ("R1",)) == ()


def test_order_and_net_names_do_not_change_grouping():
    observed = power_input_group_netlist()
    changed = observed.model_copy(update={"nets": {"OTHER": ("U2.1", "U1.1")}})
    assert (
        replace(power_input_only_nets(observed)[0], net="OTHER")
        == power_input_only_nets(changed)[0]
    )


def test_candidate_rejects_changed_evidence():
    candidate = power_input_only_candidates(power_input_group_netlist())[0]
    with pytest.raises(ValueError, match="fields must match"):
        replace(candidate, evidence={"net": ("OTHER",)})


@pytest.mark.parametrize(
    "changes",
    [
        {"component_pin_numbers": {"U1": ("1",), "U2": ("2",)}},
        {"pin_functions": {"u1.1": "VCC"}},
        {"nets": {"RAIL": ("U1.1", "U2.1", "U1.1")}},
        {"nets": {"RAIL": ("U1.1", "U2.1"), "OTHER": ("U1.1",)}},
    ],
)
def test_input_group_requires_reliable_native_assignments(changes):
    source = power_input_group_netlist().model_copy(update=changes)
    assert power_input_only_nets(source) == ()
