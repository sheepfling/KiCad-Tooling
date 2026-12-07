"""Deterministic project-authored requirements for board-only PCB references."""

from __future__ import annotations

from typing import Literal

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_finding_models import (
    DesignLintIgnore,
    DesignLintRuleOverride,
)
from kicad_tooling.hwrepo.design_lint_pcb_component_inventory_scan import (
    resolve_pcb_component_inventory_modes,
)
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_component_inventory import (
    evaluate_native_component_inventory_coverage,
)
from kicad_tooling.hwrepo.pcb_required_board_only_reference_checks import (
    compare_required_board_only_references,
    required_board_only_reference_map_sha256,
)
from kicad_tooling.hwrepo.pcb_required_board_only_reference_models import (
    PcbRequiredBoardOnlyReference,
    PcbRequiredBoardOnlyReferenceMap,
)
from tests.design_lint_fixtures.pcb_component_inventory import (
    BOARD_SHA256,
    NETLIST_SHA256,
    PROBE_SHA256,
    SNAPSHOT_SHA256,
    coach,
    netlist,
    snapshot,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]
RULE_ID = "pcb.required_board_only_reference"
MOUNTING_HOLE = "MountingHole:NPTH_3.2mm"
RuleMode = Literal["review", "block", "off"]


def requirement_map(*references: str) -> PcbRequiredBoardOnlyReferenceMap:
    return PcbRequiredBoardOnlyReferenceMap(
        basis="synthetic approved mechanical reference list",
        requirements=tuple(
            PcbRequiredBoardOnlyReference(
                reference=reference,
                footprint=MOUNTING_HOLE,
                basis="required on the base PCB and intentionally absent from the schematic",
            )
            for reference in references
        ),
    )


