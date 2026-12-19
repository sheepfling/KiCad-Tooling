"""Capture mixed label scopes from the verified schematic source tree."""

from dataclasses import replace
from pathlib import Path

from .design_lint_finding_models import DesignLintRuleOverride
from .design_lint_types import Candidate
from .schematic_geometry_source import source_tree_sha256
from .schematic_mixed_label_scope import (
    MixedLabelScopeCandidate,
    MixedLabelScopeEvidence,
    MixedLabelScopeIncompleteEvidence,
    mixed_label_scope_evidence,
)
from .schematic_source_tree import schematic_instance_bindings, verified_schematic_sources
from .source_state_models import SourceHashInventory


def schematic_mixed_label_scope_candidates(
    root: Path,
    root_path: str,
    project_directory: str,
    source_hashes: SourceHashInventory,
    netlist_sha256: str | None,
    kicad_version: str,
    rules: tuple[DesignLintRuleOverride, ...],
) -> tuple[Candidate, ...]:
    """Scan only when the project explicitly enables the rule."""
    override = next((item for item in rules if item.rule_id == "schematic.mixed_label_scope"), None)
    if override is None or override.mode == "off":
        return ()
    try:
        if kicad_version not in {"10.0.0", "10.0.5"}:
            raise ValueError("Mixed label scope review requires a supported exact KiCad version")
        return _scan_mixed_label_scope(
            root, root_path, project_directory, source_hashes, netlist_sha256, kicad_version
        )
    except (OSError, ValueError, TypeError, KeyError) as exc:
        return (
            MixedLabelScopeCandidate.from_source_evidence(
                MixedLabelScopeIncompleteEvidence(
                    schematic=root_path,
                    expected_schematic_sha256=source_hashes.get(root_path),
                    netlist_sha256=netlist_sha256,
                    kicad_version=kicad_version,
                    issue=f"{type(exc).__name__}: {exc}",
                )
            ),
        )


def _scan_mixed_label_scope(
    root: Path,
    root_path: str,
    project_directory: str,
    source_hashes: SourceHashInventory,
    netlist_sha256: str | None,
    kicad_version: str,
) -> tuple[Candidate, ...]:
    tree = verified_schematic_sources(root, root_path, project_directory, source_hashes)
    files = tree.source_files_by_path
    tree_hash = source_tree_sha256(tree.source_hashes)
    findings: list[Candidate] = []
    by_source: dict[str, tuple[MixedLabelScopeEvidence, ...]] = {}
    for binding in schematic_instance_bindings(tree):
        if binding.source_path not in by_source:
            by_source[binding.source_path] = mixed_label_scope_evidence(
                files[binding.source_path].contents,
                schematic=binding.source_path,
                schematic_sha256=binding.source_sha256,
                tree_sha256=tree_hash,
                sheet_instance_path=binding.sheet_instance_path,
                netlist_sha256=netlist_sha256,
                kicad_version=kicad_version,
            )
        for evidence in by_source[binding.source_path]:
            findings.append(
                MixedLabelScopeCandidate.from_source_evidence(
                    replace(evidence, sheet_instance_path=binding.sheet_instance_path)
                )
            )
    return tuple(findings)
