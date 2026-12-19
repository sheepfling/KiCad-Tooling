"""Synthetic assigned power-input nets without a fitted physical peer."""

from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.component_power_singleton import (
    power_input_singleton_candidates,
    power_input_singletons,
)
from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from tests.design_lint_fixtures.power_singleton import power_singleton_netlist

RULE_ID = "component.power_input_without_physical_peer"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_assigned_power_input_without_physical_peer_is_reviewed():
    observed = power_singleton_netlist(("PWR1.1",))
    candidates = power_input_singleton_candidates(observed)
    assert len(candidates) == 1
    assert candidates[0].evidence == {
        "pin": ("U1.1",),
        "net": ("RAIL",),
        "nonphysical_peers": ("PWR1.1",),
    }
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic",
        observed=observed,
        netlist_sha256="a" * 64,
    )
    report = evaluate("synthetic", coach, DesignLintPolicy())
    assert any(f.rule_id == RULE_ID and f.mode == "review" for f in report.findings)


def test_fitted_peer_clears_review():
    assert power_input_singletons(power_singleton_netlist(("R1.1",))) == ()


def test_explicit_open_input_or_peer_cannot_establish_physical_connectivity():
    observed = power_singleton_netlist(("R1.1",))
    for pin in ("U1.1", "R1.1"):
        contradictory = observed.model_copy(update={"unconnected_nets": {"open": (pin,)}})
        assert power_input_singletons(contradictory) == ()


def test_dnp_unknown_and_ambiguous_peers():
    observed = power_singleton_netlist(("R1.1",))
    dnp = observed.model_copy(update={"dnp_components": ("R1",)})
    assert len(power_input_singletons(dnp)) == 1
    unknown = observed.model_copy(update={"component_symbols": {"U1": "Synthetic:Device"}})
    assert power_input_singletons(unknown) == ()
    ambiguous = observed.model_copy(update={"nets": {**observed.nets, "OTHER": ("R1.1",)}})
    assert power_input_singletons(ambiguous) == ()


def test_renaming_and_order_do_not_change_detection():
    observed = power_singleton_netlist(("PWR1.1",))
    changed = observed.model_copy(update={"nets": {"OTHER": ("PWR1.1", "U1.1")}})
    first = power_input_singletons(observed)[0]
    second = power_input_singletons(changed)[0]
    assert replace(first, net="OTHER") == second


def test_candidate_rejects_modified_projection():
    candidate = power_input_singleton_candidates(power_singleton_netlist())[0]
    with pytest.raises(ValueError, match="fields must match"):
        replace(candidate, evidence={"pin": ("U2.1",)})


def test_unassigned_and_connector_inputs_are_excluded():
    observed = power_singleton_netlist()
    assert power_input_singletons(observed.model_copy(update={"nets": {}})) == ()
    assert power_input_singletons(observed, ("U1",)) == ()


@pytest.mark.parametrize("pin", ("U1.1", "R1.1"))
def test_no_connect_metadata_cannot_establish_singleton_or_physical_peer(pin):
    observed = power_singleton_netlist(("R1.1",))
    altered = observed.model_copy(
        update={"pin_electrical_types": {**observed.pin_electrical_types, pin: "no_connect"}}
    )
    assert power_input_singletons(altered) == ()


def test_noninventoried_peer_is_uncertain():
    observed = power_singleton_netlist(("R1.1",))
    altered = observed.model_copy(update={"component_pin_numbers": {"U1": ("1",), "R1": ("2",)}})
    assert power_input_singletons(altered) == ()


def test_unreliable_source_does_not_generate_review():
    observed = power_singleton_netlist(("PWR1.1",))
    altered = observed.model_copy(update={"nets": {**observed.nets, "OTHER": ("U1.1",)}})
    assert power_input_singletons(altered) == ()
