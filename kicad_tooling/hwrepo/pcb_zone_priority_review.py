"""Compare saved zone priorities with reviewed requirements."""

from pathlib import Path

from .design_lint_pcb_zone_priority_evidence import (
    RULE_ID,
    ZonePriorityCandidate,
    ZonePriorityEvidence,
    project_zone_priority,
)
from .design_lint_policy_models import DesignLintPolicy
from .pcb_drc_board_settings import source_bound_pcb_board_settings
from .pcb_zone_priority_source import configured_zone_priorities
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory


def zone_priority_candidates(
    root: Path, config: ProjectConfig, policy: DesignLintPolicy, hashes: SourceHashInventory
) -> tuple[ZonePriorityCandidate, ...]:
    requirements = policy.pcb_zone_priority_map
    if requirements is None or config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        return ()
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        raise ValueError(f"Zone requirements do not support KiCad {config.kicad_version}")
    source = source_bound_pcb_board_settings(root, config, hashes)
    if source is None:
        raise ValueError("Zone priority requirements need a hashed PCB source")
    priorities = configured_zone_priorities(source.document)
    candidates: list[ZonePriorityCandidate] = []
    for requirement in sorted(
        requirements.requirements, key=lambda item: item.zone_uuid.casefold()
    ):
        priority = priorities.get(requirement.zone_uuid.casefold())
        if priority is None:
            raise ValueError(f"Zone {requirement.zone_uuid} lacks explicit priority settings")
        if priority == requirement.priority:
            continue
        evidence = ZonePriorityEvidence(source, requirement, priority)
        projection = project_zone_priority(evidence)
        candidates.append(
            ZonePriorityCandidate(
                rule_id=RULE_ID,
                subject=f"{source.board_path}#zone/{requirement.zone_uuid}",
                message=(
                    f"Saved zone priority {priority} differs from reviewed "
                    f"{requirement.priority}. Filled copper remains unverified."
                ),
                evidence=projection.evidence,
                source_evidence=evidence,
            )
        )
    return tuple(candidates)
