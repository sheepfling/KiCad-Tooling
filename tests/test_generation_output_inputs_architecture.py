"""Generation catalog bytes and projection inputs keep one typed source route."""

from __future__ import annotations

import ast
import shutil
from collections.abc import MutableMapping
from pathlib import Path
from types import MappingProxyType
from typing import cast

import pytest

from kicad_tooling.hwrepo import generation, generation_output_inputs
from kicad_tooling.hwrepo.contracts import read_regular_bytes, repo_path
from kicad_tooling.hwrepo.discovery import ProjectRegistrySnapshot, load_registry_snapshot
from kicad_tooling.hwrepo.evidence import digest_bytes
from kicad_tooling.hwrepo.generation_outputs import expected_outputs_from_repository
from kicad_tooling.hwrepo.library_catalog_source import (
    LibraryCatalogSource,
    capture_library_catalog_source,
    require_library_catalog_source_current,
)
from kicad_tooling.hwrepo.product_catalog_inputs import (
    ProductCatalogInputs,
)
from tests.support import reference_root

pytestmark = pytest.mark.architecture

_ROOT = Path(__file__).resolve().parents[1]


def _reference_root() -> Path:
    """Resolve the public fixture checkout only when a behavior test needs it."""
    return reference_root()


def _tree(path: str) -> ast.Module:
    return ast.parse((_ROOT / path).read_text(encoding="utf-8"))


def _function(tree: ast.Module, name: str) -> ast.FunctionDef:
    return next(
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name
    )


def _called_names(function: ast.FunctionDef) -> set[str]:
    return {
        node.func.id
        for node in ast.walk(function)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }


def test_library_catalog_source_uses_the_configured_path_and_exact_bytes() -> None:
    root = _reference_root()
    snapshot = load_registry_snapshot(root)
    source = capture_library_catalog_source(root, snapshot)
    content, _ = read_regular_bytes(repo_path(root, source.path))

    assert source.path == snapshot.registry.catalogs.libraries
    assert source.sha256 == digest_bytes(content)
    assert source.catalog.libraries


def test_library_catalog_change_invalidates_its_capture(tmp_path: Path) -> None:
    root = _reference_root()
    snapshot = load_registry_snapshot(root)
    original = repo_path(root, snapshot.registry.catalogs.libraries)
    destination = repo_path(tmp_path, snapshot.registry.catalogs.libraries)
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(original, destination)
    content, _ = read_regular_bytes(destination)
    captured = LibraryCatalogSource(
        path=snapshot.registry.catalogs.libraries,
        sha256=digest_bytes(content),
        catalog=capture_library_catalog_source(root, snapshot).catalog,
    )

    destination.write_bytes(content + b"\n")

    with pytest.raises(ValueError, match="changed during operation"):
        require_library_catalog_source_current(tmp_path, captured)


