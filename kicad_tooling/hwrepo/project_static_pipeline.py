"""Selected-project portable checks and their typed report assembly."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel

from .command_evidence_models import CommandEvidence
from .generation import check_generation
from .governance_lint import lint
from .governance_lint_models import GovernanceLintReport
from .pipeline_journal import PipelineJournal
from .product import check as product_check
from .product_models import ProductPolicyReport
from .project_configuration_sources import (
    ProjectConfigurationSelection,
    capture_project_configuration_selection,
)
from .project_static_pipeline_models import (
    GenerationReport,
    ProjectStaticPipelineReport,
    ProjectStaticPipelineRequest,
    ProjectTestsReport,
)
from .project_tests import run_tests
from .repository import (
    check_repository,
    checkout_input_hashes,
    checkout_input_inventory_sha256,
)
from .repository_policy_models import RepositoryPolicyReport
from .source_state_models import (
    CheckoutInputCaptureComparison,
    CheckoutInputCaptureComparisonStatus,
    CheckoutInputCaptureResult,
    CheckoutInputCaptureStatus,
    SourceHashInventory,
    freeze_path_digest_inventory,
)

_Result = TypeVar("_Result", bound=BaseModel)


@dataclass(frozen=True, slots=True)
class _ProjectStaticPipelineStages:
    """Typed child-stage results before checkout stability is known."""

    projects: tuple[str, ...]
    registry: GovernanceLintReport
    repository: RepositoryPolicyReport
    product: ProductPolicyReport
    generation: GenerationReport
    project_tests: ProjectTestsReport

    @property
    def passed(self) -> bool:
        return all(
            status == "PASS"
            for status in (
                self.registry.status,
                self.repository.status,
                self.product.status,
                self.generation.status,
                self.project_tests.status,
            )
        )


@dataclass(frozen=True, slots=True)
class ProjectStaticPipelineCapture:
    """One portable report paired with the configuration and checkout bytes it observed."""

    root: Path
    report: ProjectStaticPipelineReport
    project_configuration_selection: ProjectConfigurationSelection
    source_hashes: SourceHashInventory
    source_stable: bool

    def __post_init__(self) -> None:
        root = self.root.resolve()
        if self.report.projects != self.project_configuration_selection.project_ids:
            raise ValueError("Portable report scope differs from its captured configuration")
        comparison = self.report.source_capture
        if comparison is None:
            raise ValueError("Portable report must retain its checkout-input comparison")
        if self.source_stable != (comparison.status == CheckoutInputCaptureComparisonStatus.STABLE):
            raise ValueError("Portable capture stability differs from its report comparison")
        if comparison.before.status != CheckoutInputCaptureStatus.CAPTURED:
            raise ValueError("Portable capture must retain its starting checkout inventory")
        if comparison.before.file_count != len(
            self.source_hashes
        ) or comparison.before.inventory_sha256 != checkout_input_inventory_sha256(
            self.source_hashes
        ):
            raise ValueError("Portable source hashes differ from their captured inventory identity")
        object.__setattr__(self, "root", root)
        object.__setattr__(self, "source_hashes", freeze_path_digest_inventory(self.source_hashes))

    def require_current(self, root: Path) -> None:
        """Require the report's checkout, project configuration, and source bytes to remain current."""
        root = root.resolve()
        if root != self.root:
            raise ValueError("Portable report capture belongs to another checkout")
        if not self.source_stable:
            comparison = self.report.source_capture
            if comparison is None:
                raise ValueError("Portable source capture is missing")
            if comparison.status == CheckoutInputCaptureComparisonStatus.CHANGED:
                raise ValueError("Checkout sources changed while the portable pipeline was running")
            failure = comparison.before.failure or comparison.after.failure
            raise ValueError(f"Checkout source capture is not stable: {failure}")
        self.project_configuration_selection.require_current(
            root,
            label="Portable pipeline captured configuration",
        )
        if checkout_input_hashes(root) != self.source_hashes:
            raise ValueError(
                "Checkout sources changed after the portable pipeline report was captured"
            )


def generation_report(
    root: Path,
    selected: tuple[str, ...] | None = None,
    project_configuration_selection: ProjectConfigurationSelection | None = None,
) -> GenerationReport:
    try:
        issues = check_generation(
            root,
            selected,
            project_configuration_selection=project_configuration_selection,
        )
        return GenerationReport(status="FAIL" if issues else "PASS", issues=issues)
    except (OSError, ValueError) as exc:
        return GenerationReport(status="FAIL", issues=(str(exc),))


