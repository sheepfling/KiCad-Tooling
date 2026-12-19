"""Compare an authored connection width with the KiCad project setting."""

from pathlib import Path

from .design_lint_pcb_connection_width_minimum_evidence import (
    DEFAULT_WIDTH_NM,
    RULE_ID,
    SETTING_PATH,
    ConnectionWidthMinimumCandidate,
    ConnectionWidthMinimumEvidence,
    project_connection_width_minimum,
)
from .design_lint_policy_models import DesignLintPolicy
from .pcb_drc_project_settings import (
    configured_minimum_connection_width_nm,
    source_bound_pcb_drc_project_settings,
)
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory


def connection_width_minimum_candidates(
    root: Path,
    config: ProjectConfig,
    policy: DesignLintPolicy,
    source_hashes: SourceHashInventory,
) -> tuple[ConnectionWidthMinimumCandidate, ...]:
    """Review only a project-authored board-wide minimum on audited versions."""
    requirement = policy.pcb_connection_width_minimum_map
    if requirement is None or config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        return ()
    if config.kicad_version not in DEFAULT_WIDTH_NM:
        raise ValueError(f"Project requirements do not support KiCad {config.kicad_version}")
    source = source_bound_pcb_drc_project_settings(root, config, source_hashes)
    if source is None:
        raise ValueError("Project-authored connection-width minimum requires KiCad settings")
    configured = configured_minimum_connection_width_nm(source.document)
    effective = DEFAULT_WIDTH_NM[config.kicad_version] if configured is None else configured
    if effective >= requirement.minimum_connection_width_nm:
        return ()
    evidence = ConnectionWidthMinimumEvidence(source, requirement)
    projection = project_connection_width_minimum(evidence)
    return (
        ConnectionWidthMinimumCandidate(
            rule_id=RULE_ID,
            subject=f"{source.project_path}#{SETTING_PATH}",
            message=(
                f"KiCad's effective minimum of {effective} nm copper connection width is below "
                f"the project-authored minimum of {requirement.minimum_connection_width_nm}; "
                "native DRC may accept a weaker pad-to-zone connection."
            ),
            evidence=projection.evidence,
            source_evidence=evidence,
        ),
    )
