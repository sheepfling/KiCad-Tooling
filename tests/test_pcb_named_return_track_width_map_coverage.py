"""Review exact named return nets missing PCB width-map coverage."""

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
from kicad_tooling.hwrepo.pcb_named_return_track_width_coverage import (
    RULE_ID,
    named_return_net_track_width_map_candidates,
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
    return named_return_net_track_width_map_candidates(
        observed or passive_supply_netlist(), project_kind, track_width_map, netlist_sha256
    )


def _report(policy: DesignLintPolicy, candidates):
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-named-return-width-map",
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


def test_exact_return_labels_prompt_without_pin_role_assumptions() -> None:
    observed = passive_supply_netlist(
        {
            "GND": ("J1.1",),
            "AGND": ("J1.2",),
            "PGND": ("J1.3",),
            "0V": ("J1.4",),
            "RTN": ("J1.5",),
            "/Power/GND": ("J1.6",),
            "VSS": ("J1.7",),
        }
    )

    candidates = _candidates(observed=observed)

    assert {item.evidence["net"][0] for item in candidates} == {
        "GND",
        "AGND",
        "PGND",
        "0V",
        "RTN",
        "/Power/GND",
        "VSS",
    }
    assert all(item.evidence["netlist_sha256"] == ("a" * 64,) for item in candidates)
    assert all(item.evidence["track_width_map_sha256"] == ("absent",) for item in candidates)
    assert all("does not establish shared-ground intent" in item.message for item in candidates)


def test_exact_and_board_wide_maps_cover_return_candidates() -> None:
    observed = passive_supply_netlist(
        {"GND": ("J1.1",), "/Power/AGND": ("J1.2",), "RTN": ("J1.3",)}
    )

    (unmapped_rtn,) = _candidates(
        observed=observed,
        track_width_map=power_track_width_map("gnd", "/Power/AGND"),
    )
    assert unmapped_rtn.evidence["net"] == ("RTN",)

    assert (
        _candidates(
            observed=observed, track_width_map=power_track_width_map("GND", "RTN", "/Power/AGND")
        )
        == ()
    )
    assert _candidates(observed=observed, track_width_map=power_track_width_map("*")) == ()


def test_non_return_and_ambiguous_names_stay_quiet() -> None:
    observed = passive_supply_netlist(
        {
            "COM": ("J1.1",),
            "GND_SENSE": ("J1.2",),
            "USB_RETURN_SENSE": ("J1.3",),
            "+5V": ("J1.4",),
            "V-": ("J1.5",),
            "GND": ("J1.6",),
            "gnd": ("J1.7",),
            "RTN_EMPTY": (),
        }
    )

    candidates = _candidates(observed=observed)
    assert {item.evidence["net"][0] for item in candidates} == {
        "GND_SENSE",
        "USB_RETURN_SENSE",
    }
    assert _candidates(observed=passive_supply_netlist({"SDA": ("J1.1",)})) == ()


def test_unbound_and_non_pcb_sources_stay_quiet() -> None:
    observed = passive_supply_netlist({"GND": ("J1.1",)})

    assert _candidates(observed=observed, project_kind=ProjectKind.SCHEMATIC) == ()
    assert _candidates(observed=observed, project_kind=ProjectKind.SYSTEM_WIRING) == ()
    assert _candidates(observed=observed, project_kind=ProjectKind.PCB_ONLY) != ()
    assert _candidates(observed=observed, netlist_sha256=None) == ()


def test_candidate_order_and_fingerprint_are_stable_under_net_order_changes() -> None:
    observed = passive_supply_netlist(
        {"RTN": ("J1.2",), "GND": ("J1.1",), "/Power/AGND": ("J1.3",)}
    )
    reordered = passive_supply_netlist(dict(reversed(tuple(observed.nets.items()))))

    original_candidates = _candidates(observed=observed)
    reordered_candidates = _candidates(observed=reordered)

    assert original_candidates == reordered_candidates
    assert tuple(map(fingerprint, original_candidates)) == tuple(
        map(fingerprint, reordered_candidates)
    )


def test_rule_is_default_off_and_supports_review_block_and_exact_ignore() -> None:
    candidate = _candidates(observed=passive_supply_netlist({"GND": ("J1.1",)}))[0]
    default = _report(DesignLintPolicy(), (candidate,))
    reviewed = _report(
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID, mode="review", reason="Review return width scope"
                ),
            )
        ),
        (candidate,),
    )
    blocked = _report(
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID, mode="block", reason="Gate return width scope"
                ),
            )
        ),
        (candidate,),
    )
    ignored = _report(
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID, mode="review", reason="Review return width scope"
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
