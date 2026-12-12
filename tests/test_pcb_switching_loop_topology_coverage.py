"""Coverage prompts for omitted switching-loop edge-role maps."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_pcb_switching_loop_topology_candidates import (
    switching_loop_route_map_candidates,
)
from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintReport,
    DesignLintRuleOverride,
    PcbConnectivitySnapshot,
    PcbSwitchingLoopMap,
)
from tests.design_lint_fixtures.pcb_switching_loop import (
    coach,
    coverage,
    mapping,
    requirement,
    routed_mapping,
    routed_snapshot,
    snapshot,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]

RULE_ID = "pcb.switching_loop_route_map_missing"


def _report(
    specification: PcbSwitchingLoopMap,
    observed: PcbConnectivitySnapshot,
    *,
    rules: tuple[DesignLintRuleOverride, ...] = (),
    ignores: tuple[DesignLintIgnore, ...] = (),
) -> DesignLintReport:
    policy = DesignLintPolicy(
        pcb_switching_loop_map=specification,
        rules=rules,
        ignores=ignores,
    )
    return evaluate(
        "synthetic-loop",
        coach(),
        policy,
        pcb_switching_loop_coverage=coverage(specification, observed),
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_complete_pad_proxy_without_route_edges_emits_topology_coverage_review() -> None:
    specification = mapping(requirement(maximum_area_um2=150_000))
    geometry = coverage(specification, snapshot())

    assert geometry.status == "COMPLETE"
    assert geometry.entries[0].route_status == "NOT_REQUESTED"

    report = _report(specification, snapshot())
    findings = [item for item in report.findings if item.rule_id == RULE_ID]

    assert report.status == "REVIEW"
    assert len(findings) == 1
    finding = findings[0]
    assert finding.subject.startswith("synthetic-input-loop: ordered pads U1.1, C1.1")
    assert finding.evidence["route_topology_status"] == ("NOT_MAPPED",)
    assert finding.evidence["route_edge_count"] == ("0",)
    assert finding.evidence["loop_pad_order"] == ("U1.1", "C1.1", "C1.2", "U1.2")
    assert "not inferred" in finding.message


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_authored_edge_roles_and_absent_map_are_valid_controls() -> None:
    mapped = routed_mapping()
    mapped_report = _report(mapped, routed_snapshot())
    absent_report = evaluate("synthetic-loop", coach(), DesignLintPolicy())

    assert RULE_ID not in {item.rule_id for item in mapped_report.findings}
    assert switching_loop_route_map_candidates(None) == ()
    assert RULE_ID not in {item.rule_id for item in absent_report.findings}


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_missing_route_map_obeys_review_block_off_and_exact_ignore() -> None:
    specification = mapping()
    baseline = _report(specification, snapshot())
    finding = next(item for item in baseline.findings if item.rule_id == RULE_ID)
    blocked = _report(
        specification,
        snapshot(),
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="block",
                reason="Synthetic release profile requires routed topology coverage",
            ),
        ),
    )
    disabled = _report(
        specification,
        snapshot(),
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="off",
                reason="Synthetic project accepts pad-center-only review",
            ),
        ),
    )
    ignored = _report(
        specification,
        snapshot(),
        ignores=(
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=finding.fingerprint,
                reason="Synthetic review accepts this explicitly scoped proxy",
            ),
        ),
    )

    assert baseline.status == "REVIEW"
    assert blocked.status == "FAIL"
    assert disabled.status == "PASS"
    assert ignored.status == "PASS"
    assert any(item.disposition == "IGNORED" for item in ignored.findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_route_coverage_prompt_is_independent_of_geometry_rule_mode() -> None:
    specification = mapping()
    report = evaluate(
        "synthetic-loop",
        coach(),
        DesignLintPolicy(
            pcb_switching_loop_map=specification,
            rules=(
                DesignLintRuleOverride(
                    rule_id="pcb.switching_loop_geometry",
                    mode="off",
                    reason="Synthetic project accepts the pad-center result without geometry review",
                ),
            ),
        ),
    )

    assert report.pcb_switching_loop.status == "DISABLED"
    assert report.status == "REVIEW"
    assert any(item.rule_id == RULE_ID for item in report.findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unrelated_loop_map_addition_does_not_change_missing_scope_fingerprint() -> None:
    first_requirement = requirement()
    first_map = mapping(first_requirement)
    extended_requirement = requirement().model_copy(update={"id": "other-loop"})
    extended_map = first_map.model_copy(
        update={"requirements": (*first_map.requirements, extended_requirement)}
    )

    first = switching_loop_route_map_candidates(first_map)[0]
    extended = switching_loop_route_map_candidates(extended_map)[0]

    assert (first.subject, first.evidence) == (extended.subject, extended.evidence)