def test_generation_repository_retains_the_same_product_catalog_capture(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original_capture = generation_output_inputs.capture_product_catalog_inputs
    captured: list[ProductCatalogInputs] = []

    def capture_catalogs(
        root: Path,
        snapshot: ProjectRegistrySnapshot,
        *,
        retain_parts_bytes: bool = False,
    ) -> ProductCatalogInputs:
        inputs = original_capture(
            root,
            snapshot,
            retain_parts_bytes=retain_parts_bytes,
        )
        captured.append(inputs)
        return inputs

    monkeypatch.setattr(
        generation_output_inputs,
        "capture_product_catalog_inputs",
        capture_catalogs,
    )

    inputs = generation_output_inputs.capture_generation_output_inputs(_reference_root(), ())

    assert len(captured) == 1
    assert inputs.catalog_inputs is captured[0]
    assert inputs.repository.catalog_inputs is captured[0]
    assert captured[0].parts.source.path == inputs.registry_snapshot.registry.catalogs.parts
    assert (
        captured[0].interfaces.source.path == inputs.registry_snapshot.registry.catalogs.interfaces
    )


def test_selected_project_generation_does_not_capture_the_global_catalog(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def reject_catalog_capture(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("selected-project generation captured the global library catalog")

    monkeypatch.setattr(
        generation_output_inputs,
        "capture_library_catalog_source",
        reject_catalog_capture,
    )

    inputs = generation_output_inputs.capture_generation_output_inputs(_reference_root(), ())
    projected = expected_outputs_from_repository(inputs.repository, ())
    assert isinstance(projected, MappingProxyType)
    with pytest.raises(TypeError):
        cast(MutableMapping[str, bytes], projected)["manual.json"] = b"{}"

    outputs = generation.expected_outputs(_reference_root(), ())

    assert isinstance(outputs, dict)
    assert "generated/library-sbom-v1.json" not in outputs
    assert not any(path.startswith("schemas/") for path in outputs)


def test_output_projection_is_pure_and_capture_supplies_a_registry_snapshot() -> None:
    outputs = _tree("kicad_tooling/hwrepo/generation_outputs.py")
    assert not any(
        isinstance(node, ast.ImportFrom)
        and node.module in {"discovery", "generation_output_inputs", "library_catalog_source"}
        for node in outputs.body
    )
    projection = _function(outputs, "expected_outputs_from_repository")
    calls = _called_names(projection)
    assert not calls.intersection(
        {"load_registry", "load_registry_snapshot", "load_repository", "read_model", "repo_path"}
    )

    inputs = _tree("kicad_tooling/hwrepo/generation_output_inputs.py")
    capture = _function(inputs, "capture_generation_output_inputs")
    repository_calls = [
        node
        for node in ast.walk(capture)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "load_repository"
    ]
    assert len(repository_calls) == 1
    assert any(keyword.arg == "registry_snapshot" for keyword in repository_calls[0].keywords)
    assert any(keyword.arg == "catalog_inputs" for keyword in repository_calls[0].keywords)
    capture_calls = [
        node
        for node in ast.walk(capture)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "capture_product_catalog_inputs"
    ]
    assert len(capture_calls) == 1

    for path in (
        "kicad_tooling/hwrepo/generation.py",
        "kicad_tooling/hwrepo/library_catalog_source.py",
        "kicad_tooling/hwrepo/generation_output_inputs.py",
        "tests/test_generation_output_inputs_architecture.py",
    ):
        assert len((_ROOT / path).read_text(encoding="utf-8").splitlines()) < 500


def test_generated_outputs_use_a_named_read_only_path_contract() -> None:
    outputs = _tree("kicad_tooling/hwrepo/generation_outputs.py")
    contract = next(
        node
        for node in outputs.body
        if isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and node.target.id == "ExpectedGeneratedFilesByRepositoryPath"
    )
    assert contract.value is not None
    assert ast.unparse(contract.value) == "Mapping[RepositoryPath, bytes]"

    projection = _function(outputs, "expected_outputs_from_repository")
    assert projection.returns is not None
    assert ast.unparse(projection.returns) == "ExpectedGeneratedFilesByRepositoryPath"
    result = next(node for node in reversed(projection.body) if isinstance(node, ast.Return))
    assert result.value is not None
    assert ast.unparse(result.value) == "MappingProxyType(outputs)"

    generation_tree = _tree("kicad_tooling/hwrepo/generation.py")
    project = _function(generation_tree, "_project_generation_outputs")
    assert project.returns is not None
    assert ast.unparse(project.returns) == "ExpectedGeneratedFilesByRepositoryPath"
    public = _function(generation_tree, "expected_outputs")
    assert public.returns is not None
    assert ast.unparse(public.returns) == "dict[str, bytes]"
    public_result = next(node for node in reversed(public.body) if isinstance(node, ast.Return))
    assert public_result.value is not None
    assert ast.unparse(public_result.value) == "dict(outputs)"