def evaluate_map(
    requirements: PcbRequiredBoardOnlyReferenceMap | None,
    board: tuple[str, ...],
    *,
    schematic: tuple[str, ...] = ("U1",),
    mode: RuleMode = "block",
    override: RuleMode | None = None,
    ignores: tuple[DesignLintIgnore, ...] = (),
):
    observed = netlist(components={reference: "Synthetic:Probe_Module" for reference in schematic})
    board_snapshot = snapshot(
        *board,
        schema_version="13",
        footprint_by_reference={
            reference: (MOUNTING_HOLE if reference.startswith("H") else "Synthetic:Probe_Module")
            for reference in board
        },
    )
    coverage = evaluate_native_component_inventory_coverage(
        observed,
        board_snapshot,
        mode="off",
        netlist_sha256=NETLIST_SHA256,
        board_path="synthetic/controller.kicad_pcb",
        board_sha256=BOARD_SHA256,
        snapshot_path="build/design-lint/native/snapshot.json",
        snapshot_sha256=SNAPSHOT_SHA256,
        probe_sha256=PROBE_SHA256,
        required_board_only_reference_map=requirements,
        required_board_only_reference_mode=mode,
    )
    policy = DesignLintPolicy(
        pcb_required_board_only_reference_map=requirements,
        rules=(
            ()
            if override is None
            else (
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode=override,
                    reason="exercise board-only reference policy",
                ),
            )
        ),
        ignores=ignores,
    )
    report = evaluate(
        "synthetic-board-only-references",
        coach(observed),
        policy,
        pcb_component_inventory_coverage=coverage,
    )
    return coverage, report


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_missing_exact_reference_is_reported_even_when_peer_footprint_exists() -> None:
    coverage, report = evaluate_map(requirement_map("H1"), ("U1", "H2"))

    assert coverage.status == "COMPLETE"
    assert [
        item.violations for item in coverage.required_board_only_reference_coverage.mismatches
    ] == [("board_reference_missing",)]
    (finding,) = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    assert finding.mode == "block"
    assert finding.evidence["reference"] == ("H1",)
    assert finding.evidence["board_sha256"] == (BOARD_SHA256,)
    assert report.status == "FAIL"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_present_exact_reference_and_identity_are_a_quiet_control() -> None:
    coverage, report = evaluate_map(requirement_map("H1"), ("U1", "H1"))

    assert coverage.required_board_only_reference_coverage.status == "COMPLETE"
    assert coverage.required_board_only_reference_coverage.mismatches == ()
    assert not tuple(item for item in report.findings if item.rule_id == RULE_ID)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(
    ("board", "schematic", "expected"),
    [
        (("U1", "H1"), ("U1", "H1"), ("schematic_reference_present",)),
        (("U1", "H1"), ("U1",), ("board_footprint_mismatch",)),
    ],
)
def test_authored_board_only_role_and_exact_identity_are_checked(
    board: tuple[str, ...],
    schematic: tuple[str, ...],
    expected: tuple[str, ...],
) -> None:
    if expected == ("board_footprint_mismatch",):
        board_snapshot = snapshot(
            *board,
            schema_version="13",
            footprint_by_reference={
                "U1": "Synthetic:Probe_Module",
                "H1": "Synthetic:Different_Hole",
            },
        )
        observed = netlist(
            components={reference: "Synthetic:Probe_Module" for reference in schematic}
        )
        coverage = evaluate_native_component_inventory_coverage(
            observed,
            board_snapshot,
            mode="off",
            netlist_sha256=NETLIST_SHA256,
            board_path="synthetic/controller.kicad_pcb",
            board_sha256=BOARD_SHA256,
            snapshot_path="build/design-lint/native/snapshot.json",
            snapshot_sha256=SNAPSHOT_SHA256,
            probe_sha256=PROBE_SHA256,
            required_board_only_reference_map=requirement_map("H1"),
            required_board_only_reference_mode="block",
        )
        actual = coverage.required_board_only_reference_coverage.mismatches[0].violations
    else:
        coverage, _ = evaluate_map(requirement_map("H1"), board, schematic=schematic)
        actual = coverage.required_board_only_reference_coverage.mismatches[0].violations

    assert actual == expected


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_rule_without_map_blocks_and_project_modes_are_explicit() -> None:
    coverage, report = evaluate_map(None, ("U1",), mode="block")
    assert coverage.required_board_only_reference_coverage.status == "BLOCKED"
    assert report.status == "BLOCKED"
    assert any(item.rule_id == RULE_ID for item in report.findings)

    policy = DesignLintPolicy(
        pcb_required_board_only_reference_map=requirement_map("H1"),
        rules=(DesignLintRuleOverride(rule_id=RULE_ID, mode="off", reason="documented exemption"),),
    )
    assert resolve_pcb_component_inventory_modes(policy).required_board_only_reference == "off"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_review_override_and_exact_fingerprint_ignore_are_supported() -> None:
    _, review = evaluate_map(requirement_map("H1"), ("U1",), override="review")
    (finding,) = tuple(item for item in review.findings if item.rule_id == RULE_ID)
    assert finding.mode == "review"
    assert review.status == "REVIEW"

    ignore = DesignLintIgnore(
        rule_id=RULE_ID,
        fingerprint=finding.fingerprint,
        reason="approved synthetic test disposition",
    )
    _, ignored = evaluate_map(
        requirement_map("H1"),
        ("U1",),
        override="review",
        ignores=(ignore,),
    )
    ignored_finding = next(item for item in ignored.findings if item.rule_id == RULE_ID)
    assert ignored_finding.disposition == "IGNORED"
    assert ignored.status == "PASS"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_requirement_hash_and_mismatches_ignore_input_order() -> None:
    first = requirement_map("H1", "H2")
    second = requirement_map("H2", "H1")
    assert required_board_only_reference_map_sha256(
        first
    ) == required_board_only_reference_map_sha256(second)

    observed = netlist(components={"U1": "Synthetic:Probe_Module"})
    first_board = snapshot(
        "U1",
        "H2",
        schema_version="13",
        footprint_by_reference={"U1": "Synthetic:Probe_Module", "H2": MOUNTING_HOLE},
    )
    second_board = snapshot(
        "H2",
        "U1",
        schema_version="13",
        footprint_by_reference={"U1": "Synthetic:Probe_Module", "H2": MOUNTING_HOLE},
    )
    assert compare_required_board_only_references(
        first, observed, first_board
    ) == compare_required_board_only_references(second, observed, second_board)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unsupported_native_snapshot_blocks_the_requirement_check() -> None:
    observed = netlist(components={"U1": "Synthetic:Probe_Module"})
    coverage = evaluate_native_component_inventory_coverage(
        observed,
        snapshot("U1", schema_version="11"),
        mode="off",
        netlist_sha256=NETLIST_SHA256,
        board_path="synthetic/controller.kicad_pcb",
        board_sha256=BOARD_SHA256,
        snapshot_path="build/design-lint/native/snapshot.json",
        snapshot_sha256=SNAPSHOT_SHA256,
        probe_sha256=PROBE_SHA256,
        required_board_only_reference_map=requirement_map("H1"),
        required_board_only_reference_mode="block",
    )

    assert coverage.status == "BLOCKED"
    assert coverage.required_board_only_reference_coverage.status == "BLOCKED"
