"""Guard typed diagnostic requests and their adapter routes."""

from __future__ import annotations

import ast
import json
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.diagnostic_journal import DiagnosticJournal
from kicad_tooling.hwrepo.diagnostic_journal_models import DiagnosticJournalMetadata
from kicad_tooling.hwrepo.diagnostic_operation_models import (
    ImportDiagnosticRequest,
    ProjectDiagnosticRequest,
    ProjectRescueRequest,
)
from kicad_tooling.hwrepo.diagnostics import diagnose_import_request, diagnose_project_request
from kicad_tooling.hwrepo.diagnostics_models import DiagnosticFinding, DiagnosticReport
from kicad_tooling.hwrepo.rescue import rescue_project_request

pytestmark = pytest.mark.architecture

_ROOT = Path(__file__).parents[1]


def _function(path: Path, name: str) -> ast.FunctionDef:
    return next(
        node
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.FunctionDef) and node.name == name
    )


def _calls(function: ast.FunctionDef) -> set[str]:
    return {
        node.func.id if isinstance(node.func, ast.Name) else node.func.attr
        for node in ast.walk(function)
        if isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute))
    }


def test_requests_are_strict_and_bind_evidence_to_the_selected_project() -> None:
    with pytest.raises(ValidationError):
        ImportDiagnosticRequest.model_validate(
            {
                "source": "incoming/controller.kicad_pro",
                "project_id": "controller",
                "toolchain_id": "kicad-10",
                "bypass": True,
            }
        )
    with pytest.raises(ValidationError):
        ProjectRescueRequest.model_validate({"project_id": "controller", "full_gate": True})
    with pytest.raises(ValidationError, match="requires the selected project's native_report"):
        ProjectDiagnosticRequest(project_id="controller", bom=Path("build/bom.csv"))

    with pytest.raises(ValidationError):
        ProjectDiagnosticRequest.model_validate(
            {
                "project_id": "controller",
                "portable_report": {"projects": ["controller"], "status": "PASS"},
            }
        )


def test_diagnostic_requests_preserve_raw_project_and_toolchain_selectors() -> None:
    project = ProjectDiagnosticRequest(project_id="../controller")
    imported = ImportDiagnosticRequest(
        source=Path("incoming/controller.kicad_pro"),
        project_id="controller/other",
        toolchain_id="kicad 10",
    )
    rescue = ProjectRescueRequest(project_id="team/controller")

    assert project.project_id == "../controller"
    assert imported.project_id == "controller/other"
    assert imported.toolchain_id == "kicad 10"
    assert rescue.project_id == "team/controller"


def test_diagnostic_journal_sanitizes_selector_path_and_preserves_raw_scope() -> None:
    with TemporaryDirectory(prefix="diagnostic-invalid-id-") as temporary:
        root = Path(temporary)
        journal = DiagnosticJournal(root, "../controller")
        metadata = DiagnosticJournalMetadata.model_validate_json(
            (journal.directory / "run.json").read_text(encoding="utf-8")
        )
        assert metadata.project_id == "../controller"
        assert journal.directory.parent == (root / "build/diagnostics").resolve()
        assert journal.directory.name.startswith("---controller-")


def test_diagnostic_operations_reject_a_receipt_for_another_scope() -> None:
    with TemporaryDirectory(prefix="diagnostic-operation-scope-") as temporary:
        root = Path(temporary)
        journal = DiagnosticJournal(root, "another-project")

        with pytest.raises(ValueError, match="receipt scope"):
            diagnose_import_request(
                root,
                ImportDiagnosticRequest(
                    source=root / "incoming.kicad_pro",
                    project_id="controller",
                    toolchain_id="kicad-10",
                ),
                journal,
            )
        with pytest.raises(ValueError, match="receipt scope"):
            diagnose_project_request(
                root, ProjectDiagnosticRequest(project_id="controller"), journal
            )
        with pytest.raises(ValueError, match="receipt scope"):
            rescue_project_request(root, ProjectRescueRequest(project_id="controller"), journal)

        with TemporaryDirectory(prefix="diagnostic-operation-other-root-") as other_temporary:
            other_root = Path(other_temporary)
            other_journal = DiagnosticJournal(other_root, "controller")
            with pytest.raises(ValueError, match="receipt scope"):
                diagnose_project_request(
                    root,
                    ProjectDiagnosticRequest(project_id="controller"),
                    other_journal,
                )


