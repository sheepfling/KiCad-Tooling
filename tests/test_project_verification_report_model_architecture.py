"""Guard project-verification report ownership and compatibility exports."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo import models, project_verification_report_models
from kicad_tooling.hwrepo.command_evidence_models import CommandEvidence
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.diagnostics_models import DiagnosticFinding, DiagnosticReport
from kicad_tooling.hwrepo.doctor_models import TemplateDoctorReport
from kicad_tooling.hwrepo.electrical_report_models import ElectricalAnalysisReport
from kicad_tooling.hwrepo.governance_lint_models import GovernanceLintReport
from kicad_tooling.hwrepo.native_project_check_models import CheckAllSummary, ProjectCheckSummary
from kicad_tooling.hwrepo.product_models import ProductPolicyReport
from kicad_tooling.hwrepo.project_static_pipeline_models import (
    GenerationReport,
    ProjectStaticPipelineReport,
    ProjectTestsReport,
)
from kicad_tooling.hwrepo.repository_policy_models import RepositoryPolicyReport
from kicad_tooling.hwrepo.source_state_models import (
    CheckoutInputCaptureComparison,
    CheckoutInputCaptureComparisonStatus,
    CheckoutInputCaptureResult,
    CheckoutInputCaptureStatus,
)

pytestmark = [pytest.mark.architecture, pytest.mark.evidence_lint]

_ROOT = Path(__file__).parents[1]
_OWNER = _ROOT / "kicad_tooling/hwrepo/project_verification_report_models.py"


def _imports(path: Path) -> set[str]:
    return {
        node.module
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.ImportFrom)
        and node.module is not None
        and node.module != "__future__"
    }


def test_report_owner_has_only_typed_contract_dependencies() -> None:
    assert len(_OWNER.read_text(encoding="utf-8").splitlines()) < 500
    assert _imports(_OWNER) == {
        "typing",
        "command_evidence_models",
        "design_lint_report_models",
        "diagnostics_models",
        "doctor_models",
        "electrical_report_models",
        "model_primitives",
        "native_project_check_models",
        "project_static_pipeline_models",
        "pydantic",
        "source_state_models",
    }


def test_production_consumers_import_report_from_its_owner() -> None:
    tooling = _ROOT / "kicad_tooling"
    registry = tooling / "hwrepo/models.py"
    violations: list[str] = []

    for path in tooling.rglob("*.py"):
        if path == registry:
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.ImportFrom) or node.module not in {
                "models",
                "hwrepo.models",
                "kicad_tooling.hwrepo.models",
            }:
                continue
            if any(alias.name == "ProjectVerificationReport" for alias in node.names):
                violations.append(f"{path.relative_to(_ROOT)}:{node.lineno}")

    assert not violations, "Import the report from its owner: " + "; ".join(violations)


def test_registry_export_and_nested_lint_report_keep_the_typed_json_contract() -> None:
    report_type = project_verification_report_models.ProjectVerificationReport
    assert models.ProjectVerificationReport is report_type
    assert report_type.model_fields["design_lint"].annotation == DesignLintReport | None

    lint = DesignLintReport(project_id="controller", status="BLOCKED")
    report = report_type(
        project_id="controller",
        depth="portable",
        run_directory="build/verify/controller",
        design_lint=lint,
        status="FAIL",
    )
    assert report_type.model_validate_json(report.model_dump_json()) == report


@pytest.mark.parametrize(
    ("field", "stage_report"),
    (
        (
            "portable",
            ProjectStaticPipelineReport.model_construct(projects=("another-board",), status="FAIL"),
        ),
        (
            "native",
            CheckAllSummary.model_construct(
                schema_version="1",
                projects=(
                    ProjectCheckSummary(
                        id="another-board",
                        status="PASS",
                        summary="build/native/summary.json",
                        summary_sha256="a" * 64,
                    ),
                ),
                status="FAIL",
            ),
        ),
        ("design_lint", DesignLintReport(project_id="another-board", status="PASS")),
        (
            "electrical",
            ElectricalAnalysisReport(project_id="another-board", status="PASS", checks=()),
        ),
        (
            "diagnosis",
            DiagnosticReport(
                project_id="another-board",
                scope="project",
                status="PASS",
                findings=(),
                next_command="Review the project.",
            ),
        ),
    ),
)
def test_report_rejects_stage_evidence_for_a_different_project(
    field: str, stage_report: object
) -> None:
    with pytest.raises(ValidationError, match="selected project"):
        project_verification_report_models.ProjectVerificationReport.model_validate(
            {
                "project_id": "controller",
                "depth": "portable",
                "run_directory": "build/verify/controller",
                "status": "FAIL",
                field: stage_report,
            }
        )


@pytest.mark.parametrize(
    ("field", "stage_report"),
    (
        (
            "portable",
            ProjectStaticPipelineReport.model_construct(projects=("controller",), status="FAIL"),
        ),
        ("doctor", TemplateDoctorReport(native_requested=True, checks=(), status="FAIL")),
        (
            "native",
            CheckAllSummary.model_construct(
                projects=(
                    ProjectCheckSummary(
                        id="controller",
                        status="PASS",
                        summary="build/native/summary.json",
                        summary_sha256="a" * 64,
                    ),
                ),
                status="FAIL",
            ),
        ),
        ("design_lint", DesignLintReport.model_construct(project_id="controller", status="REVIEW")),
        (
            "electrical",
            ElectricalAnalysisReport(project_id="controller", status="FAIL", checks=()),
        ),
        (
            "diagnosis",
            DiagnosticReport(
                project_id="controller",
                scope="project",
                status="NEEDS_WORK",
                findings=(
                    DiagnosticFinding(
                        severity="BLOCKING",
                        code="PROJECT_CONFIG",
                        location="projects/controller/project.json",
                        observed="The project configuration needs repair.",
                        action="Repair the selected project configuration.",
                        guide="docs/workflow/DIAGNOSTICS.md",
                    ),
                ),
                next_command="Review the project.",
            ),
        ),
    ),
)
def test_pass_rejects_nonpassing_stage_reports(field: str, stage_report: object) -> None:
    with pytest.raises(ValidationError, match="PASS cannot include non-PASS stage reports"):
        project_verification_report_models.ProjectVerificationReport.model_validate(
            {
                "project_id": "controller",
                "depth": "portable",
                "run_directory": "build/verify/controller",
                "status": "PASS",
                field: stage_report,
            }
        )


def _stable_portable_report() -> ProjectStaticPipelineReport:
    source = CheckoutInputCaptureResult(
        status=CheckoutInputCaptureStatus.CAPTURED,
        file_count=1,
        inventory_sha256="a" * 64,
    )
    comparison = CheckoutInputCaptureComparison(
        before=source,
        after=source,
        status=CheckoutInputCaptureComparisonStatus.STABLE,
    )
    return ProjectStaticPipelineReport(
        status="PASS",
        projects=("controller",),
        registry=GovernanceLintReport(projects=("controller",), issues=(), status="PASS"),
        repository=RepositoryPolicyReport(status="PASS", issues=()),
        product=ProductPolicyReport(status="PASS", products=(), open_items={}, issues=()),
        generation=GenerationReport(status="PASS", issues=()),
        project_tests=ProjectTestsReport(status="PASS", commands={}),
        source_capture=comparison,
    )


def _native_summary() -> CheckAllSummary:
    return CheckAllSummary(
        governance=GovernanceLintReport(projects=("controller",), issues=(), status="PASS"),
        repository=RepositoryPolicyReport(status="PASS", issues=()),
        product_policy=ProductPolicyReport(status="PASS", products=(), open_items={}, issues=()),
        projects=(
            ProjectCheckSummary(
                id="controller",
                status="PASS",
                summary="build/native/controller/summary.json",
                summary_sha256="b" * 64,
            ),
        ),
        status="PASS",
    )


def _successful_command() -> CommandEvidence:
    return CommandEvidence(
        argv=("python",),
        started_utc="2026-12-05T08:00:00Z",
        returncode=0,
    )


def _schema_two_pass_report(
    *, depth: str = "portable", runner: str = "none"
) -> project_verification_report_models.ProjectVerificationReport:
    native_depth = depth in {"native", "electrical"}
    container = runner == "container"
    doctor = (
        TemplateDoctorReport(
            native_requested=True,
            electrical_requested=depth == "electrical",
            checks=(),
            status="PASS",
        )
        if native_depth
        else None
    )
    electrical = (
        ElectricalAnalysisReport(
            project_id="controller",
            status="PASS",
            checks=(),
        )
        if depth == "electrical"
        else None
    )
    return project_verification_report_models.ProjectVerificationReport(
        schema_version="2",
        project_id="controller",
        depth=depth,  # type: ignore[arg-type]
        runner=runner,  # type: ignore[arg-type]
        run_directory="build/verify/controller",
        portable=_stable_portable_report(),
        doctor=doctor,
        dependency_command=_successful_command() if container else None,
        native_command=_successful_command() if container else None,
        native=_native_summary() if native_depth else None,
        electrical=electrical,
        status="PASS",
    )


@pytest.mark.parametrize(
    ("depth", "runner"),
    (("portable", "none"), ("native", "local"), ("native", "container"), ("electrical", "local")),
)
def test_schema_two_pass_round_trips_complete_selected_depth_evidence(
    depth: str, runner: str
) -> None:
    report = _schema_two_pass_report(depth=depth, runner=runner)

    assert (
        project_verification_report_models.ProjectVerificationReport.model_validate_json(
            report.model_dump_json()
        )
        == report
    )


def test_schema_one_remains_readable_without_stage_evidence() -> None:
    legacy = project_verification_report_models.ProjectVerificationReport(
        schema_version="1",
        project_id="controller",
        depth="native",
        status="PASS",
        run_directory="build/verify/controller",
    )

    assert legacy.status == "PASS"


def test_schema_two_fail_rejects_complete_passing_depth_evidence() -> None:
    values = _schema_two_pass_report().model_dump(mode="python")
    values["status"] = "FAIL"

    with pytest.raises(ValidationError, match="FAIL requires incomplete or failing"):
        project_verification_report_models.ProjectVerificationReport.model_validate(values)


def test_schema_two_fail_accepts_a_failed_required_child_report() -> None:
    values = _schema_two_pass_report().model_dump(mode="python")
    portable = values["portable"]
    assert isinstance(portable, dict)
    portable["status"] = "FAIL"
    portable["registry"]["status"] = "FAIL"
    portable["registry"]["issues"] = ("Project policy check failed",)
    values["status"] = "FAIL"

    validated = project_verification_report_models.ProjectVerificationReport.model_validate(values)

    assert validated.status == "FAIL"
    assert validated.portable is not None
    assert validated.portable.registry.status == "FAIL"


def test_schema_two_fail_cannot_carry_error_detail() -> None:
    values = _schema_two_pass_report().model_dump(mode="python")
    values.update(status="FAIL", error="Runner crashed")

    with pytest.raises(ValidationError, match="FAIL cannot carry error detail"):
        project_verification_report_models.ProjectVerificationReport.model_validate(values)


@pytest.mark.parametrize(
    ("depth", "runner", "mutation", "message"),
    (
        ("portable", "none", lambda value: value.update(portable=None), "passing portable report"),
        (
            "portable",
            "none",
            lambda value: value["portable"].update(source_capture=None),
            "stable checkout evidence",
        ),
        ("native", "local", lambda value: value.update(doctor=None), "passing doctor evidence"),
        ("native", "local", lambda value: value.update(native=None), "passing native summary"),
        ("native", "local", lambda value: value.update(runner="none"), "selected runner"),
        (
            "native",
            "container",
            lambda value: value["native_command"].update(returncode=124),
            "successful command evidence",
        ),
        (
            "electrical",
            "local",
            lambda value: value.update(electrical=None),
            "passing electrical evidence",
        ),
        (
            "native",
            "local",
            lambda value: value["doctor"].update(electrical_requested=True),
            "differs from the selected depth",
        ),
    ),
)
def test_schema_two_pass_rejects_missing_or_mismatched_depth_evidence(
    depth: str, runner: str, mutation: object, message: str
) -> None:
    values = _schema_two_pass_report(depth=depth, runner=runner).model_dump(mode="python")
    mutation(values)  # type: ignore[operator]

    with pytest.raises(ValidationError, match=message):
        project_verification_report_models.ProjectVerificationReport.model_validate(values)


def test_schema_two_error_requires_retained_detail() -> None:
    with pytest.raises(ValidationError, match="require a non-empty error detail"):
        project_verification_report_models.ProjectVerificationReport(
            schema_version="2",
            project_id="controller",
            depth="portable",
            status="ERROR",
            run_directory="build/verify/controller",
        )
