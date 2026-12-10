"""Source-bound BOM identity diagnosis."""

from __future__ import annotations

import csv
import io
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from .catalog_source_documents import (
    CatalogSourceDocument,
    read_catalog_document,
    require_catalog_document_current,
)
from .contracts import read_model
from .diagnostic_finding_support import BOM_GUIDE, finding
from .diagnostic_input_identity import (
    DiagnosticFileCapture,
    NativeSummaryCapture,
    capture_diagnostic_file,
)
from .diagnostics_models import DiagnosticFinding
from .discovery import load_registry
from .native_project_validation_models import ValidationSummary
from .native_report_parsing import read_netlist_bytes
from .part_catalog_models import PartsCatalog, PartStatus
from .project_configuration_sources import (
    ProjectConfigurationSources,
    capture_project_configuration_by_id,
)


@dataclass(frozen=True, slots=True)
class BomDiagnosticEvaluation:
    """BOM coaching findings paired with the exact catalog bytes they consumed."""

    findings: tuple[DiagnosticFinding, ...]
    parts_catalog: CatalogSourceDocument[PartsCatalog] | None


def evaluate_bom_findings(
    root: Path,
    path: Path,
    *,
    project_configuration_sources: ProjectConfigurationSources | None = None,
    bom_capture: DiagnosticFileCapture | None = None,
    bom_capture_issue: str | None = None,
) -> BomDiagnosticEvaluation:
    """Explain native BOM identity gaps without changing a schematic or catalog."""
    parts_catalog: CatalogSourceDocument[PartsCatalog] | None = None
    try:
        if bom_capture_issue is not None:
            raise ValueError(bom_capture_issue)
        if bom_capture is not None and bom_capture.identity.path != path.absolute():
            raise ValueError("Captured BOM path differs from the selected BOM")
        if project_configuration_sources is None:
            registry = load_registry(root)
            parts_path = registry.catalogs.parts
        else:
            project_configuration_sources.require_current(root, label="BOM diagnosis configuration")
            parts_path = project_configuration_sources.registry.registry.catalogs.parts
        parts_catalog = read_catalog_document(root, parts_path, PartsCatalog)
        parts = {part.id: part for part in parts_catalog.value.parts}
        stream = (
            io.StringIO(bom_capture.content.decode("utf-8-sig"), newline="")
            if bom_capture is not None
            else path.open(newline="", encoding="utf-8-sig")
        )
        with stream:
            reader = csv.DictReader(stream)
            if reader.fieldnames != ["Reference", "Value", "Footprint", "PartID", "DNP"]:
                raise ValueError(
                    "Expected native BOM columns Reference, Value, Footprint, PartID, DNP"
                )
            rows = list(reader)
        if not rows:
            raise ValueError("Native BOM has no fitted components")
        if any(
            None in row or not row["Reference"] or any(value is None for value in row.values())
            for row in rows
        ):
            raise ValueError("Native BOM contains missing or extra cells")
        if project_configuration_sources is not None:
            project_configuration_sources.require_current(
                root,
                label="BOM diagnosis configuration",
            )
    except (OSError, ValueError, csv.Error) as exc:
        return BomDiagnosticEvaluation(
            findings=(
                finding(
                    "BLOCKING",
                    "BOM_INPUT",
                    str(path),
                    str(exc),
                    "Select the native assembly/bom.csv from a successful schematic export.",
                    BOM_GUIDE,
                ),
            ),
            parts_catalog=parts_catalog,
        )
    missing = [row["Reference"] for row in rows if not row["PartID"]]
    unknown = [row["Reference"] for row in rows if row["PartID"] and row["PartID"] not in parts]
    training = [
        row["Reference"]
        for row in rows
        if row["PartID"] in parts and parts[row["PartID"]].status is PartStatus.TRAINING
    ]
    findings: list[DiagnosticFinding] = []
    if missing or unknown:
        observed = f"{len(missing)} missing PART_ID; {len(unknown)} unknown catalog ID"
        examples = ", ".join((missing + unknown)[:8])
        findings.append(
            finding(
                "BLOCKING",
                "BOM_PART_ID",
                str(path),
                f"{observed}; references: {examples}",
                "Assign a stable PART_ID in the schematic for each fitted component and add "
                "reviewed records to catalog/parts.json. Regenerate the native BOM; never hand-edit "
                "the exported CSV.",
                BOM_GUIDE,
            )
        )
    if training:
        findings.append(
            finding(
                "REVIEW",
                "BOM_TRAINING_PART",
                str(path),
                f"{len(training)} references use not-for-manufacture catalog records.",
                "Replace training placeholders with reviewed sourceable parts before release.",
                BOM_GUIDE,
            )
        )
    return BomDiagnosticEvaluation(findings=tuple(findings), parts_catalog=parts_catalog)


def _stale_parts_catalog_finding(
    root: Path,
    document: CatalogSourceDocument[PartsCatalog] | None,
) -> DiagnosticFinding | None:
    if document is None:
        return None
    try:
        require_catalog_document_current(root, document, label="BOM parts catalog")
    except (OSError, ValueError) as exc:
        return finding(
            "BLOCKING",
            "STALE_BOM_CATALOG",
            document.source.path,
            str(exc),
            "Wait for the parts catalog to stabilize, then rerun diagnosis. Review catalog edits separately; this report used a captured older revision.",
            BOM_GUIDE,
        )
    return None


