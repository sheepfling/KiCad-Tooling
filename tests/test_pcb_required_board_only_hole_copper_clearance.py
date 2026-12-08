"""Project-authored board-only NPTH-to-copper DRC coverage checks."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.models import NetlistContract, ProjectConfig, ProjectKind
from kicad_tooling.hwrepo.pcb_drc_rule_parser import native_constraints
from kicad_tooling.hwrepo.pcb_required_board_only_hole_copper_clearance import (
    RULE_ID,
    required_board_only_hole_copper_clearance_candidates,
    required_board_only_hole_copper_clearance_issue,
)
from kicad_tooling.hwrepo.pcb_required_board_only_reference_models import (
    PcbRequiredBoardOnlyReference,
    PcbRequiredBoardOnlyReferenceMap,
)
from tests.design_lint_fixtures.pcb_component_inventory import coach
from tests.design_lint_fixtures.pcb_required_board_only_clearance import (
    board_only_clearance_map,
    board_only_clearance_requirement,
    board_only_clearance_rule,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def requirement(
    reference: str = "H1",
    *,
    rule_name: str = "mount-hole-copper-minimum",
    minimum_nm: int = 500_000,
) -> PcbRequiredBoardOnlyReference:
    return board_only_clearance_requirement(
        reference,
        target="*.Cu",
        rule_name=rule_name,
        minimum_nm=minimum_nm,
    )


def requirement_map(*entries: PcbRequiredBoardOnlyReference) -> PcbRequiredBoardOnlyReferenceMap:
    return board_only_clearance_map("5", *(entries or (requirement(),)))


def rule(
    reference: str = "H1",
    *,
    name: str = "mount-hole-copper-minimum",
    minimum: str = "0.5mm",
    severity: str | None = None,
    condition: str | None = None,
    constraint: str = "physical_hole_clearance",
) -> str:
    return board_only_clearance_rule(
        reference,
        target="*.Cu",
        name=name,
        minimum=minimum,
        severity=severity,
        condition=condition,
        constraint=constraint,
    )


def test_exact_reference_and_copper_wildcard_cover_authored_minimum() -> None:
    (entry,) = native_constraints(rule())

    assert (
        required_board_only_hole_copper_clearance_issue(
            requirement(), (entry,), kicad_version="10.0.5"
        )
        is None
    )


@pytest.mark.parametrize(
    ("source", "version", "expected"),
    (
        ("", "10.0.5", "named native NPTH copper-clearance DRC rule is missing"),
        (rule(constraint="physical_clearance"), "10.0.5", "no physical_hole_clearance"),
        (rule(minimum="0.4mm"), "10.0.5", "bound differs from the project minimum"),
        (rule(severity="ignore"), "10.0.5", "explicitly ignores"),
        (rule(severity="warning"), "10.0.5", "not a blocking error"),
        (
            rule(condition="A.Reference == 'H2' && B.Layer == '*.Cu'"),
            "10.0.5",
            "exact reference and the copper layers",
        ),
        (
            rule(condition="A.Reference == 'H1' && B.Layer == 'F.Cu'"),
            "10.0.5",
            "exact reference and the copper layers",
        ),
        (rule(), "10.0.0", "validated only on KiCad 10.0.5"),
    ),
)
def test_wrong_or_unsupported_native_rule_is_not_coverage(
    source: str, version: str, expected: str
) -> None:
    issue = required_board_only_hole_copper_clearance_issue(
        requirement(), native_constraints(source), kicad_version=version
    )

    assert issue is not None
    assert expected in issue


def test_later_unknown_hole_clearance_rule_makes_coverage_ambiguous() -> None:
    later = rule(name="later-hole-rule", condition="A.Type == 'pad'", minimum="0.2mm")
    source = rule().split("\n", 1)[1] + "\n" + later.split("\n", 1)[1]

    issue = required_board_only_hole_copper_clearance_issue(
        requirement(), native_constraints(f"(version 1)\n{source}"), kicad_version="10.0.5"
    )

    assert issue == "Later physical_hole_clearance rules may override this scope: later-hole-rule."


def test_project_level_hole_clearance_exclusion_is_not_coverage() -> None:
    issue = required_board_only_hole_copper_clearance_issue(
        requirement(),
        native_constraints(rule()),
        kicad_version="10.0.5",
        ignored_checks=frozenset({"hole_clearance"}),
    )

    assert issue == "The native DRC project settings ignore hole_clearance violations."


def test_later_exact_rule_for_another_reference_is_disjoint() -> None:
    other = requirement("H2", rule_name="other-hole-copper-minimum")
    source = (
        rule().split("\n", 1)[1]
        + "\n"
        + rule("H2", name="other-hole-copper-minimum").split("\n", 1)[1]
    )

    assert (
        required_board_only_hole_copper_clearance_issue(
            requirement(),
            native_constraints(f"(version 1)\n{source}"),
            kicad_version="10.0.5",
            disjoint_requirement_conditions=frozenset(
                {f"A.Reference == '{other.reference}' && B.Layer == '*.Cu'"}
            ),
        )
        is None
    )


def test_schema_five_edge_and_copper_rules_are_mutually_disjoint(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import kicad_tooling.hwrepo.pcb_required_board_only_hole_copper_clearance as copper_owner
    import kicad_tooling.hwrepo.pcb_required_board_only_hole_edge_clearance as edge_owner

    edge_requirement = requirement().model_copy(
        update={
            "npth_board_edge_clearance_rule_name": "mount-hole-edge-minimum",
            "npth_board_edge_clearance_minimum_nm": 1_000_000,
        }
    )
    requirements = requirement_map(edge_requirement)
    edge_rule = rule(
        name="mount-hole-edge-minimum",
        minimum="1mm",
        condition="A.Reference == 'H1' && B.Layer == 'Edge.Cuts'",
    )
    source = rule() + "\n" + edge_rule.split("\n", 1)[1]
    evidence = SimpleNamespace(
        rules_source=source,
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
    for owner in (copper_owner, edge_owner):
        monkeypatch.setattr(owner, "source_bound_drc_evidence", lambda *args: evidence)
        monkeypatch.setattr(owner, "verify_source_bound_drc_unchanged", lambda *args: None)
    config = cast(ProjectConfig, SimpleNamespace(kind=ProjectKind.PCB, kicad_version="10.0.5"))
    policy = DesignLintPolicy(pcb_required_board_only_reference_map=requirements)

    assert (
        required_board_only_hole_copper_clearance_candidates(
            tmp_path, config, policy, {}, tmp_path / "build/native"
        )
        == ()
    )
    assert (
        edge_owner.required_board_only_hole_edge_clearance_candidates(
            tmp_path, config, policy, {}, tmp_path / "build/native"
        )
        == ()
    )


def test_candidate_is_source_bound_and_defaults_to_block_for_authored_map(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import kicad_tooling.hwrepo.pcb_required_board_only_hole_copper_clearance as owner

    evidence = SimpleNamespace(
        rules_source=rule(minimum="0.4mm"),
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

    candidates = required_board_only_hole_copper_clearance_candidates(
        tmp_path, config, policy, {}, tmp_path / "build/native"
    )

    assert len(candidates) == 1
    candidate = candidates[0]
    assert candidate.rule_id == RULE_ID
    assert candidate.evidence["drc_rules_sha256"] == ("a" * 64,)
    assert candidate.evidence["expected_condition"] == ("A.Reference == 'H1' && B.Layer == '*.Cu'",)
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
    import kicad_tooling.hwrepo.pcb_required_board_only_hole_copper_clearance as owner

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
    candidates = required_board_only_hole_copper_clearance_candidates(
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
        required_board_only_hole_copper_clearance_candidates(
            tmp_path, config, off, {}, tmp_path / "build/native"
        )
        == ()
    )


def test_explicit_rule_without_a_map_blocks_but_default_is_unrequested(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import kicad_tooling.hwrepo.pcb_required_board_only_hole_copper_clearance as owner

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
        required_board_only_hole_copper_clearance_candidates(
            tmp_path, config, DesignLintPolicy(), {}, tmp_path / "build/native"
        )
        == ()
    )
    enabled = DesignLintPolicy(
        rules=(DesignLintRuleOverride(rule_id=RULE_ID, mode="block", reason="require coverage"),)
    )
    (candidate,) = required_board_only_hole_copper_clearance_candidates(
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
