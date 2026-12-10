"""Guard ownership and wire compatibility for automatic CAD models."""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path

import pytest

from kicad_tooling.hwrepo import auto_cad_models, models

pytestmark = pytest.mark.architecture

_ROOT = Path(__file__).parents[1]
_MODEL_NAMES = (
    "AutoCadItem",
    "AutoCadPlan",
    "AutoCadAsset",
    "AutoCadProvenance",
    "AutoCadReport",
)
_SCHEMA_SHA256 = {
    "AutoCadItem": "a185ef8fef1b9c8334b0a90f1debbc0fc10048f50c4fb01481fd1685fa4370d1",
    "AutoCadPlan": "386de7c891735f61d3b9d69ff90416429fd171c224ab73200f9af21716576a6a",
    "AutoCadAsset": "281e9dabf1319f23edeb25d3516f7da48ea607adaccd35d7140659270f31324a",
    "AutoCadProvenance": "9ce35152a37076359aefc0af8cfd52ea732724b431e76a0eaa3fdf9c2a4fdb03",
    "AutoCadReport": "63bbb3697a46e6f93a90572f743c732a349fd9b91a2d1848d3467364904f9fd1",
}


def _imports(path: Path) -> set[str]:
    return {
        node.module
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), filename=str(path)))
        if isinstance(node, ast.ImportFrom)
        and node.module is not None
        and node.module != "__future__"
    }


def test_auto_cad_models_have_domain_dependencies_and_reviewable_size() -> None:
    owner_path = _ROOT / "kicad_tooling/hwrepo/auto_cad_models.py"

    assert len(owner_path.read_text(encoding="utf-8").splitlines()) < 500
    assert _imports(owner_path) == {
        "typing",
        "model_primitives",
        "source_state_models",
    }
    for name in _MODEL_NAMES:
        assert getattr(auto_cad_models, name).__module__ == auto_cad_models.__name__


def test_production_consumers_import_auto_cad_models_from_the_owner() -> None:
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

    assert not violations, "Import automatic CAD models from their owner: " + "; ".join(violations)


def test_registry_exports_keep_model_identity_and_pre_move_schemas() -> None:
    for name in _MODEL_NAMES:
        owner_model = getattr(auto_cad_models, name)
        assert getattr(models, name) is owner_model
        schema = json.dumps(owner_model.model_json_schema(), sort_keys=True, separators=(",", ":"))
        assert hashlib.sha256(schema.encode("utf-8")).hexdigest() == _SCHEMA_SHA256[name]

    assert auto_cad_models.AutoCadProvenance.model_fields["physical_fit_verified"].default is False
    assert auto_cad_models.AutoCadReport.model_fields["build_authorized"].default is False
