"""Guard part-selection model ownership, compatibility, and JSON contracts."""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path
from types import MappingProxyType

import pytest

from kicad_tooling.hwrepo import models, part_selection_models

pytestmark = pytest.mark.architecture

_ROOT = Path(__file__).parents[1]
_MODEL_NAMES = (
    "PartCadComponent",
    "PartSourceEdit",
    "PartCadChanges",
    "PartSelectionAssignment",
    "PartSelectionMap",
    "PartPickerItem",
    "PartPickerReport",
    "PartSelectionReport",
)
_SCHEMA_SHA256 = {
    "PartCadComponent": "af705c46a39316c2e123d019df4527b2f0bbd2a10afdf7d1839a7d549e6d602f",
    "PartSourceEdit": "a8394818d271a3bf7c40cb2a34e551758dbded523f784c6716e5d502f0bc1ad5",
    "PartCadChanges": "739c9af95a2a9ba4a999f2ee1b6b3df0cf14d70a1089103e386a5fbc01a27aed",
    "PartSelectionAssignment": "9d0a9d355428681249a78df8275d5bce69fef9422838e3da00cafdb22cb8d6e8",
    "PartSelectionMap": "b6001c196f17326f89c7a7c90c1c3b54191a24ee2979e35f9fd520de92d31f18",
    "PartPickerItem": "818a419eb298cf9f6af6e76c66a25a6bd40e6a5c58bc588d6f3fa8d67ad78a33",
    "PartPickerReport": "94ff0bdfe5c8e1b6b9033984425645411152c871a3cb945a3df83b3dc9d4e124",
    "PartSelectionReport": "edcc97a7bca81513e72d7980d783133fadf859ba92819cfa49a2972da08c373e",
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


def test_part_selection_model_owner_has_bounded_size_and_domain_dependencies() -> None:
    owner = _ROOT / "kicad_tooling/hwrepo/part_selection_models.py"

    assert len(owner.read_text(encoding="utf-8").splitlines()) < 500
    assert _imported_modules(owner) == {
        "pydantic",
        "typing",
        "contract_coach_models",
        "model_primitives",
        "part_catalog_models",
        "purchasing_preference_models",
        "source_state_models",
    }
    assert all(
        getattr(part_selection_models, name).__module__ == part_selection_models.__name__
        for name in _MODEL_NAMES
    )


def test_part_selection_services_import_models_from_the_owner() -> None:
    package = _ROOT / "kicad_tooling/hwrepo"
    expected_imports = {
        "part_picker.py": set(_MODEL_NAMES) - {"PartCadChanges"},
        "part_cad.py": {"PartCadChanges", "PartCadComponent", "PartSourceEdit"},
        "parts_assistant.py": {
            "PartPickerReport",
            "PartSelectionAssignment",
            "PartSelectionMap",
        },
        "part_picker_view.py": {"PartPickerReport", "PartSelectionReport"},
        "mcp_parts_extensions.py": {
            "PartPickerReport",
            "PartSelectionAssignment",
            "PartSelectionMap",
            "PartSelectionReport",
        },
        "mcp_parts_tools.py": {
            "PartPickerReport",
            "PartSelectionAssignment",
            "PartSelectionReport",
        },
    }
    for filename, names in expected_imports.items():
        assert names <= _imports(package / filename, "part_selection_models")

    registry = package / "models.py"
    owner = package / "part_selection_models.py"
    violations: list[str] = []
    for source in (_ROOT / "kicad_tooling").rglob("*.py"):
        if source in {registry, owner}:
            continue
        tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom) or node.module not in {
                "models",
                "hwrepo.models",
                "kicad_tooling.hwrepo.models",
            }:
                continue
            imported = set(_MODEL_NAMES).intersection(alias.name for alias in node.names)
            if imported:
                violations.append(f"{source.relative_to(_ROOT)}:{node.lineno}: {sorted(imported)}")

    assert not violations, "Production imports must use the part-selection owner: " + "; ".join(
        violations
    )


def test_registry_identity_and_pre_move_schemas_are_preserved() -> None:
    for name in _MODEL_NAMES:
        owner_model = getattr(part_selection_models, name)
        assert getattr(models, name) is owner_model
        schema = json.dumps(owner_model.model_json_schema(), sort_keys=True, separators=(",", ":"))
        assert hashlib.sha256(schema.encode("utf-8")).hexdigest() == _SCHEMA_SHA256[name]

    plan = part_selection_models.PartSelectionMap(
        project_id="demo",
        preconditions={"project.kicad_pro": None},
        assignments=(
            part_selection_models.PartSelectionAssignment(reference="U1", part_id="sensor"),
        ),
    )
    restored_plan = part_selection_models.PartSelectionMap.model_validate_json(
        plan.model_dump_json()
    )
    assert restored_plan == plan
    assert isinstance(restored_plan.preconditions, MappingProxyType)
    assert isinstance(restored_plan.after_hashes, MappingProxyType)

    report = part_selection_models.PartSelectionReport(
        status="BLOCKED",
        project_id="demo",
        receipt_dir="build/parts/review",
    )
    assert models.PartSelectionReport.model_validate_json(report.model_dump_json()) == report

    registry = _ROOT / "kicad_tooling/hwrepo/models.py"
    registry_classes = {
        node.name
        for node in ast.parse(registry.read_text(encoding="utf-8")).body
        if isinstance(node, ast.ClassDef)
    }
    assert not set(_MODEL_NAMES) & registry_classes
