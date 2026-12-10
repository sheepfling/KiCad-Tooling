"""Stable file capture and provenance assembly for project diagnosis receipts."""

from __future__ import annotations

import os
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from .catalog_source_documents import CatalogSourceDocument, require_catalog_document_current
from .content_digest import digest_bytes
from .contracts import parse_model_text, read_regular_bytes
from .diagnostic_input_identity_models import (
    DiagnosticInputFileIdentity,
    InputCaptureState,
    ProjectDiagnosticConfigurationIdentity,
    ProjectDiagnosticInputIdentityManifest,
)
from .diagnostics_models import DiagnosticFinding
from .native_project_validation_models import ValidationSummary
from .part_catalog_models import PartsCatalog
from .project_configuration_sources import ProjectConfigurationSources
from .project_static_pipeline import ProjectStaticPipelineCapture


@dataclass(frozen=True, slots=True)
class DiagnosticFileCapture:
    """Exact stable bytes and path identity for one diagnostic input file."""

    identity: DiagnosticInputFileIdentity
    content: bytes

    def require_current(self) -> None:
        """Require the selected regular file to retain the captured bytes."""
        current, _ = read_regular_bytes(self.identity.path)
        if digest_bytes(current) != self.identity.sha256:
            raise ValueError(f"Diagnostic input changed during operation: {self.identity.path}")


@dataclass(frozen=True, slots=True)
class NativeSummaryCapture:
    """Parsed native summary paired with its exact source bytes, or a typed capture failure."""

    path: Path
    file: DiagnosticFileCapture | None
    summary: ValidationSummary | None
    issue: str | None
    consumed_artifacts: tuple[DiagnosticFileCapture, ...] = ()
    artifact_issues: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ProjectDiagnosticInputCloseout:
    """Source-freshness findings and the persisted identity manifest for one diagnosis."""

    findings: tuple[DiagnosticFinding, ...]
    manifest: ProjectDiagnosticInputIdentityManifest


def absolute_lexical_path(path: Path) -> Path:
    """Make a path absolute without following a selected final-component symlink."""
    return Path(os.path.abspath(path))


def capture_diagnostic_file(path: Path) -> DiagnosticFileCapture:
    """Capture one regular file and retain its exact bytes and digest."""
    absolute = absolute_lexical_path(path)
    captured, _ = read_regular_bytes(absolute)
    return DiagnosticFileCapture(
        identity=DiagnosticInputFileIdentity(
            path=absolute,
            sha256=digest_bytes(captured),
        ),
        content=captured,
    )


def capture_native_summary(path: Path) -> NativeSummaryCapture:
    """Capture and parse the selected summary once for all diagnosis consumers."""
    summary_path = path / "summary.json" if path.is_dir() else path
    absolute = absolute_lexical_path(summary_path)
    captured: DiagnosticFileCapture | None = None
    try:
        captured = capture_diagnostic_file(absolute)
        summary = parse_model_text(captured.content.decode("utf-8"), ValidationSummary)
    except (OSError, UnicodeError, ValueError, TypeError) as exc:
        return NativeSummaryCapture(
            path=absolute,
            file=captured,
            summary=None,
            issue=f"{type(exc).__name__}: {exc}",
        )
    consumed: list[DiagnosticFileCapture] = []
    artifact_issues: list[str] = []
    for name, check in summary.checks.items():
        if name not in {"erc", "drc"} or check.status == "PASS":
            continue
        artifact_path = absolute.parent / f"{name}.json"
        try:
            consumed.append(capture_diagnostic_file(artifact_path))
        except (OSError, ValueError) as exc:
            artifact_issues.append(f"{artifact_path}: {type(exc).__name__}: {exc}")
    return NativeSummaryCapture(
        path=absolute,
        file=captured,
        summary=summary,
        issue=None,
        consumed_artifacts=tuple(consumed),
        artifact_issues=tuple(artifact_issues),
    )


def project_diagnostic_configuration_identity(
    root: Path,
    sources: ProjectConfigurationSources,
) -> ProjectDiagnosticConfigurationIdentity:
    """Persist every source role checked by the selected project configuration route."""
    root = root.resolve()
    discovery = sources.registry.discovery
    layout = discovery.repository_configuration
    return ProjectDiagnosticConfigurationIdentity(
        project=sources.identity,
        discovery_policy=DiagnosticInputFileIdentity(
            path=root / discovery.source.path,
            sha256=discovery.source.sha256,
        ),
        repository_layout_state=layout.source.state,
        repository_layout=(
            None
            if layout.source.sha256 is None
            else DiagnosticInputFileIdentity(
                path=root / layout.source.path,
                sha256=layout.source.sha256,
            )
        ),
    )


