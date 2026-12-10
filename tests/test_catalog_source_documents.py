"""Typed catalog reads retain exact source identity and freshness."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.catalog_source_documents import (
    CatalogSourceDocument,
    CatalogSourceIdentity,
    read_catalog_document,
    require_catalog_document_current,
)
from kicad_tooling.hwrepo.evidence import digest_bytes
from kicad_tooling.hwrepo.part_catalog_models import PartsCatalog

_ROOT = Path(__file__).resolve().parents[1]


def _function(path: str, name: str) -> ast.FunctionDef:
    tree = ast.parse((_ROOT / path).read_text(encoding="utf-8"))
    return next(
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name
    )


def test_catalog_document_binds_typed_value_to_exact_bytes(tmp_path: Path) -> None:
    raw = b'{"schema_version":"1","parts":[]}'
    source_path = tmp_path / "parts.json"
    source_path.write_bytes(raw)

    document = read_catalog_document(tmp_path, "parts.json", PartsCatalog)

    assert document.source.path == "parts.json"
    assert document.source.sha256 == digest_bytes(raw)
    assert document.value == PartsCatalog.model_validate_json(raw, strict=True)
    assert document.content is None
    require_catalog_document_current(tmp_path, document, label="Parts catalog")


def test_catalog_document_can_retain_bounded_bytes_for_an_artifact(tmp_path: Path) -> None:
    raw = b'{"schema_version":"1","parts":[]}'
    (tmp_path / "parts.json").write_bytes(raw)

    document = read_catalog_document(
        tmp_path,
        "parts.json",
        PartsCatalog,
        maximum_bytes=len(raw),
        retain_content=True,
    )

    assert document.content == raw
    assert document.maximum_bytes == len(raw)
    require_catalog_document_current(tmp_path, document, label="Parts catalog")


def test_catalog_change_invalidates_the_captured_document(tmp_path: Path) -> None:
    source_path = tmp_path / "parts.json"
    source_path.write_text('{"schema_version":"1","parts":[]}', encoding="utf-8")
    document = read_catalog_document(tmp_path, "parts.json", PartsCatalog)
    source_path.write_text('{"schema_version":"2","parts":[]}', encoding="utf-8")

    with pytest.raises(ValueError, match="Parts catalog source changed during operation"):
        require_catalog_document_current(tmp_path, document, label="Parts catalog")


def test_retained_content_must_match_its_source_identity() -> None:
    with pytest.raises(ValueError, match="differs from its source digest"):
        CatalogSourceDocument(
            source=CatalogSourceIdentity(path="parts.json", sha256=digest_bytes(b"old")),
            value=PartsCatalog(schema_version="1", parts=()),
            maximum_bytes=3,
            content=b"new",
        )


def test_project_catalog_readers_use_one_small_source_owner() -> None:
    owners = (
        ("kicad_tooling/hwrepo/catalog_source_documents.py", None),
        ("kicad_tooling/hwrepo/product_catalog_inputs.py", "capture_product_catalog_inputs"),
        ("kicad_tooling/hwrepo/library_catalog_source.py", "capture_library_catalog_source"),
        ("kicad_tooling/hwrepo/governance_records.py", "read_governance_catalog"),
    )
    for path, function_name in owners:
        assert len((_ROOT / path).read_text(encoding="utf-8").splitlines()) < 500
        if function_name is None:
            continue
        function = _function(path, function_name)
        calls = {
            node.func.id
            for node in ast.walk(function)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        }
        assert "read_catalog_document" in calls
        assert not calls.intersection({"read_regular_bytes", "parse_model_text"})


def test_product_repository_delegates_catalog_selection_to_its_owner() -> None:
    function = _function("kicad_tooling/hwrepo/product.py", "load_repository")
    calls = [
        node.func.id
        for node in ast.walk(function)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    ]

    assert calls.count("resolve_product_catalogs") == 1
    assert "capture_product_catalog_inputs" not in calls
