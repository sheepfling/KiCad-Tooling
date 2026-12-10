"""Native checks for selected KiCad projects with retained typed evidence."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from .contracts import write_model
from .design_lint_inspection_models import DesignLintInspectionRequest
from .design_lint_project_inspection import inspect_design_lint_request
from .discovery import load_config, load_registry
from .evidence import digest
from .governance_lint import lint
from .native_project_check_models import (
    CheckAllSummary,
    NativeProjectCheckRequest,
    ProjectCheckSummary,
)
from .native_project_validation import validate_project
from .native_project_validation_models import CheckEvidence, NativeProjectValidationRequest
from .product import check as check_product
from .project_configuration_sources import (
    ProjectConfigurationSources,
    capture_project_configuration_by_manifest,
)
from .project_models import ProjectKind, ProjectRecord
from .repository import check_repository


def selected_projects(root: Path, requested: Sequence[str] | None) -> tuple[ProjectRecord, ...]:
    registry = load_registry(root)
    available = {project.id: project for project in registry.projects}
    identifiers = tuple(available) if requested is None else tuple(requested)
    unknown = [identifier for identifier in identifiers if identifier not in available]
    if unknown:
        raise ValueError(f"Unknown project ids: {unknown}")
    return tuple(available[identifier] for identifier in identifiers)


def run_native_project_check(
    root: Path,
    request: NativeProjectCheckRequest,
    *,
    project_configuration_sources: ProjectConfigurationSources | None = None,
) -> CheckAllSummary:
    """Run native checks for the authored selection and save its report artifacts."""
    root = root.resolve()
    if project_configuration_sources is not None and request.project_ids != (
        project_configuration_sources.project.id,
    ):
        raise ValueError("A shared project configuration requires a single matching project ID")
    output = request.output
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite retained evidence: {output}")
    output.mkdir(parents=True)
    requested = request.project_ids
    governance = lint(root, requested)
    repository = check_repository(root, requested)
    product_policy = check_product(root, selected_project_ids=requested)
    rows: list[ProjectCheckSummary] = []
    if (
        governance.status == "PASS"
        and repository.status == "PASS"
        and product_policy.status == "PASS"
    ):
        captures: list[ProjectConfigurationSources] = []
        for project in selected_projects(root, requested):
            if project_configuration_sources is not None:
                configuration_sources = project_configuration_sources
                if configuration_sources.entry.source.path != Path(project.config).as_posix():
                    raise ValueError("Selected native project differs from its captured manifest")
            else:
                try:
                    configuration_sources = capture_project_configuration_by_manifest(
                        root,
                        project.config,
                    )
                except (OSError, ValueError):
                    configuration_sources = None
            if configuration_sources is not None:
                configuration_sources.require_current(root, label="Native project check")
                captures.append(configuration_sources)
            report = validate_project(
                root,
                NativeProjectValidationRequest(
                    output=output / project.id,
                    cli=request.cli,
                    config_path=Path(project.config),
                ),
                project_configuration_sources=configuration_sources,
            )
            config = configuration_sources.config if configuration_sources is not None else None
            if config is None:
                try:
                    config = load_config(root, project.config)
                except (OSError, ValueError):
                    config = None  # validate retained the malformed-input finding.
            if config is not None and config.kind in {ProjectKind.PCB, ProjectKind.SCHEMATIC}:
                project_output = output / project.id
                lint_report = inspect_design_lint_request(
                    root,
                    DesignLintInspectionRequest(
                        project_id=project.id,
                        native_summary=project_output / "summary.json",
                    ),
                    project_configuration_sources=configuration_sources,
                )
                lint_path = project_output / "design-lint.json"
                write_model(lint_path, lint_report)
                report = report.model_copy(
                    update={
                        "checks": {
                            **report.checks,
                            "design_lint": CheckEvidence(
                                status="PASS" if lint_report.status == "PASS" else "FAIL",
                                error=(
                                    None
                                    if lint_report.status == "PASS"
                                    else f"Design lint {lint_report.status}; inspect design-lint.json"
                                ),
                                findings=sum(
                                    item.disposition == "OPEN" for item in lint_report.findings
                                ),
                                files=("design-lint.json",),
                            ),
                        },
                        "status": "FAIL" if lint_report.status != "PASS" else report.status,
                        "artifacts_sha256": {
                            **report.artifacts_sha256,
                            "design-lint.json": digest(lint_path),
                        },
                    }
                )
                write_model(project_output / "summary.json", report)
            rows.append(
                ProjectCheckSummary(
                    id=project.id,
                    status=report.status,
                    summary=f"{project.id}/summary.json",
                    summary_sha256=digest(output / project.id / "summary.json"),
                )
            )
            if configuration_sources is not None:
                configuration_sources.require_current(root, label="Native project check")
        for configuration_sources in captures:
            configuration_sources.require_current(root, label="Native project check")
    result = CheckAllSummary(
        governance=governance,
        repository=repository,
        product_policy=product_policy,
        projects=tuple(rows),
        status=(
            "PASS"
            if governance.status == "PASS" and rows and all(row.status == "PASS" for row in rows)
            else "FAIL"
        ),
    )
    write_model(output / "summary.json", result)
    return result