def closeout_project_diagnostic_inputs(
    *,
    root: Path,
    project_id: str,
    configuration_sources: ProjectConfigurationSources | None,
    portable_capture: ProjectStaticPipelineCapture | None,
    native_capture: NativeSummaryCapture | None,
    netlist_capture: DiagnosticFileCapture | None,
    netlist_capture_issue: str | None,
    bom_capture: DiagnosticFileCapture | None,
    bom_capture_issue: str | None,
    parts_catalog: CatalogSourceDocument[PartsCatalog] | None,
    native_report_provided: bool,
    bom_provided: bool,
    existing_findings: Sequence[DiagnosticFinding],
    checks_guide: str,
    bom_guide: str,
) -> ProjectDiagnosticInputCloseout:
    """Recheck captured inputs and assemble provenance without granting approval authority."""
    root = root.resolve()
    findings: list[DiagnosticFinding] = []

    def add_freshness_finding(
        code: str,
        location: str,
        observed: str,
        action: str,
        guide: str,
    ) -> None:
        if any(
            row.code == code and row.location == location for row in (*existing_findings, *findings)
        ):
            return
        findings.append(
            DiagnosticFinding(
                severity="BLOCKING",
                code=code,
                location=location,
                observed=observed,
                action=action,
                guide=guide,
            )
        )

    if configuration_sources is not None:
        try:
            configuration_sources.require_current(root, label="Project diagnosis configuration")
        except (OSError, ValueError) as exc:
            add_freshness_finding(
                "STALE_CONFIGURATION",
                "project/catalog",
                str(exc),
                "Wait for the registry, selected manifest, checks contract, and toolchain catalog to stabilize, then rerun diagnosis.",
                checks_guide,
            )
    if portable_capture is not None:
        try:
            portable_capture.require_current(root)
        except (OSError, ValueError) as exc:
            add_freshness_finding(
                "STALE_PORTABLE_REPORT",
                "repository",
                str(exc),
                "Rerun the portable project checks against one stable checkout snapshot before using this report for repair guidance.",
                checks_guide,
            )
    if native_capture is not None and native_capture.file is not None:
        try:
            native_capture.file.require_current()
        except (OSError, ValueError) as exc:
            add_freshness_finding(
                "STALE_NATIVE_REPORT",
                str(native_capture.path),
                str(exc),
                "Capture one stable native summary and rerun diagnosis before using its guidance.",
                checks_guide,
            )
        for artifact in native_capture.consumed_artifacts:
            try:
                artifact.require_current()
            except (OSError, ValueError) as exc:
                add_freshness_finding(
                    "STALE_NATIVE_REPORT",
                    str(artifact.identity.path),
                    str(exc),
                    "Capture one stable native report and rerun diagnosis before using its guidance.",
                    checks_guide,
                )
    if netlist_capture is not None:
        try:
            netlist_capture.require_current()
        except (OSError, ValueError) as exc:
            add_freshness_finding(
                "STALE_NATIVE_REPORT",
                str(netlist_capture.identity.path),
                str(exc),
                "Capture one stable native report and rerun diagnosis before using its BOM binding.",
                checks_guide,
            )
    if bom_capture is not None:
        try:
            bom_capture.require_current()
        except (OSError, ValueError) as exc:
            add_freshness_finding(
                "STALE_BOM_INPUT",
                str(bom_capture.identity.path),
                str(exc),
                "Keep the exported BOM stable and rerun diagnosis against the same native report.",
                bom_guide,
            )
    if parts_catalog is not None:
        try:
            require_catalog_document_current(root, parts_catalog, label="BOM parts catalog")
        except (OSError, ValueError) as exc:
            add_freshness_finding(
                "STALE_BOM_CATALOG",
                parts_catalog.source.path,
                str(exc),
                "Wait for the parts catalog to stabilize, then rerun diagnosis. Review catalog edits separately.",
                bom_guide,
            )

    all_findings = (*existing_findings, *findings)
    finding_codes = {row.code for row in all_findings}
    summary = None if native_capture is None else native_capture.summary
    native_file = (
        None
        if native_capture is None or native_capture.file is None
        else native_capture.file.identity
    )
    source_scope = None if summary is None else summary.checks.get("source_scope")
    catalog = None
    if parts_catalog is not None:
        catalog = DiagnosticInputFileIdentity(
            path=(root / parts_catalog.source.path).resolve(),
            sha256=parts_catalog.source.sha256,
        )
    configuration = None
    configuration_identity_issue = None
    if configuration_sources is not None:
        try:
            configuration = project_diagnostic_configuration_identity(root, configuration_sources)
        except (OSError, ValueError) as exc:
            configuration_identity_issue = f"Configuration identity unavailable: {exc}"
    configuration_state: InputCaptureState = (
        "UNAVAILABLE"
        if configuration is None
        else "STALE"
        if "STALE_CONFIGURATION" in finding_codes
        else "CAPTURED"
    )
    portable_state: InputCaptureState = (
        "UNAVAILABLE"
        if portable_capture is None
        else "STALE"
        if "STALE_PORTABLE_REPORT" in finding_codes or not portable_capture.source_stable
        else "CAPTURED"
    )
    native_state: InputCaptureState = (
        "NOT_PROVIDED"
        if not native_report_provided
        else "UNAVAILABLE"
        if native_capture is None or native_capture.file is None
        else "STALE"
        if "STALE_NATIVE_REPORT" in finding_codes
        else "CAPTURED"
    )
    bom_state: InputCaptureState = (
        "NOT_PROVIDED"
        if not bom_provided
        else "UNAVAILABLE"
        if bom_capture is None
        else "STALE"
        if "STALE_BOM_INPUT" in finding_codes
        else "CAPTURED"
    )
    netlist_state: InputCaptureState = (
        "NOT_PROVIDED"
        if not bom_provided
        else "UNAVAILABLE"
        if netlist_capture is None
        else "STALE"
        if any(
            row.code == "STALE_NATIVE_REPORT" and row.location == str(netlist_capture.identity.path)
            for row in all_findings
        )
        else "CAPTURED"
    )
    parts_catalog_state: InputCaptureState = (
        "NOT_PROVIDED"
        if not bom_provided
        else "UNAVAILABLE"
        if parts_catalog is None
        else "STALE"
        if "STALE_BOM_CATALOG" in finding_codes
        else "CAPTURED"
    )
    identity_codes = {
        "DISCOVERY",
        "PORTABLE_CAPTURE",
        "STALE_PORTABLE_REPORT",
        "STALE_CONFIGURATION",
        "NATIVE_REPORT",
        "NATIVE_SOURCE",
        "STALE_NATIVE_REPORT",
        "BOM_INPUT",
        "BOM_BINDING",
        "STALE_BOM_INPUT",
        "STALE_BOM_CATALOG",
    }
    identity_issues = tuple(
        f"{row.code}: {row.observed}" for row in all_findings if row.code in identity_codes
    )
    if native_capture is not None and native_capture.issue is not None:
        identity_issues += (f"Native summary parse/capture: {native_capture.issue}",)
    if native_capture is not None:
        identity_issues += native_capture.artifact_issues
    if bom_capture_issue is not None:
        identity_issues += (f"BOM capture: {bom_capture_issue}",)
    if netlist_capture_issue is not None:
        identity_issues += (f"Netlist capture: {netlist_capture_issue}",)
    if configuration_identity_issue is not None:
        identity_issues += (configuration_identity_issue,)
    for state, label in (
        (configuration_state, "configuration"),
        (portable_state, "portable checkout"),
        (native_state, "native summary"),
        (netlist_state, "native netlist"),
        (bom_state, "BOM"),
        (parts_catalog_state, "parts catalog"),
    ):
        if state == "UNAVAILABLE" and not any(
            label.casefold() in issue.casefold() for issue in identity_issues
        ):
            identity_issues += (f"{label.capitalize()} identity is unavailable.",)
    states = (
        configuration_state,
        portable_state,
        native_state,
        netlist_state,
        bom_state,
        parts_catalog_state,
    )
    closeout_state = (
        "STALE"
        if any(state == "STALE" for state in states)
        else "INCOMPLETE"
        if any(state == "UNAVAILABLE" for state in states) or identity_issues
        else "CURRENT"
    )
    manifest = ProjectDiagnosticInputIdentityManifest(
        project_id=project_id,
        root=root.resolve(),
        configuration_state=configuration_state,
        configuration=configuration,
        portable_state=portable_state,
        portable_source_stable=None if portable_capture is None else portable_capture.source_stable,
        checkout_source_hashes=({} if portable_capture is None else portable_capture.source_hashes),
        native_state=native_state,
        native_summary=native_file,
        native_project_id=None if summary is None else summary.project_id,
        native_source_hashes={} if source_scope is None else source_scope.source_hashes,
        native_declared_artifacts_sha256=({} if summary is None else summary.artifacts_sha256),
        native_consumed_artifacts=(
            ()
            if native_capture is None
            else tuple(item.identity for item in native_capture.consumed_artifacts)
        ),
        netlist_state=netlist_state,
        netlist_input=None if netlist_capture is None else netlist_capture.identity,
        bom_state=bom_state,
        bom_input=None if bom_capture is None else bom_capture.identity,
        parts_catalog_state=parts_catalog_state,
        parts_catalog=catalog,
        closeout_state=closeout_state,
        closeout_issues=identity_issues,
    )
    return ProjectDiagnosticInputCloseout(findings=tuple(findings), manifest=manifest)


__all__ = [
    "DiagnosticFileCapture",
    "NativeSummaryCapture",
    "capture_diagnostic_file",
    "capture_native_summary",
    "closeout_project_diagnostic_inputs",
    "project_diagnostic_configuration_identity",
]
