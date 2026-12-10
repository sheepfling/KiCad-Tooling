"""Source and configuration identity for the project-diagnosis portable handoff."""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

import pytest

from kicad_tooling.hwrepo import diagnostics, diagnostics_bom
from kicad_tooling.hwrepo import project_static_pipeline as pipeline
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.diagnostic_input_identity import DiagnosticFileCapture
from kicad_tooling.hwrepo.diagnostic_input_identity_models import (
    ProjectDiagnosticInputIdentityManifest,
)
from kicad_tooling.hwrepo.diagnostic_journal import DiagnosticJournal
from kicad_tooling.hwrepo.diagnostic_operation_models import ProjectDiagnosticRequest
from kicad_tooling.hwrepo.diagnostics import diagnose_project_request
from kicad_tooling.hwrepo.governance_lint_models import GovernanceLintReport
from kicad_tooling.hwrepo.native_project_validation_models import ValidationSummary
from kicad_tooling.hwrepo.part_catalog_models import PartsCatalog
from kicad_tooling.hwrepo.pipeline_journal import PipelineJournal
from kicad_tooling.hwrepo.product_models import ProductPolicyReport
from kicad_tooling.hwrepo.project_configuration_sources import (
    ProjectConfigurationSelection,
    ProjectConfigurationSources,
    capture_project_configuration_selection,
)
from kicad_tooling.hwrepo.project_static_pipeline import ProjectStaticPipelineCapture
from kicad_tooling.hwrepo.project_static_pipeline_models import (
    GenerationReport,
    ProjectStaticPipelineReport,
    ProjectStaticPipelineRequest,
    ProjectTestsReport,
)
from kicad_tooling.hwrepo.repository_policy_models import RepositoryPolicyReport
from kicad_tooling.hwrepo.source_state_models import SourceHashInventory
from tests.synthetic_design_lint_project import synthetic_design_lint_project

pytestmark = pytest.mark.evidence_lint


def _report(project_ids: tuple[str, ...]) -> ProjectStaticPipelineReport:
    return ProjectStaticPipelineReport(
        status="PASS",
        projects=project_ids,
        registry=GovernanceLintReport(projects=project_ids, issues=(), status="PASS"),
        repository=RepositoryPolicyReport(status="PASS", issues=()),
        product=ProductPolicyReport(
            status="PASS",
            products=(),
            open_items={},
            issues=(),
        ),
        generation=GenerationReport(status="PASS", issues=()),
        project_tests=ProjectTestsReport(status="PASS", commands={}),
    )


def _capture(
    root: Path,
    selection: ProjectConfigurationSelection,
    monkeypatch: pytest.MonkeyPatch,
    *,
    report_projects: tuple[str, ...] = ("controller",),
) -> ProjectStaticPipelineCapture:
    def return_report(
        _root: Path,
        _request: ProjectStaticPipelineRequest,
        _journal: PipelineJournal | None = None,
        *,
        project_configuration_selection: ProjectConfigurationSelection | None = None,
        source_hashes_before: SourceHashInventory | None = None,
    ) -> ProjectStaticPipelineReport:
        assert project_configuration_selection is selection
        assert source_hashes_before is not None
        return _report(report_projects)

    monkeypatch.setattr(
        pipeline,
        "run_project_static_pipeline",
        return_report,
    )
    return pipeline.run_project_static_pipeline_capture(
        root,
        ProjectStaticPipelineRequest(project_ids=selection.project_ids),
        project_configuration_selection=selection,
    )