def test_diagnostic_journal_metadata_is_typed_and_preserves_its_wire_shape() -> None:
    with TemporaryDirectory(prefix="diagnostic-journal-metadata-") as temporary:
        root = Path(temporary)
        journal = DiagnosticJournal(root, "controller")
        metadata_path = journal.directory / "run.json"
        initial = json.loads(metadata_path.read_text(encoding="utf-8"))
        parsed = DiagnosticJournalMetadata.model_validate_json(
            metadata_path.read_text(encoding="utf-8")
        )

        assert set(initial) == {
            "schema_version",
            "project_id",
            "root",
            "started_utc",
            "python",
            "executable",
            "platform",
            "status",
        }
        assert parsed.status == "RUNNING"
        assert parsed.root == root.resolve()
        assert parsed.root.is_absolute()
        assert parsed.started_utc.utcoffset() == timedelta(0)
        assert parsed.elapsed_seconds is None
        assert parsed.model_dump(mode="json", exclude_none=True) == initial

        with pytest.raises(ValidationError):
            DiagnosticJournalMetadata.model_validate_json(
                json.dumps({**initial, "root": "relative/project"})
            )
        with pytest.raises(ValidationError):
            DiagnosticJournalMetadata.model_validate_json(
                json.dumps({**initial, "started_utc": "2026-11-10T09:00:00"})
            )
        with pytest.raises(ValidationError):
            DiagnosticJournalMetadata.model_validate_json(
                json.dumps({**initial, "started_utc": "2026-11-10T10:00:00+01:00"})
            )

        report = DiagnosticReport(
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
            next_command="Review the project findings.",
        )
        journal.finish(report, "Review the project findings.", report.status)

        completed = json.loads(metadata_path.read_text(encoding="utf-8"))
        completed_model = DiagnosticJournalMetadata.model_validate_json(
            metadata_path.read_text(encoding="utf-8")
        )
        assert completed_model.status == "NEEDS_WORK"
        assert completed_model.elapsed_seconds is not None
        assert completed_model.elapsed_seconds >= 0
        assert set(completed) == set(initial) | {"elapsed_seconds"}
        with pytest.raises(ValidationError):
            DiagnosticJournalMetadata.model_validate({**completed, "extra": "unknown"})


def test_cli_mcp_and_composed_services_build_typed_diagnostic_requests() -> None:
    cli = _ROOT / "kicad_tooling/template.py"
    workflow = _ROOT / "kicad_tooling/hwrepo/mcp_workflow.py"
    verification = _ROOT / "kicad_tooling/hwrepo/project_verification.py"
    import_review = _ROOT / "kicad_tooling/hwrepo/import_review.py"

    cli_calls = _calls(_function(cli, "main"))
    assert {
        "diagnose_import_request",
        "diagnose_project_request",
        "rescue_project_request",
        "ImportDiagnosticRequest",
        "ProjectDiagnosticRequest",
        "ProjectRescueRequest",
    } <= cli_calls

    assert {"diagnose_import_request", "ImportDiagnosticRequest"} <= _calls(
        _function(workflow, "diagnose_import")
    )
    assert {"diagnose_project_request", "ProjectDiagnosticRequest"} <= _calls(
        _function(workflow, "diagnose_project")
    )
    assert {"rescue_project_request", "ProjectRescueRequest"} <= _calls(
        _function(workflow, "rescue_project")
    )
    assert {"rescue_project_request", "ProjectRescueRequest"} <= _calls(
        _function(_ROOT / "kicad_tooling/hwrepo/rescue.py", "rescue_project")
    )
    assert {"diagnose_project_request", "ProjectDiagnosticRequest"} <= _calls(
        _function(verification, "diagnose")
    )
    assert {"diagnose_import_request", "ImportDiagnosticRequest"} <= _calls(
        _function(import_review, "_snapshot")
    )


def test_request_and_response_owners_remain_below_review_limits() -> None:
    for relative in (
        "kicad_tooling/hwrepo/diagnostic_journal_models.py",
        "kicad_tooling/hwrepo/diagnostic_input_identity.py",
        "kicad_tooling/hwrepo/diagnostic_input_identity_models.py",
        "kicad_tooling/hwrepo/diagnostic_operation_models.py",
        "kicad_tooling/hwrepo/diagnostics_models.py",
        "kicad_tooling/hwrepo/diagnostic_reporting.py",
    ):
        path = _ROOT / relative
        assert len(path.read_text(encoding="utf-8").splitlines()) < 500


def test_diagnostic_report_formatter_owns_only_typed_report_rendering() -> None:
    path = _ROOT / "kicad_tooling/hwrepo/diagnostic_reporting.py"
    modules = {
        node.module
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.ImportFrom) and node.module is not None
    }

    assert modules == {"__future__", "pathlib", "typing", "diagnostics_models"}
