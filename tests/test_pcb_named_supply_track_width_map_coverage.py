"""Review exact named supply nets missing PCB width-map coverage."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint import fingerprint
from kicad_tooling.hwrepo.design_lint_component_coverage import ComponentMapCoverageInputs
from kicad_tooling.hwrepo.design_lint_evaluation_types import DesignLintEvaluationRequest
from kicad_tooling.hwrepo.design_lint_evaluator import evaluate_request
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore, DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.pcb_named_supply_track_width_coverage import (
    RULE_ID,
    named_supply_net_track_width_map_candidates,
)
from kicad_tooling.hwrepo.pcb_power_pin_track_width_coverage import (
    power_pin_net_track_width_map_candidates,
)
from kicad_tooling.hwrepo.pcb_track_width_models import PcbTrackWidthMap
from kicad_tooling.hwrepo.project_models import ProjectKind
from tests.design_lint_fixtures.pcb_named_supply_width import passive_supply_netlist
from tests.design_lint_fixtures.pcb_power_pin_track_width import power_track_width_map

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def _candidates(
    *,
    observed: NetlistContract | None = None,
    project_kind: ProjectKind | None = ProjectKind.PCB,
    track_width_map: PcbTrackWidthMap | None = None,
    netlist_sha256: str | None = "a" * 64,
):
    return named_supply_net_track_width_map_candidates(
        observed or passive_supply_netlist(), project_kind, track_width_map, netlist_sha256
    )


def _report(policy: DesignLintPolicy, candidates):
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-named-supply-width-map",
        project_kind=ProjectKind.PCB,
        netlist_sha256="a" * 64,
        observed=passive_supply_netlist(),
    )
    return evaluate_request(
        DesignLintEvaluationRequest(
            project_id=coach.project_id,
            coach=coach,
            policy=policy,
            component_map_coverage=ComponentMapCoverageInputs(),
            pcb_source_candidates=tuple(candidates),
        )
    )


def test_exact_supply_labels_prompt_without_power_pin_types() -> None:
    observed = passive_supply_netlist()
    assert set(observed.pin_electrical_types.values()) == {"passive"}

    candidates = _candidates(observed=observed)

    assert tuple(item.evidence["net"] for item in candidates) == (
        ("+5V",),
        ("/Power/VMOT",),
        ("V-",),
    )
    assert candidates[0].evidence["assigned_pins"] == ("J1.1",)
    assert candidates[0].evidence["netlist_sha256"] == ("a" * 64,)
    assert candidates[0].evidence["track_width_map_sha256"] == ("absent",)
    assert all("does not establish voltage" in item.message for item in candidates)
    assert power_pin_net_track_width_map_candidates(observed, ProjectKind.PCB, None, "a" * 64) == ()


def test_exact_and_board_wide_maps_cover_named_supply_candidates() -> None:
    (unmapped_vm,) = _candidates(track_width_map=power_track_width_map("+5V", "V-"))
    assert unmapped_vm.evidence["net"] == ("/Power/VMOT",)

    assert _candidates(track_width_map=power_track_width_map("+5V", "/Power/VMOT", "V-")) == ()
    assert _candidates(track_width_map=power_track_width_map("*")) == ()


@pytest.mark.parametrize(
    "net_name",
    (
        "GND",
        "COM",
        "5V_REF",
        "VMOT_EN",
        "VMOT_SENSE",
        "VBUS_SENSE",
        "SDA",
        "-5V_REF",
    ),
)
def test_return_signal_qualified_and_negative_reference_names_stay_quiet(
    net_name: str,
) -> None:
    assert _candidates(observed=passive_supply_netlist({net_name: ("J1.1",)})) == ()


def test_ambiguous_casefold_name_and_empty_or_unbound_inputs_stay_quiet() -> None:
    ambiguous = passive_supply_netlist({"VBUS": ("J1.1",), "vbus": ("J1.2",)})
    assert _candidates(observed=ambiguous) == ()
    assert _candidates(observed=passive_supply_netlist({"VBUS": ()})) == ()
    assert _candidates(project_kind=ProjectKind.SCHEMATIC) == ()
    assert _candidates(project_kind=ProjectKind.SYSTEM_WIRING) == ()
    assert _candidates(netlist_sha256=None) == ()


def test_candidate_order_and_fingerprint_are_stable_under_net_order_changes() -> None:
    original = _candidates()
    reordered = _candidates(
        observed=passive_supply_netlist(
            dict(reversed(tuple(passive_supply_netlist().nets.items())))
        )
    )

    assert original == reordered
    assert tuple(map(fingerprint, original)) == tuple(map(fingerprint, reordered))


def test_rule_is_default_off_and_supports_review_block_and_exact_ignore() -> None:
    candidate = _candidates()[0]
    default = _report(DesignLintPolicy(), (candidate,))
    reviewed = _report(
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID, mode="review", reason="Review supply width scope"
                ),
            )
        ),
        (candidate,),
    )
    blocked = _report(
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID, mode="block", reason="Gate supply width scope"
                ),
            )
        ),
        (candidate,),
    )
    ignored = _report(
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID, mode="review", reason="Review supply width scope"
                ),
            ),
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=fingerprint(candidate),
                    reason="Synthetic exact-map exception",
                ),
            ),
        ),
        (candidate,),
    )

    (default_finding,) = tuple(item for item in default.findings if item.rule_id == RULE_ID)
    assert default_finding.mode == "off"
    assert default_finding.disposition == "RULE_OFF"
    (review_finding,) = tuple(item for item in reviewed.findings if item.rule_id == RULE_ID)
    assert review_finding.mode == "review"
    assert reviewed.status == "REVIEW"
    assert blocked.status == "FAIL"
    (ignored_finding,) = tuple(item for item in ignored.findings if item.rule_id == RULE_ID)
    assert ignored_finding.disposition == "IGNORED"
