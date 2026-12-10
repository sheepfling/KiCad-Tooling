"""Guard import-review freshness ownership and staged receipt publication."""

from __future__ import annotations

import ast
from dataclasses import is_dataclass
from pathlib import Path
from typing import get_type_hints

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.diagnostics_models import DiagnosticFinding, DiagnosticReport
from kicad_tooling.hwrepo.import_review import ImportReviewFreshnessEvidence
from kicad_tooling.hwrepo.import_review_models import ImportReviewReport
from kicad_tooling.hwrepo.project_models import ProjectImportReport

pytestmark = pytest.mark.architecture

_ROOT = Path(__file__).parents[1]
_PACKAGE = _ROOT / "kicad_tooling/hwrepo"


def _function(tree: ast.Module, name: str) -> ast.FunctionDef:
    return next(
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name
    )


def test_import_review_captures_typed_freshness_and_publishes_staged_files() -> None:
    source = _PACKAGE / "import_review.py"
    lines = source.read_text(encoding="utf-8").splitlines()
    tree = ast.parse("\n".join(lines), filename=source.as_posix())
    assert len(lines) < 500

    assert is_dataclass(ImportReviewFreshnessEvidence)
    assert ImportReviewFreshnessEvidence.__dataclass_params__.frozen
    fields = get_type_hints(ImportReviewFreshnessEvidence, include_extras=True)
    assert fields["root"] == Path
    assert fields["report"] is ImportReviewReport
    assert get_type_hints(ImportReviewFreshnessEvidence.verify)["return"] is type(None)

    builder = _function(tree, "build_import_review")
    calls = {
        node.func.id if isinstance(node.func, ast.Name) else node.func.attr
        for node in ast.walk(builder)
        if isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute))
    }
    assert {
        "ImportReviewFreshnessEvidence",
        "staged_source_bound_receipt",
        "verify",
        "write_model",
    } <= calls

    writes = [
        node
        for node in ast.walk(builder)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "write_text"
    ]
    assert len(writes) == 1
    assert isinstance(writes[0].func.value, ast.Name)
    assert writes[0].func.value.id == "index"
    report_writes = [
        node
        for node in ast.walk(builder)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "write_model"
    ]
    assert len(report_writes) == 1
    assert ast.unparse(report_writes[0].args[0]) == (
        "publication.staging_directory / 'review.json'"
    )


def test_saved_import_review_status_matches_source_preview_and_diagnosis() -> None:
    blocker = DiagnosticFinding(
        severity="BLOCKING",
        code="CAD_PATH",
        location="controller.kicad_sch",
        observed="A referenced CAD file is missing.",
        action="Restore the reviewed dependency, then preview again.",
        guide="docs/workflow/IMPORT_WORKFLOW.md",
    )
    diagnosis_needs_work = DiagnosticReport(
        project_id="sample",
        scope="import",
        status="NEEDS_WORK",
        findings=(blocker,),
        next_command="Preview the import after repairing the dependency.",
    )
    diagnosis_passes = DiagnosticReport(
        project_id="sample",
        scope="import",
        status="PASS",
        findings=(),
        next_command="Run the project checks.",
    )
    preview_passes = ProjectImportReport(
        status="PASS",
        directory="projects/sample",
        source_project="/incoming/sample.kicad_pro",
        dry_run=True,
    )
    base = {
        "project_id": "sample",
        "source_project": "/incoming/sample.kicad_pro",
        "toolchain_id": "kicad-10",
        "preview": preview_passes,
        "diagnosis": diagnosis_passes,
        "output_directory": "build/import-review/sample",
    }

    assert ImportReviewReport.model_validate({**base, "status": "PREVIEW_CLEAR"})
    with pytest.raises(
        ValidationError, match="must match its source format, preview, and diagnosis"
    ):
        ImportReviewReport.model_validate(
            {**base, "status": "PREVIEW_CLEAR", "diagnosis": diagnosis_needs_work}
        )
    with pytest.raises(
        ValidationError, match="must match its source format, preview, and diagnosis"
    ):
        ImportReviewReport.model_validate({**base, "status": "NEEDS_WORK"})

    blocked_preview = ProjectImportReport(
        status="FAIL",
        directory="projects/sample",
        source_project="/incoming/sample.kicad_pro",
        dry_run=True,
        issues=("Import source validation failed.",),
    )
    needs_work = ImportReviewReport.model_validate(
        {
            **base,
            "status": "NEEDS_WORK",
            "preview": blocked_preview,
        }
    )
    assert needs_work.status == "NEEDS_WORK"
    unsupported = ImportReviewReport.model_validate(
        {
            **base,
            "source_project": "C:\\incoming\\sample.zip",
            "status": "UNSUPPORTED_FORMAT",
        }
    )
    assert unsupported.status == "UNSUPPORTED_FORMAT"
