"""Guard ownership, compatibility, and schemas for MCP response contracts."""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path

import pytest

from kicad_tooling.hwrepo import mcp_response_models, models
from kicad_tooling.hwrepo.governance_lint_models import GovernanceLintReport
from kicad_tooling.hwrepo.native_project_check_models import (
    CheckAllSummary,
    ProjectCheckSummary,
)
from kicad_tooling.hwrepo.product_models import ProductPolicyReport
from kicad_tooling.hwrepo.project_static_pipeline_models import (
    GenerationReport,
    ProjectStaticPipelineReport,
    ProjectTestsReport,
)
from kicad_tooling.hwrepo.repository_policy_models import RepositoryPolicyReport

pytestmark = pytest.mark.architecture

_ROOT = Path(__file__).parents[1]
_MODEL_NAMES = (
    "McpArtifactEntry",
    "McpArtifactList",
    "McpScopeReport",
    "McpGenerationReport",
    "McpNativeScopeReport",
)
_SCHEMA_SHA256 = {
    "McpArtifactEntry": "40a1b92f75efa029528653c3b34e432a7581150aaeaf1051acb7c57c172ae3ad",
    "McpArtifactList": "1b441e01f038874d25f745f41d161b12387809f40f530560fd49411ee8605c23",
    "McpScopeReport": "79d094e786ebf05aad52080f1845f812767a96b924e3f61f5b6a4985f0f4e96b",
    "McpGenerationReport": "5f4f68ebf127305d35422edc4eda648b3958b2da09450207de5e5353ba269e73",
    # Schema-v2 native check receipts add per-project summary byte digests.
    "McpNativeScopeReport": "41d8f7c94f2f86c2f85d09340e1f88de4c13ca676a1188c782be229bc6aa3e8b",
}


def _imports(path: Path) -> set[str]:
    return {
        node.module
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), filename=str(path)))
        if isinstance(node, ast.ImportFrom)
        and node.module is not None
        and node.module != "__future__"
    }


def test_mcp_response_model_owner_has_narrow_dependencies_and_reviewable_size() -> None:
    owner_path = _ROOT / "kicad_tooling/hwrepo/mcp_response_models.py"

    assert len(owner_path.read_text(encoding="utf-8").splitlines()) < 500
    assert _imports(owner_path) == {
        "typing",
        "model_primitives",
        "native_project_check_models",
        "project_static_pipeline_models",
        "static_pipeline_models",
    }
    for name in _MODEL_NAMES:
        assert getattr(mcp_response_models, name).__module__ == mcp_response_models.__name__


def test_production_consumers_import_mcp_response_models_from_the_owner() -> None:
    registry = _ROOT / "kicad_tooling/hwrepo/models.py"
    violations: list[str] = []

    for root_name in ("kicad_tooling", "scripts"):
        for path in (_ROOT / root_name).rglob("*.py"):
            if path == registry:
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if not isinstance(node, ast.ImportFrom) or node.module not in {
                    "models",
                    "hwrepo.models",
                    "kicad_tooling.hwrepo.models",
                }:
                    continue
                imported = set(_MODEL_NAMES).intersection(alias.name for alias in node.names)
                if imported:
                    violations.append(
                        f"{path.relative_to(_ROOT)}:{node.lineno}: {sorted(imported)}"
                    )

    assert not violations, "Import MCP response models from their owner: " + "; ".join(violations)


def test_registry_identity_current_schemas_and_report_round_trips_are_preserved() -> None:
    for name in _MODEL_NAMES:
        owner_model = getattr(mcp_response_models, name)
        assert getattr(models, name) is owner_model
        schema = json.dumps(owner_model.model_json_schema(), sort_keys=True, separators=(",", ":"))
        assert hashlib.sha256(schema.encode("utf-8")).hexdigest() == _SCHEMA_SHA256[name]

    artifact = mcp_response_models.McpArtifactList(
        directory="build/reports",
        entries=(mcp_response_models.McpArtifactEntry(path="report.json", kind="file"),),
        offset=0,
        total_entries=1,
        truncated=False,
    )
    restored_artifact = mcp_response_models.McpArtifactList.model_validate_json(
        artifact.model_dump_json()
    )
    assert restored_artifact == artifact
    assert restored_artifact.build_authorized is False

    project_report = ProjectStaticPipelineReport(
        status="PASS",
        projects=("controller",),
        registry=GovernanceLintReport(projects=("controller",), issues=(), status="PASS"),
        repository=RepositoryPolicyReport(status="PASS", issues=()),
        product=ProductPolicyReport(status="PASS", products=(), open_items={}, issues=()),
        generation=GenerationReport(status="PASS", issues=()),
        project_tests=ProjectTestsReport(status="PASS", commands={}),
    )
    scope = mcp_response_models.McpScopeReport(
        status="PASS",
        run_directory="build/run-1",
        report=project_report,
    )
    restored_scope = mcp_response_models.McpScopeReport.model_validate_json(scope.model_dump_json())
    assert restored_scope == scope
    assert restored_scope.build_authorized is False

    generation = mcp_response_models.McpGenerationReport(
        directory="build/views/run-1",
        files=("products.json",),
    )
    assert (
        mcp_response_models.McpGenerationReport.model_validate_json(generation.model_dump_json())
        == generation
    )
    assert generation.build_authorized is False

    native_report = CheckAllSummary(
        governance=GovernanceLintReport(projects=("controller",), issues=(), status="PASS"),
        repository=RepositoryPolicyReport(status="PASS", issues=()),
        product_policy=ProductPolicyReport(status="PASS", products=(), open_items={}, issues=()),
        projects=(
            ProjectCheckSummary(
                id="controller",
                status="PASS",
                summary="build/native/summary.json",
                summary_sha256="a" * 64,
            ),
        ),
        status="PASS",
    )
    native_scope = mcp_response_models.McpNativeScopeReport(
        status="PASS",
        run_directory="build/native/run-1",
        report=native_report,
    )
    restored_native = mcp_response_models.McpNativeScopeReport.model_validate_json(
        native_scope.model_dump_json()
    )
    assert restored_native == native_scope
    assert restored_native.build_authorized is False
