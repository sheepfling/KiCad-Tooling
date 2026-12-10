"""Compare reviewed part selections with independent authored requirements."""

from __future__ import annotations

from pathlib import Path

from .part_selection_models import PartSelectionMap
from .part_selection_sources import read_parts_catalog
from .project_configuration_sources import ProjectConfigurationSources
from .project_models import ProjectKind


def part_selection_contract_guidance(
    root: Path,
    project_id: str,
    selection: PartSelectionMap,
    project_configuration_sources: ProjectConfigurationSources,
) -> tuple[str, ...]:
    """Point to independent requirements without rewriting them from observations."""
    if project_configuration_sources.project.id != project_id:
        raise ValueError("Selection guidance configuration belongs to another project")
    config = project_configuration_sources.config
    validation = config.validation
    if validation.kind == ProjectKind.PCB or validation.kind == ProjectKind.SCHEMATIC:
        components = validation.components
    else:
        return ()
    catalog = {
        part.id: part for part in read_parts_catalog(root, project_configuration_sources).parts
    }
    different: list[str] = []
    for assignment in selection.assignments:
        part = catalog[assignment.part_id]
        expected = components.get(assignment.reference)
        if part.cad is not None and (
            expected is None
            or (expected.part_id, expected.value, expected.footprint)
            != (part.id, part.cad.value, part.cad.footprint)
        ):
            different.append(assignment.reference)
    if not different:
        return ()
    manifest = project_configuration_sources.entry.manifest
    contract = (
        Path(project_configuration_sources.project.config).parent / manifest.checks
    ).as_posix()
    return (
        (
            f"Review independent engineering requirements in {contract} for {', '.join(sorted(different))}: "
            "selected PART_ID or footprint differs from authored expectations. Resolve the requirements "
            "before native verification; this selection does not edit the contract or establish electrical approval."
        ),
    )
