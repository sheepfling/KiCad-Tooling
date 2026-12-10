"""The portable project stages share one captured configuration selection."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo import project_static_pipeline as pipeline
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.governance_lint_models import GovernanceLintReport
from kicad_tooling.hwrepo.product_models import ProductPolicyReport
from kicad_tooling.hwrepo.project_configuration_sources import (
    ProjectConfigurationSelection,
    capture_project_configuration_selection,
)
from kicad_tooling.hwrepo.project_static_pipeline_models import (
    GenerationReport,
    ProjectStaticPipelineReport,
    ProjectStaticPipelineRequest,
    ProjectTestsReport,
)
from kicad_tooling.hwrepo.repository_policy_models import RepositoryPolicyReport
from kicad_tooling.hwrepo.source_state_models import (
    CheckoutInputCaptureComparison,
    CheckoutInputCaptureComparisonStatus,
    CheckoutInputCaptureResult,
    CheckoutInputCaptureStatus,
    SourceHashInventory,
)
from tests.synthetic_design_lint_project import synthetic_design_lint_project

pytestmark = pytest.mark.evidence_lint


def _install_passing_stages(monkeypatch: pytest.MonkeyPatch) -> None:
    def lint_pass(
        _root: Path,
        selected: list[str],
        *,
        project_configuration_selection: ProjectConfigurationSelection | None,
    ) -> GovernanceLintReport:
        return GovernanceLintReport(projects=tuple(selected), issues=(), status="PASS")

    def repository_pass(
        _root: Path,
        _selected: tuple[str, ...] | None,
        *,
        project_configuration_selection: ProjectConfigurationSelection | None,
    ) -> RepositoryPolicyReport:
        return RepositoryPolicyReport(status="PASS", issues=())

    def product_pass(
        _root: Path,
        *,
        selected_project_ids: tuple[str, ...] | None,
        project_configuration_selection: ProjectConfigurationSelection | None,
    ) -> ProductPolicyReport:
        return ProductPolicyReport(status="PASS", products=(), open_items={}, issues=())

    def generation_pass(
        _root: Path,
        _selected: tuple[str, ...] | None,
        project_configuration_selection: ProjectConfigurationSelection | None,
    ) -> GenerationReport:
        return GenerationReport(status="PASS", issues=())

    def project_tests_pass(
        _root: Path,
        _selected: tuple[str, ...] | None,
        _workers: int,
        project_configuration_selection: ProjectConfigurationSelection | None,
    ) -> ProjectTestsReport:
        return ProjectTestsReport(status="PASS", commands={})

    monkeypatch.setattr(pipeline, "lint", lint_pass)
    monkeypatch.setattr(pipeline, "check_repository", repository_pass)
    monkeypatch.setattr(pipeline, "product_check", product_pass)
    monkeypatch.setattr(pipeline, "generation_report", generation_pass)
    monkeypatch.setattr(pipeline, "checked_project_tests", project_tests_pass)


def test_pipeline_passes_one_capture_to_each_project_stage(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, _ = synthetic_design_lint_project(tmp_path, DesignLintPolicy())
    selection = capture_project_configuration_selection(root, ("controller",))
    observed: list[tuple[str, ProjectConfigurationSelection | None]] = []

    def record(name: str, source: ProjectConfigurationSelection | None) -> None:
        observed.append((name, source))

    def forbidden_capture(*_args: object, **_kwargs: object) -> ProjectConfigurationSelection:
        raise AssertionError("pipeline recaptured an injected configuration selection")

    monkeypatch.setattr(pipeline, "capture_project_configuration_selection", forbidden_capture)

    def lint_stage(
        _root: Path,
        selected: list[str],
        *,
        project_configuration_selection: ProjectConfigurationSelection | None,
    ) -> GovernanceLintReport:
        record("governance", project_configuration_selection)
        return GovernanceLintReport(projects=tuple(selected), issues=(), status="PASS")

    def repository_stage(
        _root: Path,
        _selected: tuple[str, ...] | None,
        *,
        project_configuration_selection: ProjectConfigurationSelection | None,
    ) -> RepositoryPolicyReport:
        record("repository", project_configuration_selection)
        return RepositoryPolicyReport(status="PASS", issues=())

    def product_stage(
        _root: Path,
        *,
        selected_project_ids: tuple[str, ...] | None,
        project_configuration_selection: ProjectConfigurationSelection | None,
    ) -> ProductPolicyReport:
        record("product", project_configuration_selection)
        return ProductPolicyReport(status="PASS", products=(), open_items={}, issues=())

    def generation_stage(
        _root: Path,
        _selected: tuple[str, ...] | None,
        project_configuration_selection: ProjectConfigurationSelection | None,
    ) -> GenerationReport:
        record("generation", project_configuration_selection)
        return GenerationReport(status="PASS", issues=())

    def project_tests_stage(
        _root: Path,
        _selected: tuple[str, ...] | None,
        _workers: int,
        project_configuration_selection: ProjectConfigurationSelection | None,
    ) -> ProjectTestsReport:
        record("project-tests", project_configuration_selection)
        return ProjectTestsReport(status="PASS", commands={})

    monkeypatch.setattr(pipeline, "lint", lint_stage)
    monkeypatch.setattr(pipeline, "check_repository", repository_stage)
    monkeypatch.setattr(pipeline, "product_check", product_stage)
    monkeypatch.setattr(pipeline, "generation_report", generation_stage)
    monkeypatch.setattr(pipeline, "checked_project_tests", project_tests_stage)

    report = pipeline.run_project_static_pipeline(
        root,
        ProjectStaticPipelineRequest(project_ids=("controller",)),
        project_configuration_selection=selection,
    )

    assert report.status == "PASS"
    assert report.source_capture is not None
    assert report.source_capture.status == CheckoutInputCaptureComparisonStatus.STABLE
    assert report.source_capture.before.file_count == report.source_capture.after.file_count
    assert {name for name, _ in observed} == {
        "governance",
        "repository",
        "product",
        "generation",
        "project-tests",
    }
    assert all(source is selection for _, source in observed)


def test_source_change_during_pipeline_fails_and_names_changed_paths(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, _ = synthetic_design_lint_project(tmp_path, DesignLintPolicy())
    selection = capture_project_configuration_selection(root, ("controller",))
    _install_passing_stages(monkeypatch)

    def change_test_source(
        _root: Path,
        _selected: tuple[str, ...] | None,
        _workers: int,
        project_configuration_selection: ProjectConfigurationSelection | None,
    ) -> ProjectTestsReport:
        assert project_configuration_selection is selection
        changed = root / "examples/projects/controller/tests/test_added_during_pipeline.py"
        changed.parent.mkdir(parents=True, exist_ok=True)
        changed.write_text("# changed while the pipeline ran\n", encoding="utf-8")
        return ProjectTestsReport(status="PASS", commands={})

    monkeypatch.setattr(pipeline, "checked_project_tests", change_test_source)
    report = pipeline.run_project_static_pipeline(
        root,
        ProjectStaticPipelineRequest(project_ids=("controller",)),
        project_configuration_selection=selection,
    )

    assert report.status == "FAIL"
    assert report.source_capture is not None
    assert report.source_capture.status == CheckoutInputCaptureComparisonStatus.CHANGED
    assert report.source_capture.changed_paths == (
        "examples/projects/controller/tests/test_added_during_pipeline.py",
    )


def test_unavailable_final_checkout_capture_cannot_leave_pipeline_passing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, _ = synthetic_design_lint_project(tmp_path, DesignLintPolicy())
    selection = capture_project_configuration_selection(root, ("controller",))
    _install_passing_stages(monkeypatch)
    capture_inputs = pipeline.checkout_input_hashes
    call_count = 0

    def fail_after_pipeline(path: Path) -> SourceHashInventory:
        nonlocal call_count
        call_count += 1
        if call_count == 2:
            raise PermissionError("final inventory is unreadable")
        return capture_inputs(path)

    monkeypatch.setattr(pipeline, "checkout_input_hashes", fail_after_pipeline)
    report = pipeline.run_project_static_pipeline(
        root,
        ProjectStaticPipelineRequest(project_ids=("controller",)),
        project_configuration_selection=selection,
    )

    assert report.status == "FAIL"
    assert report.source_capture is not None
    assert report.source_capture.status == CheckoutInputCaptureComparisonStatus.UNAVAILABLE
    assert report.source_capture.after.status == CheckoutInputCaptureStatus.UNAVAILABLE
    assert report.source_capture.after.detail == "final inventory is unreadable"


def test_invalid_checkout_inventory_cannot_leave_pipeline_passing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, _ = synthetic_design_lint_project(tmp_path, DesignLintPolicy())
    selection = capture_project_configuration_selection(root, ("controller",))
    _install_passing_stages(monkeypatch)

    def invalid_inventory(_root: Path) -> SourceHashInventory:
        raise ValueError("checkout input inventory exceeds the entry limit")

    monkeypatch.setattr(pipeline, "checkout_input_hashes", invalid_inventory)
    report = pipeline.run_project_static_pipeline(
        root,
        ProjectStaticPipelineRequest(project_ids=("controller",)),
        project_configuration_selection=selection,
    )

    assert report.status == "FAIL"
    assert report.source_capture is not None
    assert report.source_capture.status == CheckoutInputCaptureComparisonStatus.INVALID
    assert report.source_capture.before.status == CheckoutInputCaptureStatus.INVALID
    assert "entry limit" in (report.source_capture.before.detail or "")


def test_project_static_report_rejects_pass_with_changed_checkout() -> None:
    before = CheckoutInputCaptureResult(
        status=CheckoutInputCaptureStatus.CAPTURED,
        file_count=1,
        inventory_sha256="a" * 64,
    )
    after = CheckoutInputCaptureResult(
        status=CheckoutInputCaptureStatus.CAPTURED,
        file_count=1,
        inventory_sha256="b" * 64,
    )
    comparison = CheckoutInputCaptureComparison(
        before=before,
        after=after,
        status=CheckoutInputCaptureComparisonStatus.CHANGED,
        changed_paths=("project.kicad_pro",),
    )
    with pytest.raises(ValueError, match="stable checkout inputs"):
        ProjectStaticPipelineReport(
            status="PASS",
            projects=("controller",),
            registry=GovernanceLintReport(projects=("controller",), issues=(), status="PASS"),
            repository=RepositoryPolicyReport(status="PASS", issues=()),
            product=ProductPolicyReport(status="PASS", products=(), open_items={}, issues=()),
            generation=GenerationReport(status="PASS", issues=()),
            project_tests=ProjectTestsReport(status="PASS", commands={}),
            source_capture=comparison,
        )
