"""Keep source identity capture failure distinct from a dirty checkout."""

from __future__ import annotations

import ast
import subprocess
import tomllib
from pathlib import Path

import pytest

from kicad_tooling.hwrepo import (
    electrical_runner,
    evidence,
    mcp_release_workflow,
    release_preparation,
    releasing,
    repository_static_pipeline,
)
from kicad_tooling.hwrepo import (
    release as release_service,
)
from kicad_tooling.hwrepo.command_evidence_models import CommandEvidence
from kicad_tooling.hwrepo.documentation_models import DocumentationPolicyReport
from kicad_tooling.hwrepo.electrical_operation_models import ElectricalAnalysisRequest
from kicad_tooling.hwrepo.governance_lint_models import GovernanceLintReport
from kicad_tooling.hwrepo.product_models import ProductPolicyReport
from kicad_tooling.hwrepo.project_static_pipeline_models import GenerationReport, ProjectTestsReport
from kicad_tooling.hwrepo.release_operation_models import ReleasePreparationRequest
from kicad_tooling.hwrepo.repository_policy_models import RepositoryPolicyReport
from kicad_tooling.hwrepo.source_state_models import (
    SourceState,
    SourceStateCaptureComparison,
    SourceStateCaptureComparisonStatus,
    SourceStateCaptureResult,
    SourceStateCaptureStatus,
)
from kicad_tooling.hwrepo.static_pipeline_models import (
    RepositoryStaticPipelineRequest,
    StaticPipelineReport,
)

pytestmark = pytest.mark.evidence_lint


def _git_result(_root: Path, *args: str) -> str:
    if args == ("rev-parse", "HEAD"):
        return "a" * 40
    if args == ("ls-files", "-z"):
        return ""
    if args == ("status", "--porcelain=v1", "--untracked-files=all"):
        return ""
    raise AssertionError(f"Unexpected Git call: {args}")


