"""Source-bound candidates for schematic property integrity review."""

from __future__ import annotations

from pathlib import Path

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract
from .schematic_geometry_source import (
    schematic_instance_references,
    schematic_root,
    source_tree_sha256,
)
from .schematic_property_checks import schematic_duplicate_value_property_conflicts
from .schematic_source_tree import schematic_instance_bindings, verified_schematic_sources
from .source_state_models import SourceHashInventory

_RULE_ID: DesignLintRuleId = "schematic.duplicate_value_property_conflict"


def _incomplete_scan_candidate(
    root_path: str,
    source_hashes: SourceHashInventory,
    netlist_sha256: str | None,
    kicad_version: str,
    supported_kicad_versions: tuple[str, ...],
    issue: str,
) -> Candidate:
    """Retain an explicit review candidate when source evidence cannot be bound."""
    return Candidate(
        rule_id=_RULE_ID,
        subject="schematic Value-property scan",
        message="Could not verify schematic duplicate Value-property state; review the scan issue.",
        evidence={
            "scan_state": ("incomplete",),
            "schematic": (root_path,),
            "expected_schematic_sha256": (source_hashes.get(root_path, "<unavailable>"),),
            "netlist_sha256": (netlist_sha256 or "<unavailable>",),
            "kicad_version": (kicad_version,),
            "supported_kicad_versions": supported_kicad_versions,
            "issue": (issue,),
        },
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
    """Scan the verified sheet tree and bind each conflict to its source occurrence."""
    if kicad_version not in supported_kicad_versions:
        return (
            _incomplete_scan_candidate(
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
        candidates: list[Candidate] = []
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
            for conflict in schematic_duplicate_value_property_conflicts(source_file.contents):
                reference = references.get(conflict.symbol_uuid, "<unmapped>")
                component = (
                    observed.components.get(reference)
                    if observed is not None and reference != "<unmapped>"
                    else None
                )
                native_value = component.value if component is not None else "<unavailable>"
                candidates.append(
                    Candidate(
                        rule_id=_RULE_ID,
                        subject=f"{reference} ({binding.sheet_instance_path})",
                        message=(
                            "Placed symbol has conflicting duplicate Value property texts; "
                            "review which value is intended."
                        ),
                        evidence={
                            "scan_state": ("complete",),
                            "reference": (reference,),
                            "symbol_uuid": (conflict.symbol_uuid,),
                            "value_property_texts": conflict.values,
                            "native_netlist_value": (native_value,),
                            "kicad_version": (kicad_version,),
                            "supported_kicad_versions": supported_kicad_versions,
                            "native_value_matches_last_property": (
                                str(native_value == conflict.values[-1]).lower()
                                if component is not None
                                else "<unavailable>",
                            ),
                            "schematic": (binding.source_path,),
                            "schematic_sha256": (binding.source_sha256,),
                            "sheet_instance_path": (binding.sheet_instance_path,),
                            "sheet_path": (" / ".join(binding.sheet_path),),
                            "schematic_root": (tree.root_path,),
                            "schematic_root_sha256": (files[tree.root_path].source_sha256,),
                            "schematic_tree_sha256": (source_tree_hash,),
                            "netlist_sha256": (netlist_sha256 or "<unavailable>",),
                        },
                    )
                )
        return tuple(
            sorted(candidates, key=lambda item: (item.subject, item.evidence["schematic"]))
        )
    except (OSError, ValueError, TypeError, KeyError) as exc:
        return (
            _incomplete_scan_candidate(
                root_path,
                source_hashes,
                netlist_sha256,
                kicad_version,
                supported_kicad_versions,
                f"{type(exc).__name__}: {exc}",
            ),
        )
