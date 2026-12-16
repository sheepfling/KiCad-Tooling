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
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract

RULE_ID = "component.power_input_without_physical_peer"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def _observed(peers=()):
    refs = {"U1", *(pin.rpartition(".")[0] for pin in peers)}
    return NetlistContract(
        components={ref: ComponentContract(value="Synthetic", footprint="") for ref in refs},
        component_symbols={
            ref: "power:VCC" if ref.startswith("PWR") else "Synthetic:Device" for ref in refs
        },
        component_pin_numbers={ref: ("1",) for ref in refs},
        pin_electrical_types={"U1.1": "power_in"},
        nets={"RAIL": ("U1.1", *peers)},
    )


def test_assigned_power_input_without_physical_peer_is_reviewed():
    observed = _observed(("PWR1.1",))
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
    assert power_input_singletons(_observed(("R1.1",))) == ()


def test_dnp_unknown_and_ambiguous_peers():
    observed = _observed(("R1.1",))
    dnp = observed.model_copy(update={"dnp_components": ("R1",)})
    assert len(power_input_singletons(dnp)) == 1
    unknown = observed.model_copy(update={"component_symbols": {"U1": "Synthetic:Device"}})
    assert power_input_singletons(unknown) == ()
    ambiguous = observed.model_copy(update={"nets": {**observed.nets, "OTHER": ("R1.1",)}})
    assert power_input_singletons(ambiguous) == ()


def test_renaming_and_order_do_not_change_detection():
    observed = _observed(("PWR1.1",))
    changed = observed.model_copy(update={"nets": {"OTHER": ("PWR1.1", "U1.1")}})
    first = power_input_singletons(observed)[0]
    second = power_input_singletons(changed)[0]
    assert replace(first, net="OTHER") == second


def test_candidate_rejects_modified_projection():
    candidate = power_input_singleton_candidates(_observed())[0]
    with pytest.raises(ValueError, match="fields must match"):
        replace(candidate, evidence={"pin": ("U2.1",)})


def test_unassigned_and_connector_inputs_are_excluded():
    observed = _observed()
    assert power_input_singletons(observed.model_copy(update={"nets": {}})) == ()
    assert power_input_singletons(observed, ("U1",)) == ()
