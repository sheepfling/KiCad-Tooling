"""Guard the native toolchain assessment model's capability ownership."""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path

import pytest

from kicad_tooling import check_toolchain
from kicad_tooling.hwrepo import models, native_toolchain_models

pytestmark = pytest.mark.architecture

_ROOT = Path(__file__).parents[1]
_SCHEMA_SHA256 = "0d840d5a482d779c79675a24f144a305821103686df5562ee10e20965f568c87"


def _imports(path: Path) -> set[str]:
    return {
        node.module
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.ImportFrom)
        and node.module is not None
        and node.module != "__future__"
    }


def test_toolchain_model_owner_is_leaf_and_reviewable() -> None:
    owner = _ROOT / "kicad_tooling/hwrepo/native_toolchain_models.py"

    assert len(owner.read_text(encoding="utf-8").splitlines()) < 500
    assert _imports(owner) == {"typing", "model_primitives"}


def test_native_toolchain_consumers_import_the_owner_directly() -> None:
    expected_modules = {
        "kicad_tooling/hwrepo/native_toolchain.py": "native_toolchain_models",
        "kicad_tooling/check_toolchain.py": "hwrepo.native_toolchain_models",
    }
    for relative, expected_module in expected_modules.items():
        path = _ROOT / relative
        imports = {
            alias.name
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
            if isinstance(node, ast.ImportFrom) and node.module == expected_module
            for alias in node.names
        }
        assert "ToolchainAssessment" in imports

    registry = _ROOT / "kicad_tooling/hwrepo/models.py"
    violations: list[str] = []
    for production_root in (_ROOT / "kicad_tooling", _ROOT / "scripts"):
        for path in production_root.rglob("*.py"):
            if path == registry:
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if not isinstance(node, ast.ImportFrom) or node.module not in {
                    "models",
                    "hwrepo.models",
                    "kicad_tooling.hwrepo.models",
                }:
                    continue
                if "ToolchainAssessment" in {alias.name for alias in node.names}:
                    violations.append(f"{path.relative_to(_ROOT)}:{node.lineno}")
    assert not violations, "Import ToolchainAssessment from its owner: " + "; ".join(violations)


def test_registry_and_cli_exports_preserve_schema_and_version_assessment() -> None:
    owner = native_toolchain_models.ToolchainAssessment
    assert models.ToolchainAssessment is owner
    assert check_toolchain.ToolchainAssessment is owner
    schema = json.dumps(owner.model_json_schema(), sort_keys=True, separators=(",", ":"))
    assert hashlib.sha256(schema.encode("utf-8")).hexdigest() == _SCHEMA_SHA256

    assessment = owner(
        toolchain_id="approved",
        expected_version="10.0.5",
        observed_version=None,
        desktop_editing_allowed=False,
        status="FAIL",
        next_action="Do not save or convert this project.",
    )
    restored = models.ToolchainAssessment.model_validate_json(assessment.model_dump_json())
    assert restored == assessment
    assert restored.observed_version is None
    assert restored.desktop_editing_allowed is False
