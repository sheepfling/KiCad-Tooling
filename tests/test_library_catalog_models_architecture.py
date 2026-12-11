"""Guard the authored library catalog owner and registry compatibility."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from kicad_tooling.hwrepo import library_catalog_models, models

pytestmark = pytest.mark.architecture

_REPOSITORY_ROOT = Path(__file__).parents[1]
_LIBRARY_MODEL_NAMES = frozenset({"LibraryRecord", "LibrariesCatalog", "LibrarySbom"})


def test_library_catalog_models_have_a_primitive_only_boundary() -> None:
    path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/library_catalog_models.py"
    source = path.read_text(encoding="utf-8")
    imported_modules = {
        node.module
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.ImportFrom)
        and node.module is not None
        and node.module != "__future__"
    }

    assert len(source.splitlines()) < 500
    assert imported_modules == {"typing", "model_primitives"}


def test_production_modules_import_library_contracts_from_the_owner() -> None:
    compatibility_registry = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/models.py"
    violations: list[str] = []
    for source_root in (_REPOSITORY_ROOT / "kicad_tooling", _REPOSITORY_ROOT / "scripts"):
        for path in source_root.rglob("*.py"):
            if path == compatibility_registry:
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if not isinstance(node, ast.ImportFrom) or node.module not in {
                    "models",
                    "hwrepo.models",
                    "kicad_tooling.hwrepo.models",
                }:
                    continue
                imported = _LIBRARY_MODEL_NAMES.intersection(alias.name for alias in node.names)
                if imported:
                    names = ", ".join(sorted(imported))
                    violations.append(
                        f"{path.relative_to(_REPOSITORY_ROOT)}:{node.lineno}: {names}"
                    )

    assert not violations, "Production imports must use library_catalog_models: " + "; ".join(
        violations
    )


def test_registry_exports_and_library_catalog_json_remain_compatible() -> None:
    for name in _LIBRARY_MODEL_NAMES:
        assert getattr(models, name) is getattr(library_catalog_models, name)

    record = library_catalog_models.LibraryRecord(
        id="shared-library",
        version="1.0.0",
        path="shared/cad/example",
        owner="hardware-team",
        status="active",
        provenance_path="docs/library-provenance.md",
        provenance_sha256="0" * 64,
        licensing_path="LICENSES/example.txt",
        licensing_sha256="1" * 64,
    )
    catalog = library_catalog_models.LibrariesCatalog(schema_version="0.1", libraries=(record,))
    sbom = library_catalog_models.LibrarySbom(libraries=(record,))

    assert models.LibrariesCatalog.model_validate_json(catalog.model_dump_json()) == catalog
    assert models.LibrariesCatalog.model_json_schema() == (
        library_catalog_models.LibrariesCatalog.model_json_schema()
    )
    assert models.LibrarySbom.model_validate_json(sbom.model_dump_json()) == sbom
    assert sbom.build_authorized is False
