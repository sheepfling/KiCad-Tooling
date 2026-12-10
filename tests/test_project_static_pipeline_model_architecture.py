"""Guard ownership of portable project pipeline reports."""

from __future__ import annotations

import ast
import json
from collections.abc import MutableMapping
from pathlib import Path
from typing import Literal, cast, get_type_hints

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo import (
    governance_lint_models,
    models,
    project_static_pipeline_models,
    repository_policy_models,
)
from kicad_tooling.hwrepo.command_evidence_models import (
    CommandEvidence,
    CommandEvidenceInventory,
)
from kicad_tooling.hwrepo.policy_issue_models import PolicyIssue
from kicad_tooling.hwrepo.product_models import ProductPolicyReport
from kicad_tooling.hwrepo.source_state_models import (
    CheckoutInputCaptureComparison,
    CheckoutInputCaptureComparisonStatus,
    CheckoutInputCaptureResult,
    CheckoutInputCaptureStatus,
)

pytestmark = [pytest.mark.architecture, pytest.mark.evidence_lint]

_ROOT = Path(__file__).parents[1]
_MODEL_NAMES = frozenset(
    {
        "GenerationReport",
        "GovernanceLintReport",
        "ProjectStaticPipelineReport",
        "ProjectTestsReport",
        "RepositoryPolicyReport",
    }
)


def _imports(path: Path) -> set[str]:
    return {
        node.module
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.ImportFrom)
        and node.module is not None
        and node.module != "__future__"
    }


def _stable_checkout_capture() -> CheckoutInputCaptureComparison:
    captured = CheckoutInputCaptureResult(
        status=CheckoutInputCaptureStatus.CAPTURED,
        file_count=1,
        inventory_sha256="a" * 64,
    )
    return CheckoutInputCaptureComparison.from_results(captured, captured)


def test_portable_pipeline_model_owners_are_small_with_explicit_dependencies() -> None:
    owners = {
        "governance_lint_models.py": {
            "typing",
            "pydantic",
            "model_primitives",
            "report_status",
        },
        "repository_policy_models.py": {
            "typing",
            "pydantic",
            "model_primitives",
            "report_status",
        },
        "project_static_pipeline_models.py": {
            "typing",
            "pydantic",
            "command_evidence_models",
            "governance_lint_models",
            "model_primitives",
            "product_models",
            "repository_policy_models",
            "report_status",
            "source_state_models",
        },
    }
    for name, expected_imports in owners.items():
        path = _ROOT / "kicad_tooling/hwrepo" / name
        assert len(path.read_text(encoding="utf-8").splitlines()) < 500
        assert _imports(path) == expected_imports


def test_production_consumers_import_portable_reports_from_their_owners() -> None:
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
            misplaced = _MODEL_NAMES.intersection(alias.name for alias in node.names)
            if misplaced:
                violations.append(f"{path.relative_to(_ROOT)}:{node.lineno}: {sorted(misplaced)}")

    assert not violations, "Import portable reports from their owners: " + "; ".join(violations)


def test_registry_exports_preserve_identity_and_portable_report_json() -> None:
    assert models.GovernanceLintReport is governance_lint_models.GovernanceLintReport
    assert models.RepositoryPolicyReport is repository_policy_models.RepositoryPolicyReport
    for name in ("GenerationReport", "ProjectStaticPipelineReport", "ProjectTestsReport"):
        assert getattr(models, name) is getattr(project_static_pipeline_models, name)

    report = project_static_pipeline_models.ProjectStaticPipelineReport(
        status="FAIL",
        projects=("controller",),
        registry=governance_lint_models.GovernanceLintReport(
            projects=("controller",), issues=(), status="PASS"
        ),
        repository=repository_policy_models.RepositoryPolicyReport(status="PASS", issues=()),
        product=ProductPolicyReport(
            status="FAIL",
            products=(),
            open_items={},
            issues=(PolicyIssue(code="POLICY", location="project", message="reviewed"),),
        ),
        generation=project_static_pipeline_models.GenerationReport(status="PASS", issues=()),
        project_tests=project_static_pipeline_models.ProjectTestsReport(status="PASS", commands={}),
        source_capture=_stable_checkout_capture(),
    )

    assert (
        models.ProjectStaticPipelineReport.model_validate_json(report.model_dump_json()) == report
    )


