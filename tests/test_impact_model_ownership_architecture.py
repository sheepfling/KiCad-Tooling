"""Guard the changed-path planner contract's owner and compatibility boundary."""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo import impact_models, models
from kicad_tooling.hwrepo.impact_planning import impact_plan_request_from_options

pytestmark = pytest.mark.architecture

_ROOT = Path(__file__).parents[1]
_SCHEMA_SHA256 = "66e010f44d96ca71b4754620c204cb29079b2826cb053a37d9f2833d1184f8bd"
_REQUEST_MODEL_NAMES = frozenset(
    {
        "ImpactExplicitPathsRequest",
        "ImpactFullScopeRequest",
        "ImpactGitDiffRequest",
        "ImpactManualSelectionRequest",
    }
)
_MODEL_NAMES = frozenset({"ImpactPlan", *_REQUEST_MODEL_NAMES})


def _imports(path: Path, module: str) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    return {
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
        and node.module is not None
        and (node.module == module or node.module.endswith(f".{module}"))
        for alias in node.names
    }


def _imported_modules(path: Path) -> set[str]:
    return {
        node.module
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), filename=str(path)))
        if isinstance(node, ast.ImportFrom)
        and node.module is not None
        and node.module != "__future__"
    }


def test_impact_model_owner_is_small_and_leaf_owned() -> None:
    owner = _ROOT / "kicad_tooling/hwrepo/impact_models.py"

    assert len(owner.read_text(encoding="utf-8").splitlines()) < 500
    assert _imported_modules(owner) == {"typing", "model_primitives", "pydantic"}
    assert impact_models.ImpactPlan.__module__ == impact_models.__name__
    assert all(
        getattr(impact_models, name).__module__ == impact_models.__name__
        for name in _REQUEST_MODEL_NAMES
    )


def test_impact_planning_consumers_import_from_the_owner() -> None:
    expected: dict[str, set[str]] = {
        "kicad_tooling/hwrepo/impact.py": {"ImpactPlan"},
        "kicad_tooling/impact.py": {"ImpactPlan"},
        "kicad_tooling/hwrepo/mcp_planning.py": {"ImpactPlan"},
        "kicad_tooling/hwrepo/mcp_planning_tools.py": {"ImpactPlan"},
        "kicad_tooling/ci_hosted_planning.py": {
            "ImpactFullScopeRequest",
            "ImpactGitDiffRequest",
            "ImpactManualSelectionRequest",
            "ImpactPlan",
        },
    }
    for relative_path, model_names in expected.items():
        assert _imports(_ROOT / relative_path, "impact_models") == model_names

    registry = _ROOT / "kicad_tooling/hwrepo/models.py"
    violations: list[str] = []
    for source in (_ROOT / "kicad_tooling").rglob("*.py"):
        if source == registry:
            continue
        tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom) or node.module not in {
                "models",
                "hwrepo.models",
                "kicad_tooling.hwrepo.models",
            }:
                continue
            if _MODEL_NAMES.intersection(alias.name for alias in node.names):
                violations.append(f"{source.relative_to(_ROOT)}:{node.lineno}")

    assert not violations, "Production imports must use impact_models: " + "; ".join(violations)


def test_impact_planner_is_service_owned_beneath_cli_mcp_and_hosted_ci() -> None:
    service = _ROOT / "kicad_tooling/hwrepo/impact_planning.py"
    service_tree = ast.parse(service.read_text(encoding="utf-8"), filename=str(service))
    assert not any(
        isinstance(node, ast.ImportFrom) and node.level >= 2 and node.module == "impact"
        for node in ast.walk(service_tree)
    )
    assert _imports(service, "impact_models") == {
        "ImpactExplicitPathsRequest",
        "ImpactFullScopeRequest",
        "ImpactGitDiffRequest",
        "ImpactManualSelectionRequest",
        "ImpactPlan",
        "ImpactPlanRequest",
    }

    for relative_path in (
        "kicad_tooling/hwrepo/mcp_planning.py",
        "kicad_tooling/ci_hosted_planning.py",
    ):
        path = _ROOT / relative_path
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        imports = [node for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)]
        assert not any(node.level >= 2 and node.module == "impact" for node in imports)
        assert any(
            node.module is not None and node.module.endswith("impact_planning") for node in imports
        )

    cli = _ROOT / "kicad_tooling/impact.py"
    cli_imports = _imported_modules(cli)
    assert "hwrepo.impact_planning" in cli_imports


def test_flat_impact_options_build_one_typed_scope_request() -> None:
    assert impact_plan_request_from_options(base="main").scope == "git_diff"
    assert impact_plan_request_from_options(paths=("README.md",)).scope == "paths"
    assert impact_plan_request_from_options(full=True).scope == "full"
    assert impact_plan_request_from_options(select_project="controller").scope == "manual_selection"
    assert (
        impact_plan_request_from_options(select_product="status-indicator-system").scope
        == "manual_selection"
    )
    assert (
        impact_plan_request_from_options(select_tag="training", exclude_tag="legacy").scope
        == "manual_selection"
    )

    with pytest.raises(ValueError, match="Choose exactly one"):
        impact_plan_request_from_options()
    with pytest.raises(ValueError, match="exclude_tag requires"):
        impact_plan_request_from_options(full=True, exclude_tag="legacy")


def test_registry_identity_and_fail_closed_json_contract_are_preserved() -> None:
    assert models.ImpactPlan is impact_models.ImpactPlan
    plan = impact_models.ImpactPlan(
        scope="focused",
        projects=("sensor-board",),
        changed_paths=("kicad_tooling/hwrepo/impact.py",),
        reasons=("Known project input",),
    )
    restored = impact_models.ImpactPlan.model_validate_json(plan.model_dump_json())
    assert restored == plan
    assert restored.docs_changed is False
    schema = json.dumps(plan.model_json_schema(), sort_keys=True, separators=(",", ":"))
    assert hashlib.sha256(schema.encode("utf-8")).hexdigest() == _SCHEMA_SHA256

    with pytest.raises(ValidationError):
        impact_models.ImpactPlan(
            scope="focused",
            projects=("../sensor-board",),
            changed_paths=(),
            reasons=("Known project input",),
        )

    registry_classes = {
        node.name
        for node in ast.parse((_ROOT / "kicad_tooling/hwrepo/models.py").read_text()).body
        if isinstance(node, ast.ClassDef)
    }
    assert not (_MODEL_NAMES & registry_classes)
