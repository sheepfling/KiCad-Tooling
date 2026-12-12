"""Source-bound candidates for schematic property integrity review."""

from __future__ import annotations

from pathlib import Path

from .design_lint_catalog import rule_catalog
from .design_lint_finding_models import DesignLintRuleOverride
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_schematic_property_candidate_evidence import (
    SchematicPropertyCandidate,
    SchematicPropertyConflictCandidateEvidence,
    SchematicPropertyIncompleteCandidateEvidence,
)
from .design_lint_types import Candidate
from .netlist_contract_models import ComponentContract, NetlistContract
from .schematic_geometry_source import (
    schematic_instance_references,
    schematic_root,
    source_tree_sha256,
)
from .schematic_property_checks import SchematicPropertyName, schematic_duplicate_property_conflicts
from .schematic_source_tree import schematic_instance_bindings, verified_schematic_sources
from .source_state_models import SourceHashInventory

_PROPERTY_RULES: tuple[tuple[DesignLintRuleId, SchematicPropertyName], ...] = (
    ("schematic.duplicate_value_property_conflict", "Value"),
    ("schematic.duplicate_footprint_property_conflict", "Footprint"),
    ("schematic.duplicate_datasheet_property_conflict", "Datasheet"),
    ("schematic.duplicate_description_property_conflict", "Description"),
)


def _incomplete_scan_candidate(
    rule_id: DesignLintRuleId,
    property_name: SchematicPropertyName,
    root_path: str,
    source_hashes: SourceHashInventory,
    netlist_sha256: str | None,
    kicad_version: str,
    supported_kicad_versions: tuple[str, ...],
    issue: str,
) -> SchematicPropertyCandidate:
    """Retain an explicit review candidate when source evidence cannot be bound."""
    return SchematicPropertyCandidate.from_source_evidence(
        SchematicPropertyIncompleteCandidateEvidence(
            rule_id=rule_id,
            property_name=property_name,
            schematic=root_path,
            expected_schematic_sha256=source_hashes.get(root_path),
            netlist_sha256=netlist_sha256,
            kicad_version=kicad_version,
            supported_kicad_versions=supported_kicad_versions,
            issue=issue,
        ),
        subject=f"schematic {property_name}-property scan",
        message=(
            f"Could not verify schematic duplicate {property_name} property state; "
            "review the scan issue."
        ),
    )


def _native_property(
    component: ComponentContract | None, property_name: SchematicPropertyName
) -> str | None:
    if component is None:
        return None
    if property_name == "Value":
        return component.value
    if property_name == "Footprint":
        return component.footprint
    return None


def _schematic_duplicate_property_candidates(
    root: Path,
    root_path: str,
    project_directory: str,
    project_name: str,
    source_hashes: SourceHashInventory,
    netlist_sha256: str | None,
    kicad_version: str,
    supported_kicad_versions: tuple[str, ...],
    rule_id: DesignLintRuleId,
    property_name: SchematicPropertyName,
    observed: NetlistContract | None,
) -> tuple[SchematicPropertyCandidate, ...]:
    """Scan the verified sheet tree and bind each property conflict to its source."""
    if kicad_version not in supported_kicad_versions:
        return (
            _incomplete_scan_candidate(
                rule_id,
                property_name,
                root_path,
                source_hashes,
                netlist_sha256,
                kicad_version,
                supported_kicad_versions,
                f"KiCad {kicad_version} is outside this rule's exact supported versions",
            ),
        )
    try:
        tree = verified_schematic_sources(root, root_path, project_directory, source_hashes)
        files = tree.source_files_by_path
        source_tree_hash = source_tree_sha256(tree.source_hashes)
        candidates: list[SchematicPropertyCandidate] = []
        for binding in schematic_instance_bindings(tree):
            source_file = files[binding.source_path]
            document = schematic_root(source_file.contents)
            resolution = schematic_instance_references(
                document.text,
                document.root,
                source_path=binding.source_path,
                project_name=project_name,
                sheet_instance_path=binding.sheet_instance_path,
            )
            if resolution.source_sha256 != binding.source_sha256:
                raise ValueError("Schematic instance reference source hash is inconsistent")
            references = resolution.references_by_symbol_uuid
            conflicts = schematic_duplicate_property_conflicts(
                source_file.contents,
                property_name,
            )
            for conflict in conflicts:
                reference = references.get(conflict.symbol_uuid, "<unmapped>")
                component = (
                    observed.components.get(reference)
                    if observed is not None and reference != "<unmapped>"
                    else None
                )
                native_property = _native_property(component, property_name)
                candidates.append(
                    SchematicPropertyCandidate.from_source_evidence(
                        SchematicPropertyConflictCandidateEvidence(
                            rule_id=rule_id,
                            property_name=property_name,
                            conflict=conflict,
                            reference=reference,
                            native_netlist_property=native_property,
                            native_property_matches_last=(
                                native_property == conflict.values[-1]
                                if native_property is not None
                                else None
                            ),
                            kicad_version=kicad_version,
                            supported_kicad_versions=supported_kicad_versions,
                            schematic=binding.source_path,
                            schematic_sha256=binding.source_sha256,
                            sheet_instance_path=binding.sheet_instance_path,
                            sheet_path=binding.sheet_path,
                            schematic_root=tree.root_path,
                            schematic_root_sha256=files[tree.root_path].source_sha256,
                            schematic_tree_sha256=source_tree_hash,
                            netlist_sha256=netlist_sha256,
                        ),
                        subject=f"{reference} ({binding.sheet_instance_path})",
                        message=(
                            f"Placed symbol has conflicting duplicate {property_name} "
                            f"property texts; review which {property_name.lower()} is intended."
                        ),
                    )
                )
        return tuple(
            sorted(candidates, key=lambda item: (item.subject, item.source_evidence.schematic))
        )
    except (OSError, ValueError, TypeError, KeyError) as exc:
        return (
            _incomplete_scan_candidate(
                rule_id,
                property_name,
                root_path,
                source_hashes,
                netlist_sha256,
                kicad_version,
                supported_kicad_versions,
                f"{type(exc).__name__}: {exc}",
            ),
        )