def bom_findings(
    root: Path,
    path: Path,
    *,
    project_configuration_sources: ProjectConfigurationSources | None = None,
) -> list[DiagnosticFinding]:
    """Explain native BOM identity gaps against one fresh, captured parts catalog."""
    evaluation = evaluate_bom_findings(
        root,
        path,
        project_configuration_sources=project_configuration_sources,
    )
    findings = list(evaluation.findings)
    stale = _stale_parts_catalog_finding(root, evaluation.parts_catalog)
    if stale is not None:
        findings.append(stale)
    return findings


def bom_binding_findings(
    root: Path,
    project_id: str,
    bom: Path,
    native_report: Path | None,
    *,
    project_configuration_sources: ProjectConfigurationSources | None = None,
    native_capture: NativeSummaryCapture | None = None,
    bom_capture: DiagnosticFileCapture | None = None,
    bom_capture_issue: str | None = None,
    netlist_capture: DiagnosticFileCapture | None = None,
    netlist_capture_issue: str | None = None,
) -> list[DiagnosticFinding]:
    """Bind BOM rows to a hashed netlist from this project's current native run."""
    if native_report is None:
        return [
            finding(
                "BLOCKING",
                "BOM_BINDING",
                str(bom),
                "No project native report was supplied.",
                "Run native validation for this project and pass its project summary.json "
                "with --native-report alongside --bom.",
                BOM_GUIDE,
            )
        ]
    summary_path = (
        native_capture.path
        if native_capture is not None
        else native_report / "summary.json"
        if native_report.is_dir()
        else native_report
    )
    try:
        from .project_source_hashes import hash_project_sources as hashes

        if bom_capture_issue is not None:
            raise ValueError(bom_capture_issue)
        if bom_capture is not None and bom_capture.identity.path != bom.absolute():
            raise ValueError("Captured BOM path differs from the selected BOM")
        if native_capture is None:
            summary = read_model(summary_path, ValidationSummary)
        elif native_capture.summary is None:
            raise ValueError(native_capture.issue or "Native summary could not be captured")
        else:
            summary = native_capture.summary
        if summary.project_id != project_id:
            raise ValueError(f"Native report belongs to {summary.project_id!r}, not {project_id!r}")
        configuration_sources = project_configuration_sources
        if configuration_sources is None:
            configuration_sources = capture_project_configuration_by_id(root, project_id)
        if configuration_sources.project.id != project_id:
            raise ValueError("Captured project configuration does not match the BOM scope")
        configuration_sources.require_current(root, label="BOM binding configuration")
        config = configuration_sources.config
        scope = summary.checks.get("source_scope")
        if (
            scope is None
            or not scope.source_hashes
            or hashes(root, config.source_roots) != scope.source_hashes
        ):
            raise ValueError("Native report does not match the current declared design files")
        netlist_path = summary_path.parent / "netlist.xml"
        if netlist_capture_issue is not None:
            raise ValueError(netlist_capture_issue)
        if netlist_capture is None:
            netlist_capture = capture_diagnostic_file(netlist_path)
        if summary.artifacts_sha256.get("netlist.xml") != netlist_capture.identity.sha256:
            raise ValueError("Native netlist is missing or differs from the report inventory")
        netlist = read_netlist_bytes(netlist_capture.content)
        tree = ET.fromstring(netlist_capture.content)
        expected_references = {
            component.attrib["ref"]
            for component in tree.findall("./components/comp")
            if not {property_.get("name") for property_ in component.findall("property")}
            & {"exclude_from_bom", "dnp"}
        }
        if bom_capture is None:
            bom_capture = capture_diagnostic_file(bom)
        stream = io.StringIO(bom_capture.content.decode("utf-8-sig"), newline="")
        with stream:
            rows = list(csv.DictReader(stream))
        if not rows:
            raise ValueError("Native BOM has no fitted references")
        references: list[str] = []
        for row in rows:
            reference = row.get("Reference")
            if reference is None or not reference:
                raise ValueError("Native BOM has a missing reference")
            references.append(reference)
        if len(set(references)) != len(references):
            raise ValueError("Native BOM repeats a reference")
        if set(references) != expected_references:
            raise ValueError(
                "BOM fitted-reference coverage differs from this project's netlist; "
                f"missing={sorted(expected_references - set(references))[:8]}, "
                f"extra={sorted(set(references) - expected_references)[:8]}"
            )
        mismatched = [
            str(reference)
            for reference, row in zip(references, rows)
            if (component := netlist.components.get(str(reference))) is None
            or row.get("Value") != component.value
            or row.get("Footprint") != component.footprint
            or (row.get("PartID") or None) != component.part_id
        ]
        if mismatched:
            raise ValueError(
                "BOM rows differ from this project's native netlist: " + ", ".join(mismatched[:8])
            )
        configuration_sources.require_current(root, label="BOM binding configuration")
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        StopIteration,
        csv.Error,
        ET.ParseError,
    ) as exc:
        return [
            finding(
                "BLOCKING",
                "BOM_BINDING",
                str(bom),
                str(exc),
                "Select a fresh BOM from this project's schematic and its matching native "
                "summary. Do not relabel or hand-edit an export from another board.",
                BOM_GUIDE,
            )
        ]
    return []
