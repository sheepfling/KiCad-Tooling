"""Project-authored board-only NPTH edge-rule coverage checks."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.models import (
    NetlistContract,
    ProjectConfig,
    ProjectKind,
)
from kicad_tooling.hwrepo.pcb_drc_rule_parser import native_constraints
from kicad_tooling.hwrepo.pcb_required_board_only_hole_edge_clearance import (
    RULE_ID,
    required_board_only_hole_edge_clearance_candidates,
    required_board_only_hole_edge_clearance_issue,
)
from kicad_tooling.hwrepo.pcb_required_board_only_reference_checks import (
    required_board_only_reference_map_sha256,
)
from kicad_tooling.hwrepo.pcb_required_board_only_reference_models import (
    PcbRequiredBoardOnlyHoleGeometry,
    PcbRequiredBoardOnlyReference,
    PcbRequiredBoardOnlyReferenceMap,
)
from tests.design_lint_fixtures.pcb_component_inventory import coach

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def requirement(
    reference: str = "H1",
    *,
    rule_name: str = "mount-hole-edge-minimum",
    minimum_nm: int = 1_000_000,
) -> PcbRequiredBoardOnlyReference:
    return PcbRequiredBoardOnlyReference(
        reference=reference,
        footprint="Synthetic:Mount_Hole",
        basis="Synthetic mechanical drawing specifies the NPTH edge gap",
        holes=(
            PcbRequiredBoardOnlyHoleGeometry(
                id="mount-hole",
                center_nm=(2_100_000, 25_000_000),
                drill_diameter_nm=3_200_000,
            ),
        ),
        npth_board_edge_clearance_rule_name=rule_name,
        npth_board_edge_clearance_minimum_nm=minimum_nm,
    )


def requirement_map(*entries: PcbRequiredBoardOnlyReference) -> PcbRequiredBoardOnlyReferenceMap:
    return PcbRequiredBoardOnlyReferenceMap(
        schema_version="4",
        basis="Reviewed synthetic hole drawing",
        requirements=entries or (requirement(),),
    )


def rule(
    reference: str = "H1",
    *,
    name: str = "mount-hole-edge-minimum",
    minimum: str = "1mm",
    severity: str | None = None,
    condition: str | None = None,
    constraint: str = "physical_hole_clearance",
) -> str:
    severity_clause = "" if severity is None else f"(severity {severity})"
    condition_text = condition or f"A.Reference == '{reference}' && B.Layer == 'Edge.Cuts'"
    return (
        "(version 1)\n"
        f'(rule "{name}"\n'
        f"  {severity_clause}\n"
        f"  (constraint {constraint} (min {minimum}))\n"
        f'  (condition "{condition_text}"))'
    )


def test_exact_reference_and_edge_condition_cover_authored_minimum() -> None:
    (entry,) = native_constraints(rule())

    assert (
        required_board_only_hole_edge_clearance_issue(
            requirement(), (entry,), kicad_version="10.0.5"
        )
        is None
    )


@pytest.mark.parametrize(
    ("source", "version", "expected"),
    (
        ("", "10.0.5", "The named native NPTH board-edge DRC rule is missing."),
        (rule(constraint="physical_clearance"), "10.0.5", "no physical_hole_clearance"),
        (rule(minimum="0.9mm"), "10.0.5", "bound differs from the project minimum"),
        (rule(severity="ignore"), "10.0.5", "explicitly ignores"),
        (rule(severity="warning"), "10.0.5", "not a blocking error"),
        (
            rule(condition="A.Reference == 'H2' && B.Layer == 'Edge.Cuts'"),
            "10.0.5",
            "exact reference",
        ),
        (rule(condition="A.Reference == 'H1'"), "10.0.5", "exact reference"),
        (rule(), "10.0.0", "validated only on KiCad 10.0.5"),
    ),
)
def test_wrong_or_unsupported_native_rule_is_not_coverage(
    source: str, version: str, expected: str
) -> None:
    issue = required_board_only_hole_edge_clearance_issue(
        requirement(), native_constraints(source), kicad_version=version
    )

    assert issue is not None
    assert expected in issue


def test_later_unknown_hole_clearance_rule_makes_coverage_ambiguous() -> None:
    later = rule(name="later-hole-rule", condition="A.Type == 'pad'", minimum="0.5mm")
    source = rule().split("\n", 1)[1] + "\n" + later.split("\n", 1)[1]

    issue = required_board_only_hole_edge_clearance_issue(
        requirement(), native_constraints(f"(version 1)\n{source}"), kicad_version="10.0.5"
    )

    assert issue == "Later physical_hole_clearance rules may override this scope: later-hole-rule."


def test_project_level_hole_clearance_exclusion_is_not_coverage() -> None:
    issue = required_board_only_hole_edge_clearance_issue(
        requirement(),
        native_constraints(rule()),
        kicad_version="10.0.5",
        ignored_checks=frozenset({"hole_clearance"}),
    )

    assert issue == "The native DRC project settings ignore hole_clearance violations."


def test_later_exact_rule_for_a_different_reference_is_disjoint() -> None:
    other = requirement("H2", rule_name="other-hole-edge-minimum")
    source = (
        rule().split("\n", 1)[1]
        + "\n"
        + rule("H2", name="other-hole-edge-minimum").split("\n", 1)[1]
    )

    assert (
        required_board_only_hole_edge_clearance_issue(
            requirement(),
            native_constraints(f"(version 1)\n{source}"),
            kicad_version="10.0.5",
            disjoint_requirement_conditions=frozenset(
                {f"A.Reference == '{other.reference}' && B.Layer == 'Edge.Cuts'"}
            ),
        )
        is None
    )


def test_map_schema_four_requires_complete_edge_rule_and_geometry() -> None:
    entry = requirement()
    slot = PcbRequiredBoardOnlyReference(
        reference="H2",
        footprint="Synthetic:Mount_Hole",
        basis="The second reference uses an authored slot",
        holes=(
            PcbRequiredBoardOnlyHoleGeometry(
                id="mount-slot",
                shape="obround",
                centerline_endpoints_nm=((10_000_000, 20_000_000), (12_000_000, 20_000_000)),
                drill_width_nm=2_000_000,
            ),
        ),
        npth_board_edge_clearance_rule_name="mount-slot-edge-minimum",
        npth_board_edge_clearance_minimum_nm=1_500_000,
    )

    assert requirement_map(entry, slot).schema_version == "4"
    with pytest.raises(ValueError, match="schema version 4"):
        PcbRequiredBoardOnlyReferenceMap(
            schema_version="3",
            basis="old map",
            requirements=(entry,),
        )
    with pytest.raises(ValueError, match="both a native rule name and minimum"):
        PcbRequiredBoardOnlyReference(
            reference="H1",
            footprint="Synthetic:Mount_Hole",
            basis="incomplete requirement",
            holes=entry.holes,
            npth_board_edge_clearance_minimum_nm=1_000_000,
        )


def test_clearance_map_digest_ignores_requirement_order_but_binds_minimum() -> None:
    h1 = requirement("H1", rule_name="h1-edge-minimum")
    h2 = requirement("H2", rule_name="h2-edge-minimum", minimum_nm=2_000_000)
    ordered = requirement_map(h1, h2)
    reversed_map = requirement_map(h2, h1)
    changed = requirement_map(
        h1,
        h2.model_copy(update={"npth_board_edge_clearance_minimum_nm": 3_000_000}),
    )

    assert required_board_only_reference_map_sha256(ordered) == (
        required_board_only_reference_map_sha256(reversed_map)
    )
    assert required_board_only_reference_map_sha256(ordered) != (
        required_board_only_reference_map_sha256(changed)
    )


def test_candidate_is_source_bound_and_defaults_to_block_for_authored_map(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import kicad_tooling.hwrepo.pcb_required_board_only_hole_edge_clearance as owner

    evidence = SimpleNamespace(
        rules_source="",
        rules_path="projects/synthetic/board.kicad_dru",
        rules_sha256="a" * 64,
        board_path="projects/synthetic/board.kicad_pcb",
        board_sha256="b" * 64,
        native_drc_path="build/native/drc.json",
        native_drc_sha256="c" * 64,
        native_summary_path="build/native/summary.json",
        native_summary_sha256="d" * 64,
        ignored_checks=frozenset(),
    )
    monkeypatch.setattr(owner, "source_bound_drc_evidence", lambda *args: evidence)
    monkeypatch.setattr(owner, "verify_source_bound_drc_unchanged", lambda *args: None)
    config = cast(ProjectConfig, SimpleNamespace(kind=ProjectKind.PCB, kicad_version="10.0.5"))
    requirements = requirement_map()
    policy = DesignLintPolicy(pcb_required_board_only_reference_map=requirements)

    candidates = required_board_only_hole_edge_clearance_candidates(
        tmp_path, config, policy, {}, tmp_path / "build/native"
    )

    assert len(candidates) == 1
    candidate = candidates[0]
    assert candidate.rule_id == RULE_ID
    assert candidate.evidence["drc_rules_sha256"] == ("a" * 64,)
    assert candidate.evidence["expected_condition"] == (
        "A.Reference == 'H1' && B.Layer == 'Edge.Cuts'",
    )
    report = evaluate(
        coach(NetlistContract(components={}, nets={})).project_id,
        coach(NetlistContract(components={}, nets={})),
        policy,
        pcb_dru_rule_candidates=candidates,
    )
    finding = next(item for item in report.findings if item.rule_id == RULE_ID)
    assert finding.mode == "block"
    assert finding.disposition == "OPEN"


def test_review_and_off_overrides_are_per_project(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import kicad_tooling.hwrepo.pcb_required_board_only_hole_edge_clearance as owner

    evidence = SimpleNamespace(
        rules_source="",
        rules_path="projects/synthetic/board.kicad_dru",
        rules_sha256="a" * 64,
        board_path="projects/synthetic/board.kicad_pcb",
        board_sha256="b" * 64,
        native_drc_path="build/native/drc.json",
        native_drc_sha256="c" * 64,
        native_summary_path="build/native/summary.json",
        native_summary_sha256="d" * 64,
        ignored_checks=frozenset(),
    )
    monkeypatch.setattr(owner, "source_bound_drc_evidence", lambda *args: evidence)
    monkeypatch.setattr(owner, "verify_source_bound_drc_unchanged", lambda *args: None)
    config = cast(ProjectConfig, SimpleNamespace(kind=ProjectKind.PCB, kicad_version="10.0.5"))
    base = {"pcb_required_board_only_reference_map": requirement_map()}
    review = DesignLintPolicy(
        rules=(DesignLintRuleOverride(rule_id=RULE_ID, mode="review", reason="review it"),),
        **base,
    )
    candidates = required_board_only_hole_edge_clearance_candidates(
        tmp_path, config, review, {}, tmp_path / "build/native"
    )
    report = evaluate(
        "synthetic",
        coach(NetlistContract(components={}, nets={})),
        review,
        pcb_dru_rule_candidates=candidates,
    )
    assert next(item for item in report.findings if item.rule_id == RULE_ID).mode == "review"

    off = DesignLintPolicy(
        rules=(DesignLintRuleOverride(rule_id=RULE_ID, mode="off", reason="not applicable"),),
        **base,
    )
    assert (
        required_board_only_hole_edge_clearance_candidates(
            tmp_path, config, off, {}, tmp_path / "build/native"
        )
        == ()
    )


def test_explicit_rule_without_a_map_blocks_but_default_is_unrequested(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import kicad_tooling.hwrepo.pcb_required_board_only_hole_edge_clearance as owner

    evidence = SimpleNamespace(
        rules_source="",
        rules_path="projects/synthetic/board.kicad_dru",
        rules_sha256="a" * 64,
        board_path="projects/synthetic/board.kicad_pcb",
        board_sha256="b" * 64,
        native_drc_path="build/native/drc.json",
        native_drc_sha256="c" * 64,
        native_summary_path="build/native/summary.json",
        native_summary_sha256="d" * 64,
        ignored_checks=frozenset(),
    )
    monkeypatch.setattr(owner, "source_bound_drc_evidence", lambda *args: evidence)
    monkeypatch.setattr(owner, "verify_source_bound_drc_unchanged", lambda *args: None)
    config = cast(ProjectConfig, SimpleNamespace(kind=ProjectKind.PCB, kicad_version="10.0.5"))

    assert (
        required_board_only_hole_edge_clearance_candidates(
            tmp_path, config, DesignLintPolicy(), {}, tmp_path / "build/native"
        )
        == ()
    )
    enabled = DesignLintPolicy(
        rules=(DesignLintRuleOverride(rule_id=RULE_ID, mode="block", reason="require coverage"),)
    )
    (candidate,) = required_board_only_hole_edge_clearance_candidates(
        tmp_path, config, enabled, {}, tmp_path / "build/native"
    )
    assert candidate.evidence["map_status"] == ("missing",)
    report = evaluate(
        "synthetic",
        coach(NetlistContract(components={}, nets={})),
        enabled,
        pcb_dru_rule_candidates=(candidate,),
    )
    assert next(item for item in report.findings if item.rule_id == RULE_ID).mode == "block"
