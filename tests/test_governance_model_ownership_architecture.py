"""Guard governance model ownership and compatibility exports."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from kicad_tooling.hwrepo import governance_models, hosted_governance_models, models
from tests.lint_architecture_support import IMPLEMENTATION_MAX_LINES, REPO_ROOT, line_count

pytestmark = pytest.mark.architecture

AUTHORED_MODELS = frozenset({"GovernanceRecord", "TeamPolicy"})
HOSTED_MODELS = frozenset({"HostedGovernanceCheck", "HostedGovernanceReport"})
HOSTED_CAPTURE_MODELS = frozenset(
    {"HostedApiCapture", "HostedApiObservation", "HostedGovernanceInputSource"}
)
MODEL_OWNERS = {
    "governance_models.py": (governance_models, AUTHORED_MODELS),
    "hosted_governance_models.py": (hosted_governance_models, HOSTED_MODELS),
}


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


def test_governance_model_owners_are_small_and_use_only_primitive_dependencies() -> None:
    expected_modules = {
        "governance_models.py": {"typing", "pydantic", "model_primitives"},
        "hosted_governance_models.py": {"typing", "pydantic", "model_primitives"},
    }
    for filename, (owner_module, model_names) in MODEL_OWNERS.items():
        owner = REPO_ROOT / "kicad_tooling/hwrepo" / filename
        classes = {
            node.name
            for node in ast.parse(owner.read_text(encoding="utf-8")).body
            if isinstance(node, ast.ClassDef)
        }

        assert line_count(owner) < IMPLEMENTATION_MAX_LINES
        assert model_names <= classes
        if filename == "hosted_governance_models.py":
            assert HOSTED_CAPTURE_MODELS <= classes
        assert _imported_modules(owner) == expected_modules[filename]
        assert all(
            getattr(owner_module, name).__module__ == owner_module.__name__ for name in model_names
        )


def test_governance_services_import_models_from_their_owners() -> None:
    package = REPO_ROOT / "kicad_tooling/hwrepo"
    expected_imports = {
        "governance_records.py": {"governance_models.py": AUTHORED_MODELS},
        "release.py": {"release_approval.py": {"ReleaseApprovalReview", "review_release_approval"}},
        "release_approval.py": {"governance_records.py": {"reviewers_are_independent"}},
        "hosted_governance.py": {
            "governance_records.py": {
                "read_governance_record_document",
                "read_governance_team_policy",
                "reviewed_value",
            },
            "hosted_governance_models.py": HOSTED_MODELS | {"HostedGovernanceInputSource"},
        },
        "hosted_governance_api.py": {
            "hosted_governance_models.py": {"HostedApiCapture", "HostedApiObservation"},
        },
    }
    for filename, imports in expected_imports.items():
        source = package / filename
        for owner, names in imports.items():
            assert names <= _imports(source, owner.removesuffix(".py"))

    registry = package / "models.py"
    owner_paths = {package / filename for filename in MODEL_OWNERS}
    violations: list[str] = []
    for source in (REPO_ROOT / "kicad_tooling").rglob("*.py"):
        if source in {registry, *owner_paths}:
            continue
        tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom) or node.module is None:
                continue
            if node.module not in {"models", "hwrepo.models", "kicad_tooling.hwrepo.models"}:
                continue
            imported = (AUTHORED_MODELS | HOSTED_MODELS).intersection(
                alias.name for alias in node.names
            )
            if imported:
                violations.append(
                    f"{source.relative_to(REPO_ROOT)}:{node.lineno}: {sorted(imported)}"
                )

    assert not violations, "Production imports must use governance model owners: " + "; ".join(
        violations
    )


def test_models_registry_reexports_preserve_governance_class_identity() -> None:
    for owner_module, model_names in MODEL_OWNERS.values():
        for name in model_names:
            assert getattr(models, name) is getattr(owner_module, name)

    registry = REPO_ROOT / "kicad_tooling/hwrepo/models.py"
    registry_classes = {
        node.name
        for node in ast.parse(registry.read_text(encoding="utf-8")).body
        if isinstance(node, ast.ClassDef)
    }
    assert not (AUTHORED_MODELS | HOSTED_MODELS) & registry_classes


def test_hosted_api_capture_models_remain_owned_without_registry_reexports() -> None:
    for name in HOSTED_CAPTURE_MODELS:
        assert (
            getattr(hosted_governance_models, name).__module__ == hosted_governance_models.__name__
        )

    registry = REPO_ROOT / "kicad_tooling/hwrepo/models.py"
    registry_names = {
        node.targets[0].id
        for node in ast.walk(ast.parse(registry.read_text(encoding="utf-8")))
        if isinstance(node, ast.Assign)
        and len(node.targets) == 1
        and isinstance(node.targets[0], ast.Name)
    }
    assert not HOSTED_CAPTURE_MODELS & registry_names
