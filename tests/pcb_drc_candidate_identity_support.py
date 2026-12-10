"""Build current synthetic PCB DRC source context for evaluator regressions."""

from __future__ import annotations

from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_pcb_drc_candidate_binding import (
    PcbDrcCandidateSourceIdentity,
    pcb_drc_candidate_kicad_version,
    pcb_drc_candidate_project_kind,
    pcb_drc_candidate_source_inputs,
)
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_types import Candidate
from kicad_tooling.hwrepo.project_models import ProjectKind


def evaluate_pcb_drc(
    project_id: str,
    coach: ContractCoachReport,
    policy: DesignLintPolicy,
    *,
    pcb_dru_rule_candidates: tuple[Candidate, ...] = (),
    pcb_native_drc_candidates: tuple[Candidate, ...] = (),
) -> DesignLintReport:
    """Evaluate test candidates against a separate synthetic current-source snapshot."""
    candidates = pcb_dru_rule_candidates + pcb_native_drc_candidates
    if not candidates:
        raise ValueError("PCB DRC evaluator fixture requires at least one candidate")

    source_hashes: dict[str, str] = {}
    versions: set[str] = set()
    project_kinds: set[ProjectKind] = set()
    for candidate in candidates:
        source_inputs = pcb_drc_candidate_source_inputs(candidate)
        version = pcb_drc_candidate_kicad_version(candidate)
        if source_inputs is None or version is None:
            raise TypeError(f"Candidate {candidate.rule_id!r} has no typed PCB DRC source record")
        versions.add(version)
        candidate_kind = pcb_drc_candidate_project_kind(candidate)
        if candidate_kind is not None:
            project_kinds.add(candidate_kind)
        for source_input in source_inputs:
            previous = source_hashes.setdefault(source_input.path, source_input.sha256)
            if previous != source_input.sha256:
                raise ValueError(f"Conflicting synthetic source digests for {source_input.path!r}")

    if len(versions) != 1 or len(project_kinds) > 1:
        raise ValueError("PCB DRC evaluator fixture mixes project versions or kinds")
    project_kind = next(iter(project_kinds), ProjectKind.PCB)
    kicad_version = next(iter(versions))
    identity = PcbDrcCandidateSourceIdentity(
        project_id=project_id,
        project_kind=project_kind,
        kicad_version=kicad_version,
        source_hashes=source_hashes,
    )
    current_coach = coach.model_copy(
        update={
            "project_id": project_id,
            "project_kind": project_kind,
            "source_hashes": source_hashes,
        }
    )
    return evaluate(
        project_id,
        current_coach,
        policy,
        pcb_dru_rule_candidates=pcb_dru_rule_candidates,
        pcb_native_drc_candidates=pcb_native_drc_candidates,
        current_pcb_drc_source_identity=identity,
    )