def test_bound_pipeline_status_is_replayable_from_stages_and_checkout_capture() -> None:
    capture = CheckoutInputCaptureResult(
        status=CheckoutInputCaptureStatus.CAPTURED,
        file_count=1,
        inventory_sha256="a" * 64,
    )
    stable = _stable_checkout_capture()

    with pytest.raises(ValidationError, match="must pass when all stages pass"):
        project_static_pipeline_models.ProjectStaticPipelineReport(
            status="FAIL",
            projects=("controller",),
            registry=governance_lint_models.GovernanceLintReport(
                projects=("controller",), issues=(), status="PASS"
            ),
            repository=repository_policy_models.RepositoryPolicyReport(status="PASS", issues=()),
            product=ProductPolicyReport(status="PASS", products=(), open_items={}, issues=()),
            generation=project_static_pipeline_models.GenerationReport(status="PASS", issues=()),
            project_tests=project_static_pipeline_models.ProjectTestsReport(
                status="PASS", commands={}
            ),
            source_capture=stable,
        )

    changed = CheckoutInputCaptureComparison(
        before=capture,
        after=CheckoutInputCaptureResult(
            status=CheckoutInputCaptureStatus.CAPTURED,
            file_count=1,
            inventory_sha256="b" * 64,
        ),
        status=CheckoutInputCaptureComparisonStatus.CHANGED,
        changed_paths=("project.kicad_pro",),
    )
    report = project_static_pipeline_models.ProjectStaticPipelineReport(
        status="FAIL",
        projects=("controller",),
        registry=governance_lint_models.GovernanceLintReport(
            projects=("controller",), issues=(), status="PASS"
        ),
        repository=repository_policy_models.RepositoryPolicyReport(status="PASS", issues=()),
        product=ProductPolicyReport(status="PASS", products=(), open_items={}, issues=()),
        generation=project_static_pipeline_models.GenerationReport(status="PASS", issues=()),
        project_tests=project_static_pipeline_models.ProjectTestsReport(status="PASS", commands={}),
        source_capture=changed,
    )
    assert report.status == "FAIL"


def test_unbound_legacy_pipeline_report_remains_readable() -> None:
    report = project_static_pipeline_models.ProjectStaticPipelineReport(
        status="PASS",
        projects=("controller",),
        registry=governance_lint_models.GovernanceLintReport(
            projects=("controller",), issues=(), status="PASS"
        ),
        repository=repository_policy_models.RepositoryPolicyReport(status="PASS", issues=()),
        product=ProductPolicyReport(status="PASS", products=(), open_items={}, issues=()),
        generation=project_static_pipeline_models.GenerationReport(status="PASS", issues=()),
        project_tests=project_static_pipeline_models.ProjectTestsReport(status="PASS", commands={}),
    )

    assert report.source_capture is None


@pytest.mark.parametrize(
    ("issues", "status"),
    (((), "FAIL"), (("governance policy is incomplete",), "PASS")),
)
def test_governance_report_status_matches_retained_issues(
    issues: tuple[str, ...], status: Literal["PASS", "FAIL"]
) -> None:
    with pytest.raises(ValidationError, match="governance status must match whether issues"):
        governance_lint_models.GovernanceLintReport(
            projects=("controller",), issues=issues, status=status
        )


@pytest.mark.parametrize(
    ("issues", "status"),
    (((), "FAIL"), (("generation output is missing",), "PASS")),
)
def test_generation_report_status_matches_retained_issues(
    issues: tuple[str, ...], status: Literal["PASS", "FAIL"]
) -> None:
    with pytest.raises(ValidationError, match="generation status must match whether issues"):
        project_static_pipeline_models.GenerationReport(status=status, issues=issues)