def checked_project_tests(
    root: Path,
    selected: tuple[str, ...] | None = None,
    workers: int = 1,
    project_configuration_selection: ProjectConfigurationSelection | None = None,
) -> ProjectTestsReport:
    """Keep malformed discovery records as a typed failure in the portable report."""
    try:
        return run_tests(
            root,
            selected,
            max_workers=workers,
            project_configuration_selection=project_configuration_selection,
        )
    except (OSError, ValueError) as exc:
        return ProjectTestsReport(
            status="FAIL",
            commands={
                "discovery": CommandEvidence(
                    argv=("project-test-discovery",),
                    started_utc=datetime.now(UTC).isoformat(),
                    returncode=1,
                    error=str(exc),
                ),
            },
        )


def _phase(journal: PipelineJournal | None, name: str, action: Callable[[], _Result]) -> _Result:
    return action() if journal is None else journal.stage(name, action)


def _capture_checkout_inputs(
    root: Path,
) -> tuple[SourceHashInventory | None, CheckoutInputCaptureResult]:
    try:
        hashes = checkout_input_hashes(root)
    except ValueError as exc:
        return None, CheckoutInputCaptureResult(
            status=CheckoutInputCaptureStatus.INVALID,
            error_type=type(exc).__name__,
            detail=str(exc) or "Checkout input inventory is invalid",
        )
    except OSError as exc:
        return None, CheckoutInputCaptureResult(
            status=CheckoutInputCaptureStatus.UNAVAILABLE,
            error_type=type(exc).__name__,
            detail=str(exc) or "Checkout input inventory is unavailable",
        )
    return hashes, CheckoutInputCaptureResult(
        status=CheckoutInputCaptureStatus.CAPTURED,
        file_count=len(hashes),
        inventory_sha256=checkout_input_inventory_sha256(hashes),
    )


def _checkout_input_comparison(
    before: CheckoutInputCaptureResult,
    after: CheckoutInputCaptureResult,
    before_hashes: SourceHashInventory | None,
    after_hashes: SourceHashInventory | None,
) -> CheckoutInputCaptureComparison:
    changed_paths: tuple[str, ...] = ()
    if before_hashes is not None and after_hashes is not None:
        changed_paths = tuple(
            sorted(
                path
                for path in before_hashes.keys() | after_hashes.keys()
                if before_hashes.get(path) != after_hashes.get(path)
            )
        )
    return CheckoutInputCaptureComparison.from_results(
        before,
        after,
        changed_paths=changed_paths,
    )


def _report_with_source_capture(
    stages: _ProjectStaticPipelineStages,
    source_capture: CheckoutInputCaptureComparison,
) -> ProjectStaticPipelineReport:
    stable = source_capture.status == CheckoutInputCaptureComparisonStatus.STABLE
    return ProjectStaticPipelineReport(
        status="PASS" if stages.passed and stable else "FAIL",
        projects=stages.projects,
        registry=stages.registry,
        repository=stages.repository,
        product=stages.product,
        generation=stages.generation,
        project_tests=stages.project_tests,
        source_capture=source_capture,
    )


def _stages_from_report(report: ProjectStaticPipelineReport) -> _ProjectStaticPipelineStages:
    """Recover stage evidence when a compatibility caller omits source capture."""
    return _ProjectStaticPipelineStages(
        projects=report.projects,
        registry=report.registry,
        repository=report.repository,
        product=report.product,
        generation=report.generation,
        project_tests=report.project_tests,
    )


