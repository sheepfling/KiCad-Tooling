"""Guard doctor and native project-summary model ownership."""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo import doctor_models, models, native_project_check_models
from kicad_tooling.hwrepo.governance_lint_models import GovernanceLintReport
from kicad_tooling.hwrepo.policy_issue_models import PolicyIssue
from kicad_tooling.hwrepo.product_models import ProductPolicyReport
from kicad_tooling.hwrepo.repository_policy_models import RepositoryPolicyReport

pytestmark = pytest.mark.architecture

_ROOT = Path(__file__).parents[1]
_MODEL_NAMES = frozenset(
    {"CheckAllSummary", "EnvironmentCheck", "ProjectCheckSummary", "TemplateDoctorReport"}
)


def _imports(path: Path) -> set[str]:
    return {
        node.module
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.ImportFrom)
        and node.module is not None
        and node.module != "__future__"
    }


def test_doctor_and_native_summary_owners_have_explicit_dependencies() -> None:
    doctor_owner = _ROOT / "kicad_tooling/hwrepo/doctor_models.py"
    native_owner = _ROOT / "kicad_tooling/hwrepo/native_project_check_models.py"

    assert len(doctor_owner.read_text(encoding="utf-8").splitlines()) < 500
    assert len(native_owner.read_text(encoding="utf-8").splitlines()) < 500
    assert _imports(doctor_owner) == {"typing", "model_primitives"}
    assert _imports(native_owner) == {
        "pathlib",
        "typing",
        "pydantic",
        "governance_lint_models",
        "model_primitives",
        "product_models",
        "repository_policy_models",
    }


def test_production_services_import_doctor_and_native_reports_from_owners() -> None:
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

    assert not violations, "Import operation reports from their owners: " + "; ".join(violations)


def test_models_registry_preserves_identity_and_json_contracts() -> None:
    assert models.EnvironmentCheck is doctor_models.EnvironmentCheck
    assert models.TemplateDoctorReport is doctor_models.TemplateDoctorReport
    assert models.ProjectCheckSummary is native_project_check_models.ProjectCheckSummary
    assert models.CheckAllSummary is native_project_check_models.CheckAllSummary

    doctor = doctor_models.TemplateDoctorReport(
        native_requested=False,
        status="PASS",
        checks=(
            doctor_models.EnvironmentCheck(
                id="python",
                required=True,
                status="PASS",
                expected="Python 3.11 or newer",
                observed="3.11.9",
                next_action="Continue",
            ),
        ),
    )
    native = native_project_check_models.CheckAllSummary(
        governance=GovernanceLintReport(projects=("board",), issues=(), status="PASS"),
        repository=RepositoryPolicyReport(status="PASS", issues=()),
        product_policy=ProductPolicyReport(status="PASS", products=(), open_items={}, issues=()),
        projects=(
            native_project_check_models.ProjectCheckSummary(
                id="board",
                status="PASS",
                summary="build/native/board.json",
                summary_sha256="a" * 64,
            ),
        ),
        status="PASS",
    )

    assert models.TemplateDoctorReport.model_validate_json(doctor.model_dump_json()) == doctor
    assert models.CheckAllSummary.model_validate_json(native.model_dump_json()) == native


def test_schema_two_requires_project_summary_digests() -> None:
    with pytest.raises(ValidationError, match="require each summary digest"):
        native_project_check_models.CheckAllSummary(
            governance=GovernanceLintReport(projects=("board",), issues=(), status="PASS"),
            repository=RepositoryPolicyReport(status="PASS", issues=()),
            product_policy=ProductPolicyReport(
                status="PASS", products=(), open_items={}, issues=()
            ),
            projects=(
                native_project_check_models.ProjectCheckSummary(
                    id="board", status="PASS", summary="build/native/board/summary.json"
                ),
            ),
            status="PASS",
        )


def test_schema_one_remains_readable_without_summary_digests() -> None:
    current = native_project_check_models.CheckAllSummary(
        governance=GovernanceLintReport(projects=("board",), issues=(), status="PASS"),
        repository=RepositoryPolicyReport(status="PASS", issues=()),
        product_policy=ProductPolicyReport(status="PASS", products=(), open_items={}, issues=()),
        projects=(
            native_project_check_models.ProjectCheckSummary(
                id="board",
                status="PASS",
                summary="build/native/board/summary.json",
                summary_sha256="a" * 64,
            ),
        ),
        status="PASS",
    )
    legacy = current.model_dump(mode="json")
    legacy["schema_version"] = "1"
    legacy["projects"][0].pop("summary_sha256")

    parsed = native_project_check_models.CheckAllSummary.model_validate_json(json.dumps(legacy))

    assert parsed.schema_version == "1"
    assert parsed.projects[0].summary_sha256 is None


@pytest.mark.parametrize(
    ("field", "failed_value"),
    (
        (
            "governance",
            GovernanceLintReport(
                projects=("board",),
                issues=("governance policy is incomplete",),
                status="FAIL",
            ),
        ),
        ("repository", RepositoryPolicyReport(status="FAIL", issues=("repository failed",))),
        (
            "product_policy",
            ProductPolicyReport(
                status="FAIL",
                products=(),
                open_items={},
                issues=(PolicyIssue(code="POLICY", location="project", message="blocked"),),
            ),
        ),
        (
            "projects",
            (
                native_project_check_models.ProjectCheckSummary(
                    id="board",
                    status="FAIL",
                    summary="build/native/board/summary.json",
                    summary_sha256="a" * 64,
                ),
            ),
        ),
    ),
)
def test_schema_two_pass_requires_every_native_check_to_pass(
    field: str, failed_value: object
) -> None:
    values: dict[str, object] = {
        "governance": GovernanceLintReport(projects=("board",), issues=(), status="PASS"),
        "repository": RepositoryPolicyReport(status="PASS", issues=()),
        "product_policy": ProductPolicyReport(status="PASS", products=(), open_items={}, issues=()),
        "projects": (
            native_project_check_models.ProjectCheckSummary(
                id="board",
                status="PASS",
                summary="build/native/board/summary.json",
                summary_sha256="a" * 64,
            ),
        ),
        "status": "PASS",
        "schema_version": "2",
    }
    values[field] = failed_value

    with pytest.raises(ValidationError, match="cannot pass with incomplete checks"):
        native_project_check_models.CheckAllSummary.model_validate(values)


def test_schema_one_preserves_legacy_aggregate_status() -> None:
    legacy = {
        "schema_version": "1",
        "governance": {"projects": ["board"], "issues": [], "status": "PASS"},
        "repository": {"status": "PASS", "issues": []},
        "product_policy": {
            "status": "PASS",
            "products": [],
            "open_items": {},
            "issues": [],
        },
        "projects": [
            {
                "id": "board",
                "status": "FAIL",
                "summary": "build/native/board/summary.json",
            }
        ],
        "status": "PASS",
    }

    parsed = native_project_check_models.CheckAllSummary.model_validate_json(json.dumps(legacy))

    assert parsed.schema_version == "1"
    assert parsed.status == "PASS"
    assert parsed.projects[0].status == "FAIL"
