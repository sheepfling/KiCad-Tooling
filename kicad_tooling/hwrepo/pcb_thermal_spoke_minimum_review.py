"""Compare an authored thermal-spoke count with the KiCad project setting."""

from pathlib import Path

from .design_lint_pcb_thermal_spoke_minimum_evidence import (
    DEFAULT_SPOKES,
    RULE_ID,
    SETTING_PATH,
    ThermalSpokeMinimumCandidate,
    ThermalSpokeMinimumEvidence,
    project_thermal_spoke_minimum,
)
from .design_lint_policy_models import DesignLintPolicy
from .pcb_drc_project_settings import (
    configured_minimum_resolved_spokes,
    source_bound_pcb_drc_project_settings,
)
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory


def thermal_spoke_minimum_candidates(
    root: Path,
    config: ProjectConfig,
    policy: DesignLintPolicy,
    source_hashes: SourceHashInventory,
) -> tuple[ThermalSpokeMinimumCandidate, ...]:
    """Review only a project-authored board-wide minimum on audited versions."""
    requirement = policy.pcb_thermal_spoke_minimum_map
    if requirement is None or config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        return ()
    if config.kicad_version not in DEFAULT_SPOKES:
        raise ValueError(f"Project requirements do not support KiCad {config.kicad_version}")
    source = source_bound_pcb_drc_project_settings(root, config, source_hashes)
    if source is None:
        raise ValueError("Project-authored thermal-spoke minimum requires KiCad settings")
    configured = configured_minimum_resolved_spokes(source.document)
    effective = DEFAULT_SPOKES[config.kicad_version] if configured is None else configured
    if effective >= requirement.minimum_resolved_spokes:
        return ()
    evidence = ThermalSpokeMinimumEvidence(source, requirement)
    projection = project_thermal_spoke_minimum(evidence)
    return (
        ThermalSpokeMinimumCandidate(
            rule_id=RULE_ID,
            subject=f"{source.project_path}#{SETTING_PATH}",
            message=(
                f"KiCad's effective minimum of {effective} resolved thermal spokes is below "
                f"the project-authored minimum of {requirement.minimum_resolved_spokes}; "
                "native DRC may accept a weaker pad-to-zone connection."
            ),
            evidence=projection.evidence,
            source_evidence=evidence,
        ),
    )