def _run_project_static_pipeline_checks(
    root: Path,
    request: ProjectStaticPipelineRequest,
    journal: PipelineJournal | None = None,
    *,
    project_configuration_selection: ProjectConfigurationSelection | None = None,
) -> _ProjectStaticPipelineStages:
    """Run the portable policy lane for its typed project scope."""
    selected = request.project_ids
    workers = request.workers
    capture_issue: str | None = None
    if project_configuration_selection is None:
        try:
            project_configuration_selection = capture_project_configuration_selection(
                root,
                selected,
            )
        except (OSError, ValueError, StopIteration) as exc:
            capture_issue = str(exc)
    else:
        project_configuration_selection.require_scope(selected, label="Portable pipeline")

    registry = _phase(
        journal,
        "registry",
        lambda: lint(
            root,
            list(selected),
            project_configuration_selection=project_configuration_selection,
        ),
    )
    repository = _phase(
        journal,
        "repository",
        lambda: check_repository(
            root,
            selected,
            project_configuration_selection=project_configuration_selection,
        ),
    )
    product = _phase(
        journal,
        "product",
        lambda: product_check(
            root,
            selected_project_ids=selected,
            project_configuration_selection=project_configuration_selection,
        ),
    )
    generation = _phase(
        journal,
        "generation",
        lambda: generation_report(root, selected, project_configuration_selection),
    )
    project_tests = _phase(
        journal,
        "project-tests",
        lambda: checked_project_tests(
            root,
            selected,
            workers,
            project_configuration_selection,
        ),
    )
    if project_configuration_selection is not None:
        try:
            project_configuration_selection.require_current(
                root,
                label="Portable pipeline project configuration",
            )
        except (OSError, ValueError) as exc:
            capture_issue = capture_issue or str(exc)
    if capture_issue is not None:
        issues = tuple(
            dict.fromkeys((*registry.issues, f"Project configuration capture: {capture_issue}"))
        )
        registry = GovernanceLintReport(
            projects=registry.projects,
            issues=issues,
            status="FAIL",
        )

    return _ProjectStaticPipelineStages(
        projects=selected,
        registry=registry,
        repository=repository,
        product=product,
        generation=generation,
        project_tests=project_tests,
    )


def run_project_static_pipeline(
    root: Path,
    request: ProjectStaticPipelineRequest,
    journal: PipelineJournal | None = None,
    *,
    project_configuration_selection: ProjectConfigurationSelection | None = None,
    source_hashes_before: SourceHashInventory | None = None,
) -> ProjectStaticPipelineReport:
    """Run portable checks and bind their result to one stable checkout inventory."""
    before_hashes: SourceHashInventory | None = None
    before_capture: CheckoutInputCaptureResult | None = None

    def capture_before() -> CheckoutInputCaptureResult:
        nonlocal before_hashes, before_capture
        if source_hashes_before is None:
            before_hashes, before_capture = _capture_checkout_inputs(root)
        else:
            before_hashes = dict(source_hashes_before)
            before_capture = CheckoutInputCaptureResult(
                status=CheckoutInputCaptureStatus.CAPTURED,
                file_count=len(before_hashes),
                inventory_sha256=checkout_input_inventory_sha256(before_hashes),
            )
        return before_capture

    _phase(journal, "source-before", capture_before)
    stages = _run_project_static_pipeline_checks(
        root,
        request,
        journal,
        project_configuration_selection=project_configuration_selection,
    )
    after_hashes: SourceHashInventory | None = None
    after_capture: CheckoutInputCaptureResult | None = None

    def capture_after() -> CheckoutInputCaptureResult:
        nonlocal after_hashes, after_capture
        after_hashes, after_capture = _capture_checkout_inputs(root)
        return after_capture

    _phase(journal, "source-after", capture_after)
    assert before_capture is not None and after_capture is not None
    comparison = _checkout_input_comparison(
        before_capture,
        after_capture,
        before_hashes,
        after_hashes,
    )
    return _report_with_source_capture(stages, comparison)


def run_project_static_pipeline_capture(
    root: Path,
    request: ProjectStaticPipelineRequest,
    *,
    project_configuration_selection: ProjectConfigurationSelection,
    source_hashes_before: SourceHashInventory | None = None,
) -> ProjectStaticPipelineCapture:
    """Run the portable lane and retain the exact checkout inventory around it."""
    root = root.resolve()
    project_configuration_selection.require_scope(request.project_ids, label="Portable pipeline")
    before = dict(source_hashes_before) if source_hashes_before is not None else None
    if before is None:
        before, before_capture = _capture_checkout_inputs(root)
        if before is None:
            raise ValueError(before_capture.detail or "Starting checkout input capture failed")
    else:
        before_capture = CheckoutInputCaptureResult(
            status=CheckoutInputCaptureStatus.CAPTURED,
            file_count=len(before),
            inventory_sha256=checkout_input_inventory_sha256(before),
        )
    report = run_project_static_pipeline(
        root,
        request,
        project_configuration_selection=project_configuration_selection,
        source_hashes_before=before,
    )
    comparison = report.source_capture
    if comparison is None:
        after, after_capture = _capture_checkout_inputs(root)
        comparison = _checkout_input_comparison(
            before_capture,
            after_capture,
            before,
            after,
        )
        report = _report_with_source_capture(_stages_from_report(report), comparison)
    return ProjectStaticPipelineCapture(
        root=root,
        report=report,
        project_configuration_selection=project_configuration_selection,
        source_hashes=before,
        source_stable=comparison.status == CheckoutInputCaptureComparisonStatus.STABLE,
    )
