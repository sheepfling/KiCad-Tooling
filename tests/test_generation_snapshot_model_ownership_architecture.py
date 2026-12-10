"""Guard ownership and serialized contracts for retained generation snapshots."""

from __future__ import annotations

import ast
import hashlib
import json
from operator import setitem
from pathlib import Path
from types import MappingProxyType
from typing import Any, cast

import pytest

from kicad_tooling.hwrepo import generation_snapshot_models, models

pytestmark = pytest.mark.architecture

_ROOT = Path(__file__).parents[1]
_MODEL_NAMES = frozenset({"SnapshotManifest", "SnapshotVerification"})
_SCHEMA_SHA256 = {
    "SnapshotManifest": "2d5dd8ffb3dc2f3471a1eeb1fe232f6e4600ae2cd3c0cec9af3a8160ce71fb06",
    "SnapshotVerification": "4d7ad5301b613e695da18b974746324c8f07a764f25bff72654a639b62d22dd2",
}


def _import_modules(path: Path) -> set[str]:
    return {
        node.module
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.ImportFrom)
        and node.module is not None
        and node.module != "__future__"
    }


def test_snapshot_model_owner_has_closed_dependencies_and_reviewable_size() -> None:
    owner = _ROOT / "kicad_tooling/hwrepo/generation_snapshot_models.py"

    assert len(owner.read_text(encoding="utf-8").splitlines()) < 500
    assert _import_modules(owner) == {
        "collections.abc",
        "pydantic",
        "source_state_models",
        "types",
        "typing",
        "model_primitives",
    }


def test_generation_service_imports_contracts_from_the_owner() -> None:
    service_path = _ROOT / "kicad_tooling/hwrepo/generation.py"
    service = ast.parse(service_path.read_text(encoding="utf-8"))
    imports = {
        alias.name
        for node in ast.walk(service)
        if isinstance(node, ast.ImportFrom) and node.module == "generation_snapshot_models"
        for alias in node.names
    }
    assert _MODEL_NAMES <= imports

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
                imported = _MODEL_NAMES.intersection(alias.name for alias in node.names)
                if imported:
                    violations.append(
                        f"{path.relative_to(_ROOT)}:{node.lineno}: {sorted(imported)}"
                    )

    assert not violations, "Import snapshot contracts from their owner: " + "; ".join(violations)


def test_compatibility_exports_keep_schema_and_non_authorizing_round_trips() -> None:
    for name in _MODEL_NAMES:
        owner_model = getattr(generation_snapshot_models, name)
        assert getattr(models, name) is owner_model
        assert owner_model.__module__.endswith("generation_snapshot_models")
        schema = json.dumps(owner_model.model_json_schema(), sort_keys=True, separators=(",", ":"))
        assert hashlib.sha256(schema.encode("utf-8")).hexdigest() == _SCHEMA_SHA256[name]

    manifest = generation_snapshot_models.SnapshotManifest(
        commit="abc123",
        working_tree_clean=False,
        git_status=" M README.md",
        python_version="3.11",
        policy_version="1.3.2",
        products=("battery-system",),
        checks={"product_policy": "PASS", "kicad": "NOT_RUN"},
        sources_sha256={},
        artifacts_sha256={},
    )
    restored_manifest = models.SnapshotManifest.model_validate_json(manifest.model_dump_json())
    assert restored_manifest == manifest
    assert restored_manifest.build_authorized is False
    assert restored_manifest.checks["kicad"] == "NOT_RUN"

    verification = generation_snapshot_models.SnapshotVerification(
        status="PASS",
        artifacts=2,
        scope="artifact_integrity_only_not_authenticity_or_source_reconstruction",
    )
    restored_verification = models.SnapshotVerification.model_validate_json(
        verification.model_dump_json()
    )
    assert restored_verification == verification
    assert restored_verification.build_authorized is False


def test_snapshot_manifest_defensively_freezes_checks_and_digest_inventories() -> None:
    checks = {"product_policy": "PASS"}
    sources = {"catalog/products.json": "a" * 64}
    artifacts = {"generated/products.json": "b" * 64}
    manifest = generation_snapshot_models.SnapshotManifest(
        commit="abc123",
        working_tree_clean=True,
        git_status="",
        python_version="3.11",
        policy_version="1.3.2",
        products=("battery-system",),
        checks=checks,
        sources_sha256=sources,
        artifacts_sha256=artifacts,
    )

    checks["product_policy"] = "FAIL"
    sources.clear()
    artifacts.clear()

    assert manifest.checks["product_policy"] == "PASS"
    assert manifest.sources_sha256 == {"catalog/products.json": "a" * 64}
    assert manifest.artifacts_sha256 == {"generated/products.json": "b" * 64}
    for inventory, key in (
        (manifest.checks, "product_policy"),
        (manifest.sources_sha256, "catalog/products.json"),
        (manifest.artifacts_sha256, "generated/products.json"),
    ):
        assert isinstance(inventory, MappingProxyType)
        with pytest.raises(TypeError):
            setitem(cast(Any, inventory), key, "c" * 64)

    restored = generation_snapshot_models.SnapshotManifest.model_validate_json(
        manifest.model_dump_json()
    )
    assert restored == manifest
