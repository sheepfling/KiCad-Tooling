"""Resolve the authored electrical contract and its current source identity."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from kicad_tooling.hwrepo.project_models import (
    HarnessInterfaceValidationContract,
    PcbOnlyValidationContract,
    PcbValidationContract,
    ProjectConfig,
    ProjectKind,
    SchematicValidationContract,
    SystemWiringValidationContract,
)

from .discovery import ProjectConfigDocument, load_config
from .kicad_compatibility import require_cli_profile
from .netlist_contract_models import NetlistContract
from .project_source_hashes import hash_project_sources
from .selection import resolve_project
from .source_state_models import SourceHashInventory, freeze_path_digest_inventory


@dataclass(frozen=True, slots=True)
class ElectricalProjectContext:
    """Named authored contract and exact current source inventory for one project."""

    project_config: ProjectConfig
    authored_contract: NetlistContract
    source_hashes: SourceHashInventory

    def __post_init__(self) -> None:
        object.__setattr__(self, "source_hashes", freeze_path_digest_inventory(self.source_hashes))


def resolve_electrical_project_context(
    root: Path,
    project_id: str,
    *,
    project_config_document: ProjectConfigDocument | None = None,
) -> ElectricalProjectContext:
    """Resolve electrical inputs, optionally reusing an operation's config capture."""
    if project_config_document is None:
        project = resolve_project(root, project_id)
        project_kind = project.kind
        config = load_config(root, project.config)
        if config.project_id != project_id or config.kind is not project_kind:
            raise ValueError("Project manifest and resolved configuration disagree")
    else:
        if (
            project_config_document.project_id != project_id
            or project_config_document.value.project_id != project_id
        ):
            raise ValueError("Captured project configuration does not match the requested project")
        config = project_config_document.value
        project_kind = config.kind
    if project_kind is ProjectKind.PCB_ONLY:
        raise ValueError(
            "PCB-only has no authoritative schematic or electrical contract. "
            "Add and review a schematic, then migrate this island to pcb."
        )
    if project_kind not in {ProjectKind.PCB, ProjectKind.SCHEMATIC}:
        raise ValueError("Contract coaching is for pcb or schematic projects only")
    require_cli_profile(config)
    validation: (
        PcbValidationContract
        | PcbOnlyValidationContract
        | SchematicValidationContract
        | SystemWiringValidationContract
        | HarnessInterfaceValidationContract
    ) = config.validation
    if not isinstance(validation, (PcbValidationContract, SchematicValidationContract)):
        raise TypeError("Project has no electrical component/net contract")
    current = hash_project_sources(root, config.source_roots)
    if set(current) != set(config.required_inputs):
        raise ValueError(
            "Declared source inventory differs from current design files; "
            "repair project.json before coaching"
        )
    return ElectricalProjectContext(
        project_config=config,
        authored_contract=NetlistContract(
            components=validation.components,
            nets=validation.nets,
        ),
        source_hashes=current,
    )