def test_project_test_report_freezes_command_evidence_and_keeps_json_objects() -> None:
    assert (
        get_type_hints(project_static_pipeline_models.ProjectTestsReport, include_extras=True)[
            "commands"
        ]
        == CommandEvidenceInventory
    )

    commands = {
        "suite": CommandEvidence(
            argv=("python", "-m", "unittest"),
            started_utc="2026-12-05T16:00:00Z",
            returncode=0,
        )
    }
    report = project_static_pipeline_models.ProjectTestsReport(status="PASS", commands=commands)

    commands.clear()
    assert report.commands["suite"].returncode == 0
    with pytest.raises(TypeError):
        cast(MutableMapping[str, CommandEvidence], report.commands)["injected"] = CommandEvidence(
            argv=("python", "-m", "unittest"),
            started_utc="2026-12-05T16:00:01Z",
            returncode=1,
        )

    payload = report.model_dump(mode="json")
    assert isinstance(payload["commands"], dict)
    assert payload["execution_state"] == "EXECUTED"
    assert (
        project_static_pipeline_models.ProjectTestsReport.model_validate_json(
            report.model_dump_json()
        )
        == report
    )


def test_empty_project_test_report_is_explicitly_not_run_and_reads_legacy_payloads() -> None:
    report = project_static_pipeline_models.ProjectTestsReport.model_validate_json(
        json.dumps({"status": "PASS", "commands": {}})
    )

    assert report.status == "PASS"
    assert report.execution_state == "NOT_RUN"
    assert report.model_dump(mode="json")["execution_state"] == "NOT_RUN"

    completed = CommandEvidence(
        argv=("python", "-m", "unittest"),
        started_utc="2026-12-05T16:00:00Z",
        returncode=0,
    )
    legacy_completed = project_static_pipeline_models.ProjectTestsReport.model_validate_json(
        json.dumps({"status": "PASS", "commands": {"suite": completed.model_dump(mode="json")}})
    )
    assert legacy_completed.execution_state == "EXECUTED"


def test_project_test_execution_state_must_match_command_inventory() -> None:
    completed = CommandEvidence(
        argv=("python", "-m", "unittest"),
        started_utc="2026-12-05T16:00:00Z",
        returncode=0,
    ).model_dump(mode="json")
    for commands, execution_state in (({}, "EXECUTED"), ({"suite": completed}, "NOT_RUN")):
        with pytest.raises(ValidationError, match="execution_state must match"):
            project_static_pipeline_models.ProjectTestsReport.model_validate_json(
                json.dumps(
                    {
                        "status": "PASS",
                        "commands": commands,
                        "execution_state": execution_state,
                    }
                )
            )


@pytest.mark.parametrize(
    ("field", "failed_stage"),
    (
        (
            "registry",
            governance_lint_models.GovernanceLintReport(
                projects=("controller",), issues=("unreviewed",), status="FAIL"
            ),
        ),
        (
            "repository",
            repository_policy_models.RepositoryPolicyReport(status="FAIL", issues=("blocked",)),
        ),
        (
            "product",
            ProductPolicyReport(
                status="FAIL",
                products=(),
                open_items={},
                issues=(PolicyIssue(code="POLICY", location="project", message="blocked"),),
            ),
        ),
        (
            "generation",
            project_static_pipeline_models.GenerationReport(status="FAIL", issues=("blocked",)),
        ),
        (
            "project_tests",
            project_static_pipeline_models.ProjectTestsReport(status="FAIL", commands={}),
        ),
    ),
)
def test_passing_portable_aggregate_rejects_a_failed_stage(
    field: str, failed_stage: object
) -> None:
    values: dict[str, object] = {
        "status": "PASS",
        "projects": ("controller",),
        "registry": governance_lint_models.GovernanceLintReport(
            projects=("controller",), issues=(), status="PASS"
        ),
        "repository": repository_policy_models.RepositoryPolicyReport(status="PASS", issues=()),
        "product": ProductPolicyReport(status="PASS", products=(), open_items={}, issues=()),
        "generation": project_static_pipeline_models.GenerationReport(status="PASS", issues=()),
        "project_tests": project_static_pipeline_models.ProjectTestsReport(
            status="PASS", commands={}
        ),
    }
    values[field] = failed_stage

    with pytest.raises(ValidationError, match="cannot pass with non-PASS stages"):
        project_static_pipeline_models.ProjectStaticPipelineReport.model_validate(values)