def schematic_duplicate_value_property_candidates(
    root: Path,
    root_path: str,
    project_directory: str,
    project_name: str,
    source_hashes: SourceHashInventory,
    netlist_sha256: str | None,
    kicad_version: str,
    supported_kicad_versions: tuple[str, ...],
    observed: NetlistContract | None = None,
) -> tuple[Candidate, ...]:
    """Bind conflicting duplicate Value properties to the verified sheet tree."""
    return _schematic_duplicate_property_candidates(
        root,
        root_path,
        project_directory,
        project_name,
        source_hashes,
        netlist_sha256,
        kicad_version,
        supported_kicad_versions,
        "schematic.duplicate_value_property_conflict",
        "Value",
        observed,
    )


def schematic_duplicate_footprint_property_candidates(
    root: Path,
    root_path: str,
    project_directory: str,
    project_name: str,
    source_hashes: SourceHashInventory,
    netlist_sha256: str | None,
    kicad_version: str,
    supported_kicad_versions: tuple[str, ...],
    observed: NetlistContract | None = None,
) -> tuple[Candidate, ...]:
    """Bind conflicting duplicate Footprint properties to the verified sheet tree."""
    return _schematic_duplicate_property_candidates(
        root,
        root_path,
        project_directory,
        project_name,
        source_hashes,
        netlist_sha256,
        kicad_version,
        supported_kicad_versions,
        "schematic.duplicate_footprint_property_conflict",
        "Footprint",
        observed,
    )


def schematic_duplicate_datasheet_property_candidates(
    root: Path,
    root_path: str,
    project_directory: str,
    project_name: str,
    source_hashes: SourceHashInventory,
    netlist_sha256: str | None,
    kicad_version: str,
    supported_kicad_versions: tuple[str, ...],
    observed: NetlistContract | None = None,
) -> tuple[Candidate, ...]:
    """Bind conflicting duplicate Datasheet properties to the verified sheet tree."""
    return _schematic_duplicate_property_candidates(
        root,
        root_path,
        project_directory,
        project_name,
        source_hashes,
        netlist_sha256,
        kicad_version,
        supported_kicad_versions,
        "schematic.duplicate_datasheet_property_conflict",
        "Datasheet",
        observed,
    )


def schematic_duplicate_description_property_candidates(
    root: Path,
    root_path: str,
    project_directory: str,
    project_name: str,
    source_hashes: SourceHashInventory,
    netlist_sha256: str | None,
    kicad_version: str,
    supported_kicad_versions: tuple[str, ...],
    observed: NetlistContract | None = None,
) -> tuple[Candidate, ...]:
    """Bind conflicting duplicate Description properties to the verified sheet tree."""
    return _schematic_duplicate_property_candidates(
        root,
        root_path,
        project_directory,
        project_name,
        source_hashes,
        netlist_sha256,
        kicad_version,
        supported_kicad_versions,
        "schematic.duplicate_description_property_conflict",
        "Description",
        observed,
    )


def schematic_property_integrity_candidates(
    root: Path,
    root_path: str,
    project_directory: str,
    project_name: str,
    source_hashes: SourceHashInventory,
    netlist_sha256: str | None,
    kicad_version: str,
    rules: tuple[DesignLintRuleOverride, ...],
    observed: NetlistContract | None = None,
) -> tuple[Candidate, ...]:
    """Run enabled duplicate-property checks using catalogued version boundaries."""
    candidates: list[Candidate] = []
    for rule_id, property_name in _PROPERTY_RULES:
        metadata = rule_catalog(rule_id=rule_id).rules
        rule = metadata[0]
        override = next((item for item in rules if item.rule_id == rule_id), None)
        mode = override.mode if override is not None else rule.default_mode
        if mode == "off":
            continue
        candidates.extend(
            _schematic_duplicate_property_candidates(
                root,
                root_path,
                project_directory,
                project_name,
                source_hashes,
                netlist_sha256,
                kicad_version,
                rule.supported_kicad_versions,
                rule_id,
                property_name,
                observed,
            )
        )
    return tuple(sorted(candidates, key=lambda item: (item.rule_id, item.subject)))