def test_source_capture_keeps_a_successful_dirty_observation_distinct(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def dirty_git(_root: Path, *args: str) -> str:
        if args == ("status", "--porcelain=v1", "--untracked-files=all"):
            return " M tracked.py"
        return _git_result(_root, *args)

    monkeypatch.setattr(evidence, "git", dirty_git)
    monkeypatch.setattr(evidence, "committed_hashes", lambda *_: {})

    result = evidence.capture_source_state(tmp_path)

    assert result.status is SourceStateCaptureStatus.CAPTURED
    assert result.source == SourceState(commit="a" * 40, clean=False)
    assert result.failure is None


def test_source_capture_reports_unavailable_git_separately_from_dirty_source(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def unavailable_git(_root: Path, *args: str) -> str:
        raise subprocess.CalledProcessError(128, ("git", *args), stderr="repository unavailable")

    monkeypatch.setattr(evidence, "git", unavailable_git)

    result = evidence.capture_source_state(tmp_path)

    assert result.status is SourceStateCaptureStatus.UNAVAILABLE
    assert result.source is None
    assert result.error_type == "CalledProcessError"
    assert result.failure is not None
    assert "repository unavailable" in result.failure


def test_source_capture_reports_invalid_source_inventory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(evidence, "git", _git_result)

    def invalid_inventory(*_args) -> None:
        raise ValueError("unsupported source entry")

    monkeypatch.setattr(evidence, "committed_hashes", invalid_inventory)

    result = evidence.capture_source_state(tmp_path)

    assert result.status is SourceStateCaptureStatus.INVALID
    assert result.source is None
    assert result.failure is not None
    assert "unsupported source entry" in result.failure


def test_source_state_compatibility_adapter_preserves_empty_failure_result(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        evidence,
        "capture_source_state",
        lambda _: SourceStateCaptureResult(
            status=SourceStateCaptureStatus.UNAVAILABLE,
            error_type="OSError",
            detail="source checkout cannot be read",
        ),
    )

    assert evidence.source_state(tmp_path) == SourceState()


@pytest.mark.architecture
def test_other_test_helpers_do_not_use_the_failure_collapsing_adapter() -> None:
    tests_root = Path(__file__).resolve().parent
    test_path = Path(__file__).resolve()
    legacy_calls: list[str] = []

    def uses_legacy_adapter(call: ast.Call) -> bool:
        function = call.func
        return (
            isinstance(function, ast.Name)
            and function.id == "source_state"
            or isinstance(function, ast.Attribute)
            and function.attr == "source_state"
        )

    for path in tests_root.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        allowed_calls: set[int] = set()
        if path == test_path:
            compatibility_test = next(
                node
                for node in ast.walk(tree)
                if isinstance(node, ast.FunctionDef)
                and node.name
                == "test_source_state_compatibility_adapter_preserves_empty_failure_result"
            )
            allowed_calls = {
                id(node)
                for node in ast.walk(compatibility_test)
                if isinstance(node, ast.Call) and uses_legacy_adapter(node)
            }
            assert len(allowed_calls) == 1, "Keep exactly one explicit adapter regression call"
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and uses_legacy_adapter(node)
                and id(node) not in allowed_calls
            ):
                legacy_calls.append(f"{path.relative_to(tests_root)}:{node.lineno}")
    assert legacy_calls == [], "Use typed source capture in tests: " + ", ".join(legacy_calls)


@pytest.mark.architecture
def test_alphus_source_test_map_covers_repository_capture_owners() -> None:
    root = Path(__file__).resolve().parents[1]
    config = tomllib.loads((root / "quality-gates.toml").read_text(encoding="utf-8"))
    relationships = {
        row["source"]: set(row["tests"])
        for row in config["checks"]["source_test_coverage"]["relationships"]
    }
    capture_test = "tests/test_source_state_capture.py"
    for owner in (
        "kicad_tooling/hwrepo/evidence.py",
        "kicad_tooling/hwrepo/source_state_models.py",
    ):
        assert capture_test in relationships[owner], (
            f"Alphus source-test coverage must map {owner} to {capture_test}"
        )


def test_release_preparation_reports_capture_unavailability_before_output_creation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    unavailable = SourceStateCaptureResult(
        status=SourceStateCaptureStatus.UNAVAILABLE,
        error_type="CalledProcessError",
        detail="Git is not available for this checkout",
    )
    monkeypatch.setattr(release_preparation, "capture_source_state", lambda _: unavailable)
    request = ReleasePreparationRequest(
        release_id="capture-failure",
        project_ids=("controller",),
        expected_source_commit="a" * 40,
    )

    with pytest.raises(ValueError, match="unavailable source capture.*Git is not available"):
        releasing.prepare_request(tmp_path, request)

    assert not (tmp_path / "build/releases/capture-failure").exists()


def test_mcp_clean_source_reports_capture_failure_without_calling_it_dirty(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    unavailable = SourceStateCaptureResult(
        status=SourceStateCaptureStatus.UNAVAILABLE,
        error_type="OSError",
        detail="permission denied reading tracked source",
    )
    monkeypatch.setattr(mcp_release_workflow, "capture_source_state", lambda _: unavailable)

    with pytest.raises(ValueError, match="unavailable source capture.*permission denied"):
        mcp_release_workflow.clean_source(tmp_path)


def test_electrical_analysis_cannot_pass_without_source_identity(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    unavailable = SourceStateCaptureResult(
        status=SourceStateCaptureStatus.UNAVAILABLE,
        error_type="OSError",
        detail="tracked source could not be read",
    )
    monkeypatch.setattr(electrical_runner, "capture_source_state", lambda _: unavailable)

    report = electrical_runner.analyze_request(
        tmp_path,
        ElectricalAnalysisRequest(
            project_id="controller",
            output=Path("build/electrical/source-unavailable"),
        ),
    )

    assert report.status == "FAIL"
    assert report.source is None
    assert "could not be captured" in report.checks[0].detail
    assert "tracked source could not be read" in report.checks[0].detail


def _run_static_pipeline_with_captures(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    captures: tuple[SourceStateCaptureResult, SourceStateCaptureResult],
) -> StaticPipelineReport:
    results = iter(captures)
    monkeypatch.setattr(repository_static_pipeline, "capture_source_state", lambda _: next(results))
    monkeypatch.setattr(
        repository_static_pipeline,
        "lint",
        lambda _root: GovernanceLintReport(projects=(), issues=(), status="PASS"),
    )
    monkeypatch.setattr(
        repository_static_pipeline,
        "check_repository",
        lambda _root: RepositoryPolicyReport(status="PASS", issues=()),
    )
    monkeypatch.setattr(
        repository_static_pipeline,
        "documentation_check",
        lambda _root: DocumentationPolicyReport(
            roots=("README.md",), documents=1, issues=(), status="PASS"
        ),
    )
    monkeypatch.setattr(
        repository_static_pipeline,
        "run_command",
        lambda _root, *argv: CommandEvidence(argv=argv, started_utc="synthetic", returncode=0),
    )
    monkeypatch.setattr(
        repository_static_pipeline,
        "product_check",
        lambda _root: ProductPolicyReport(status="PASS", products=(), open_items={}, issues=()),
    )
    monkeypatch.setattr(
        repository_static_pipeline,
        "generation_report",
        lambda _root: GenerationReport(status="PASS", issues=()),
    )
    monkeypatch.setattr(
        repository_static_pipeline,
        "checked_project_tests",
        lambda _root, *, workers: ProjectTestsReport(status="PASS", commands={}),
    )
    return repository_static_pipeline.run_repository_static_pipeline(
        tmp_path, RepositoryStaticPipelineRequest()
    )


@pytest.mark.parametrize(
    ("before", "after", "expected_status", "expected_comparison", "expected_source"),
    (
        (
            SourceStateCaptureResult(
                status=SourceStateCaptureStatus.CAPTURED,
                source=SourceState(commit="a" * 40, clean=False),
            ),
            SourceStateCaptureResult(
                status=SourceStateCaptureStatus.CAPTURED,
                source=SourceState(commit="a" * 40, clean=False),
            ),
            "PASS",
            SourceStateCaptureComparisonStatus.STABLE,
            False,
        ),
        (
            SourceStateCaptureResult(
                status=SourceStateCaptureStatus.CAPTURED,
                source=SourceState(commit="a" * 40, clean=True),
            ),
            SourceStateCaptureResult(
                status=SourceStateCaptureStatus.CAPTURED,
                source=SourceState(commit="b" * 40, clean=True),
            ),
            "FAIL",
            SourceStateCaptureComparisonStatus.CHANGED,
            False,
        ),
        (
            SourceStateCaptureResult(
                status=SourceStateCaptureStatus.CAPTURED,
                source=SourceState(commit="a" * 40, clean=True),
            ),
            SourceStateCaptureResult(
                status=SourceStateCaptureStatus.UNAVAILABLE,
                error_type="OSError",
                detail="final source read failed",
            ),
            "FAIL",
            SourceStateCaptureComparisonStatus.UNAVAILABLE,
            False,
        ),
        (
            SourceStateCaptureResult(
                status=SourceStateCaptureStatus.UNAVAILABLE,
                error_type="OSError",
                detail="initial source read failed",
            ),
            SourceStateCaptureResult(
                status=SourceStateCaptureStatus.CAPTURED,
                source=SourceState(commit="a" * 40, clean=True),
            ),
            "FAIL",
            SourceStateCaptureComparisonStatus.UNAVAILABLE,
            None,
        ),
        (
            SourceStateCaptureResult(
                status=SourceStateCaptureStatus.CAPTURED,
                source=SourceState(commit="a" * 40, clean=True),
            ),
            SourceStateCaptureResult(
                status=SourceStateCaptureStatus.INVALID,
                error_type="ValueError",
                detail="invalid tracked source entry",
            ),
            "FAIL",
            SourceStateCaptureComparisonStatus.INVALID,
            False,
        ),
    ),
)
def test_repository_static_pipeline_requires_a_stable_typed_source_capture(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    before: SourceStateCaptureResult,
    after: SourceStateCaptureResult,
    expected_status: str,
    expected_comparison: SourceStateCaptureComparisonStatus,
    expected_source: bool | None,
) -> None:
    report = _run_static_pipeline_with_captures(tmp_path, monkeypatch, (before, after))

    assert report.status == expected_status
    assert report.source_capture is not None
    assert report.source_capture.status is expected_comparison
    assert (None if report.source is None else report.source.clean) is expected_source
    assert report.model_dump(mode="json")["source_capture"]["before"]["status"] == before.status
    assert report.model_dump(mode="json")["source_capture"]["after"]["status"] == after.status


def test_source_state_capture_comparison_rejects_inconsistent_status() -> None:
    captured = SourceStateCaptureResult(
        status=SourceStateCaptureStatus.CAPTURED,
        source=SourceState(commit="a" * 40, clean=True),
    )
    changed = SourceStateCaptureResult(
        status=SourceStateCaptureStatus.CAPTURED,
        source=SourceState(commit="b" * 40, clean=True),
    )

    with pytest.raises(ValueError, match="status differs from its observations"):
        SourceStateCaptureComparison(
            before=captured,
            after=changed,
            status=SourceStateCaptureComparisonStatus.STABLE,
        )


def test_source_state_capture_result_rejects_ambiguous_combinations() -> None:
    with pytest.raises(ValueError, match="requires only a source identity"):
        SourceStateCaptureResult(
            status=SourceStateCaptureStatus.CAPTURED,
            source=SourceState(commit="a" * 40, clean=True),
            error_type="OSError",
            detail="read failed",
        )

    with pytest.raises(ValueError, match="requires a failure type and detail"):
        SourceStateCaptureResult(status=SourceStateCaptureStatus.INVALID)


@pytest.mark.parametrize(
    ("status", "expected_code"),
    (
        (SourceStateCaptureStatus.INVALID, "RELEASE_SOURCE_INVALID"),
        (SourceStateCaptureStatus.UNAVAILABLE, "RELEASE_SOURCE_UNAVAILABLE"),
    ),
)
def test_release_readiness_names_source_capture_failure(
    status: SourceStateCaptureStatus,
    expected_code: str,
) -> None:
    capture = SourceStateCaptureResult(
        status=status,
        error_type="OSError",
        detail="source could not be inspected",
    )

    finding = release_service._source_capture_issue(capture, phase="before readiness")

    assert finding.code == expected_code
    assert "before readiness" in finding.message
    assert "source could not be inspected" in finding.message


@pytest.mark.architecture
def test_critical_source_decisions_use_the_typed_capture_route() -> None:
    package = Path(__file__).parents[1] / "kicad_tooling/hwrepo"
    modules = (
        "releasing.py",
        "exports.py",
        "mcp_release_workflow.py",
        "electrical_runner.py",
    )
    for name in modules:
        tree = ast.parse((package / name).read_text(encoding="utf-8"))
        legacy_calls = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "source_state"
        ]
        assert legacy_calls == [], f"{name} still uses the failure-collapsing adapter"

    evidence_tree = ast.parse((package / "evidence.py").read_text(encoding="utf-8"))
    adapter = next(
        node
        for node in evidence_tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "source_state"
    )
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "capture_source_state"
        for node in ast.walk(adapter)
    )
    assert SourceStateCaptureResult.__module__.endswith("source_state_models")