def test_capture_rejects_a_portable_report_for_another_project(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, _ = synthetic_design_lint_project(tmp_path, DesignLintPolicy())
    selection = capture_project_configuration_selection(root, ("controller",))

    with pytest.raises(ValueError, match="scope differs"):
        _capture(root, selection, monkeypatch, report_projects=("another-board",))


def test_capture_marks_source_changes_during_the_pipeline_unstable(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, _ = synthetic_design_lint_project(tmp_path, DesignLintPolicy())
    selection = capture_project_configuration_selection(root, ("controller",))
    source = root / "projects/controller/kicad/controller.kicad_sch"

    def mutate_during_pipeline(
        _root: Path,
        _request: ProjectStaticPipelineRequest,
        _journal: PipelineJournal | None = None,
        *,
        project_configuration_selection: ProjectConfigurationSelection | None = None,
        source_hashes_before: SourceHashInventory | None = None,
    ) -> ProjectStaticPipelineReport:
        assert project_configuration_selection is selection
        assert source_hashes_before is not None
        source.write_text("changed while the pipeline was running\n", encoding="utf-8")
        return _report(("controller",))

    monkeypatch.setattr(pipeline, "run_project_static_pipeline", mutate_during_pipeline)
    capture = pipeline.run_project_static_pipeline_capture(
        root,
        ProjectStaticPipelineRequest(project_ids=("controller",)),
        project_configuration_selection=selection,
    )

    assert not capture.source_stable
    with pytest.raises(ValueError, match="changed while"):
        capture.require_current(root)


def test_diagnosis_does_not_consume_a_capture_after_checkout_source_drift(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, _ = synthetic_design_lint_project(tmp_path, DesignLintPolicy())
    selection = capture_project_configuration_selection(root, ("controller",))
    sources = selection.project("controller")
    assert sources is not None
    capture = _capture(root, selection, monkeypatch)
    assert capture.source_stable
    capture.require_current(root)
    source = root / "projects/controller/kicad/controller.kicad_sch"
    source.write_text("changed after the portable report was captured\n", encoding="utf-8")

    with patch.object(diagnostics, "portable_findings", side_effect=AssertionError) as consume:
        report = diagnose_project_request(
            root,
            ProjectDiagnosticRequest(project_id="controller"),
            project_configuration_sources=sources,
            project_configuration_selection=selection,
            portable_capture=capture,
        )
    consume.assert_not_called()

    assert "STALE_PORTABLE_REPORT" in {item.code for item in report.findings}


def test_diagnosis_closeout_detects_source_drift_after_portable_findings(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, _ = synthetic_design_lint_project(tmp_path, DesignLintPolicy())
    selection = capture_project_configuration_selection(root, ("controller",))
    sources = selection.project("controller")
    assert sources is not None
    capture = _capture(root, selection, monkeypatch)
    source = root / "projects/controller/kicad/controller.kicad_sch"
    journal = DiagnosticJournal(root, "controller")

    def findings_then_mutate(*_args: object, **_kwargs: object) -> list[object]:
        source.write_text("changed during diagnosis closeout\n", encoding="utf-8")
        return []

    with patch.object(diagnostics, "portable_findings", side_effect=findings_then_mutate):
        report = diagnose_project_request(
            root,
            ProjectDiagnosticRequest(project_id="controller"),
            journal,
            project_configuration_sources=sources,
            project_configuration_selection=selection,
            portable_capture=capture,
        )

    assert "STALE_PORTABLE_REPORT" in {item.code for item in report.findings}
    manifest = ProjectDiagnosticInputIdentityManifest.model_validate_json(
        (journal.directory / "input-identity.json").read_text(encoding="utf-8")
    )
    assert manifest.portable_state == "STALE"
    assert manifest.closeout_state == "STALE"


def test_diagnosis_receipt_persists_typed_configuration_and_checkout_identities(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, _ = synthetic_design_lint_project(tmp_path, DesignLintPolicy())
    selection = capture_project_configuration_selection(root, ("controller",))
    sources = selection.project("controller")
    assert sources is not None
    capture = _capture(root, selection, monkeypatch)
    journal = DiagnosticJournal(root, "controller")

    with patch.object(diagnostics, "portable_findings", return_value=[]):
        diagnose_project_request(
            root,
            ProjectDiagnosticRequest(project_id="controller"),
            journal,
            project_configuration_sources=sources,
            project_configuration_selection=selection,
            portable_capture=capture,
        )

    manifest_path = journal.directory / "input-identity.json"
    wire = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest = ProjectDiagnosticInputIdentityManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )
    assert manifest.schema_version == "1"
    assert manifest.configuration_state == "CAPTURED"
    assert manifest.configuration is not None
    assert manifest.configuration.project.project_id == "controller"
    assert manifest.portable_state == "CAPTURED"
    assert manifest.portable_source_stable is True
    assert manifest.checkout_source_hashes == capture.source_hashes
    assert manifest.native_state == "NOT_PROVIDED"
    assert manifest.netlist_state == "NOT_PROVIDED"
    assert manifest.bom_state == "NOT_PROVIDED"
    assert manifest.parts_catalog_state == "NOT_PROVIDED"
    assert manifest.closeout_state == "CURRENT"
    assert "content" not in wire


def test_diagnosis_receipt_binds_native_bom_netlist_and_catalog_inputs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, summary_path = synthetic_design_lint_project(tmp_path, DesignLintPolicy())
    write_model(root / "catalog/parts.json", PartsCatalog(schema_version="1", parts=()))
    summary = read_model(summary_path, ValidationSummary)
    write_model(summary_path, summary.model_copy(update={"status": "PASS"}))
    bom = tmp_path / "assembly.csv"
    bom.write_text(
        "Reference,Value,Footprint,PartID,DNP\nR1,1k,Synthetic:R,,\n",
        encoding="utf-8",
    )
    selection = capture_project_configuration_selection(root, ("controller",))
    sources = selection.project("controller")
    assert sources is not None
    capture = _capture(root, selection, monkeypatch)
    journal = DiagnosticJournal(root, "controller")

    with patch.object(diagnostics, "portable_findings", return_value=[]):
        diagnose_project_request(
            root,
            ProjectDiagnosticRequest(
                project_id="controller",
                native_report=summary_path,
                bom=bom,
            ),
            journal,
            project_configuration_sources=sources,
            project_configuration_selection=selection,
            portable_capture=capture,
        )

    manifest_path = journal.directory / "input-identity.json"
    manifest = ProjectDiagnosticInputIdentityManifest.model_validate_json(
        manifest_path.read_text(encoding="utf-8")
    )
    assert manifest.native_state == "CAPTURED"
    assert manifest.native_summary is not None
    assert manifest.native_summary.sha256 == sha256(summary_path.read_bytes()).hexdigest()
    assert manifest.native_source_hashes == summary.checks["source_scope"].source_hashes
    assert manifest.netlist_state == "CAPTURED"
    assert manifest.netlist_input is not None
    assert (
        manifest.netlist_input.sha256
        == sha256((summary_path.parent / "netlist.xml").read_bytes()).hexdigest()
    )
    assert manifest.bom_state == "CAPTURED"
    assert manifest.bom_input is not None
    assert manifest.bom_input.sha256 == sha256(bom.read_bytes()).hexdigest()
    assert manifest.parts_catalog_state == "CAPTURED"
    assert manifest.parts_catalog is not None
    assert manifest.parts_catalog.path == (root / "catalog/parts.json").resolve()
    assert manifest.closeout_state == "CURRENT"


def test_diagnosis_receipt_blocks_a_bom_changed_during_evaluation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, summary_path = synthetic_design_lint_project(tmp_path, DesignLintPolicy())
    write_model(root / "catalog/parts.json", PartsCatalog(schema_version="1", parts=()))
    summary = read_model(summary_path, ValidationSummary)
    write_model(summary_path, summary.model_copy(update={"status": "PASS"}))
    bom = tmp_path / "assembly.csv"
    bom.write_text(
        "Reference,Value,Footprint,PartID,DNP\nR1,1k,Synthetic:R,,\n",
        encoding="utf-8",
    )
    original_bom = bom.read_bytes()
    selection = capture_project_configuration_selection(root, ("controller",))
    sources = selection.project("controller")
    assert sources is not None
    capture = _capture(root, selection, monkeypatch)
    journal = DiagnosticJournal(root, "controller")
    evaluate = diagnostics.evaluate_bom_findings

    def evaluate_then_mutate(
        root_argument: Path,
        bom_argument: Path,
        *,
        project_configuration_sources: ProjectConfigurationSources | None = None,
        bom_capture: DiagnosticFileCapture | None = None,
        bom_capture_issue: str | None = None,
    ) -> diagnostics_bom.BomDiagnosticEvaluation:
        result = evaluate(
            root_argument,
            bom_argument,
            project_configuration_sources=project_configuration_sources,
            bom_capture=bom_capture,
            bom_capture_issue=bom_capture_issue,
        )
        bom.write_text(
            "Reference,Value,Footprint,PartID,DNP\nR2,2k,Synthetic:R,,\n",
            encoding="utf-8",
        )
        return result

    with (
        patch.object(diagnostics, "portable_findings", return_value=[]),
        patch.object(diagnostics, "evaluate_bom_findings", side_effect=evaluate_then_mutate),
    ):
        report = diagnose_project_request(
            root,
            ProjectDiagnosticRequest(
                project_id="controller",
                native_report=summary_path,
                bom=bom,
            ),
            journal,
            project_configuration_sources=sources,
            project_configuration_selection=selection,
            portable_capture=capture,
        )

    assert "STALE_BOM_INPUT" in {item.code for item in report.findings}
    manifest = ProjectDiagnosticInputIdentityManifest.model_validate_json(
        (journal.directory / "input-identity.json").read_text(encoding="utf-8")
    )
    assert manifest.bom_state == "STALE"
    assert manifest.closeout_state == "STALE"
    assert manifest.bom_input is not None
    assert manifest.bom_input.sha256 == sha256(original_bom).hexdigest()
