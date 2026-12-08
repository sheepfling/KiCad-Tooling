"""Check authored board-only NPTH-to-copper DRC coverage."""

from __future__ import annotations

from pathlib import Path

from .design_lint_policy_models import DesignLintPolicy
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .pcb_drc_rule_parser import NativeRuleConstraint, native_constraints
from .pcb_drc_source_evidence import (
    source_bound_drc_evidence,
    verify_source_bound_drc_unchanged,
)
from .pcb_required_board_only_hole_clearance_rule import (
    required_board_only_hole_clearance_disjoint_conditions,
    required_board_only_hole_clearance_rule_issue,
)
from .pcb_required_board_only_reference_checks import required_board_only_reference_map_sha256
from .pcb_required_board_only_reference_models import (
    PcbRequiredBoardOnlyReference,
    PcbRequiredBoardOnlyReferenceMap,
)
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory

RULE_ID: DesignLintRuleId = "pcb.required_board_only_hole_copper_clearance"


def _expected_condition(reference: str) -> str:
    return f"A.Reference == '{reference}' && B.Layer == '*.Cu'"


def required_board_only_hole_copper_clearance_issue(
    requirement: PcbRequiredBoardOnlyReference,
    constraints: tuple[NativeRuleConstraint, ...],
    *,
    kicad_version: str | None,
    disjoint_requirement_conditions: frozenset[str] = frozenset(),
    ignored_checks: frozenset[str] = frozenset(),
) -> str | None:
    """Return why an authored NPTH copper minimum lacks exact DRC coverage."""
    return required_board_only_hole_clearance_rule_issue(
        requirement.npth_board_copper_clearance_rule_name,
        requirement.npth_board_copper_clearance_minimum_nm,
        constraints,
        condition=_expected_condition(requirement.reference),
        target="copper-clearance",
        condition_description="this exact reference and the copper layers",
        target_description="a reference and copper layers",
        kicad_version=kicad_version,
        disjoint_requirement_conditions=disjoint_requirement_conditions,
        ignored_checks=ignored_checks,
    )


def required_board_only_hole_copper_clearance_candidates(
    root: Path,
    config: ProjectConfig,
    policy: DesignLintPolicy,
    source_hashes: SourceHashInventory,
    native_summary: Path,
) -> tuple[Candidate, ...]:
    """Report missing exact DRC coverage for authored NPTH-to-copper minima."""
    if config.kind is not ProjectKind.PCB:
        return ()
    requirements: PcbRequiredBoardOnlyReferenceMap | None = (
        policy.pcb_required_board_only_reference_map
    )
    configured = requirements is not None and any(
        item.npth_board_copper_clearance_rule_name is not None for item in requirements.requirements
    )
    override = next((item for item in policy.rules if item.rule_id == RULE_ID), None)
    mode = override.mode if override is not None else ("block" if configured else "off")
    if mode == "off":
        return ()

    evidence = source_bound_drc_evidence(root, config, dict(source_hashes), native_summary)
    verify_source_bound_drc_unchanged(root, config, source_hashes, evidence)
    constraints = native_constraints(evidence.rules_source)
    if requirements is None or not configured:
        return (
            Candidate(
                rule_id=RULE_ID,
                subject="board-only NPTH-to-copper clearance requirement coverage",
                message=(
                    "This rule is enabled, but the project has no board-only reference map "
                    "with an explicitly authored NPTH copper minimum and native rule name."
                ),
                evidence={
                    "map_status": ("missing" if requirements is None else "no_copper_minima",),
                    "kicad_version": (config.kicad_version,),
                    "drc_rules_path": (evidence.rules_path,),
                    "drc_rules_sha256": (evidence.rules_sha256 or "unavailable",),
                    "board_path": (evidence.board_path,),
                    "board_sha256": (evidence.board_sha256,),
                },
            ),
        )

    map_sha256 = required_board_only_reference_map_sha256(requirements)
    copper_requirements = tuple(
        item
        for item in requirements.requirements
        if item.npth_board_copper_clearance_rule_name is not None
    )
    candidates: list[Candidate] = []
    for requirement in copper_requirements:
        issue = required_board_only_hole_copper_clearance_issue(
            requirement,
            constraints,
            kicad_version=config.kicad_version,
            disjoint_requirement_conditions=required_board_only_hole_clearance_disjoint_conditions(
                requirements.requirements,
                _expected_condition(requirement.reference),
            ),
            ignored_checks=evidence.ignored_checks,
        )
        if issue is None:
            continue
        rule_name = requirement.npth_board_copper_clearance_rule_name
        minimum_nm = requirement.npth_board_copper_clearance_minimum_nm
        assert rule_name is not None and minimum_nm is not None
        matching = tuple(
            item for item in constraints if item.rule_name.casefold() == rule_name.casefold()
        )
        candidates.append(
            Candidate(
                rule_id=RULE_ID,
                subject=f"{requirement.reference}: board-only NPTH copper clearance",
                message=(
                    f"The project-authored {minimum_nm} nm minimum from NPTH holes on "
                    f"{requirement.reference} to copper on any layer has no confirmed, exact, "
                    f"source-bound native DRC coverage: {issue} Review the custom rule and "
                    "rerun native DRC. KiCad DRC measures the board geometry."
                ),
                evidence={
                    "reference": (requirement.reference,),
                    "requirement_basis": (requirement.basis,),
                    "map_sha256": (map_sha256,),
                    "rule_name": (rule_name,),
                    "expected_condition": (_expected_condition(requirement.reference),),
                    "expected_minimum_clearance_nm": (str(minimum_nm),),
                    "observed_conditions": tuple(sorted({item.condition for item in matching})),
                    "observed_constraint_bounds": tuple(
                        sorted(
                            f"{item.name}:min={item.minimum_nm};max={item.maximum_nm}"
                            for item in matching
                        )
                    ),
                    "drc_rules_path": (evidence.rules_path,),
                    "drc_rules_sha256": (evidence.rules_sha256 or "unavailable",),
                    "board_path": (evidence.board_path,),
                    "board_sha256": (evidence.board_sha256,),
                    "native_drc_path": (evidence.native_drc_path,),
                    "native_drc_sha256": (evidence.native_drc_sha256,),
                    "native_summary_path": (evidence.native_summary_path,),
                    "native_summary_sha256": (evidence.native_summary_sha256,),
                    "ignored_drc_checks": tuple(sorted(evidence.ignored_checks)),
                    "kicad_version": (config.kicad_version,),
                },
            )
        )
    return tuple(candidates)
