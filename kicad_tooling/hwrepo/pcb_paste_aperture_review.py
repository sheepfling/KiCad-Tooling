"""Review mapped rectangular SMD paste aperture dimensions."""

from pathlib import Path

from .design_lint_pcb_paste_aperture_evidence import (
    RULE_ID,
    PasteApertureCandidate,
    PasteApertureEvidence,
    project_paste_aperture,
)
from .design_lint_policy_models import DesignLintPolicy
from .pcb_drc_board_settings import source_bound_pcb_board_settings
from .pcb_paste_aperture_geometry import rectangular_paste_dimensions, stencil_area_ratio_satisfied
from .pcb_paste_aperture_source import rectangular_paste_source
from .project_models import ProjectConfig, ProjectKind
from .source_state_models import SourceHashInventory


def paste_aperture_candidates(
    root: Path, config: ProjectConfig, policy: DesignLintPolicy, source_hashes: SourceHashInventory
) -> tuple[PasteApertureCandidate, ...]:
    """Compare exact mapped pad apertures with reviewed bounds."""
    spec = policy.pcb_paste_aperture_map
    if spec is None or config.kind not in {ProjectKind.PCB, ProjectKind.PCB_ONLY}:
        return ()
    if config.kicad_version not in {"10.0.0", "10.0.5"}:
        raise ValueError(f"Project requirements do not support KiCad {config.kicad_version}")
    source = source_bound_pcb_board_settings(root, config, source_hashes)
    if source is None:
        raise ValueError("Paste aperture requires a hashed PCB source")
    findings: list[PasteApertureCandidate] = []
    for requirement in spec.requirements:
        size, margin, ratio = rectangular_paste_source(
            source.document, requirement.pad, requirement.footprint
        )
        x, y = rectangular_paste_dimensions(size, margin, ratio)
        dimensions_ok = (
            requirement.minimum_x_nm <= x <= requirement.maximum_x_nm
            and requirement.minimum_y_nm <= y <= requirement.maximum_y_nm
        )
        area_ok = (
            requirement.stencil_thickness_nm is None
            or requirement.minimum_area_ratio_ppm is None
            or stencil_area_ratio_satisfied(
                (x, y), requirement.stencil_thickness_nm, requirement.minimum_area_ratio_ppm
            )
        )
        if dimensions_ok and area_ok:
            continue
        evidence = PasteApertureEvidence(source, requirement, spec)
        findings.append(
            PasteApertureCandidate(
                rule_id=RULE_ID,
                subject=f"{source.board_path}#pad:{requirement.pad}",
                message=(
                    f"Rectangular SMD paste aperture for {requirement.pad} is {x} × {y} nm. "
                    "Its dimensions or reviewed stencil area ratio are outside the required bounds."
                ),
                evidence=project_paste_aperture(evidence).evidence,
                source_evidence=evidence,
            )
        )
    return tuple(findings)
