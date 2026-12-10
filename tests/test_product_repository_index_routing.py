"""Product index capture stays attached to repository composition."""

from __future__ import annotations

from collections.abc import MutableMapping
from dataclasses import replace
from pathlib import Path
from typing import cast

import pytest

from kicad_tooling.hwrepo import (
    generation,
    generation_output_inputs,
    generation_outputs,
    product,
    product_catalog_inputs,
    product_repository_models,
    product_source_inputs,
    product_validation_inputs,
    product_visual,
    project_configuration_sources,
    release,
    release_repository,
    releasing,
)
from kicad_tooling.hwrepo.discovery import load_registry_snapshot
from kicad_tooling.hwrepo.layout import layout
from kicad_tooling.hwrepo.model_primitives import Identifier, RepositoryPath
from kicad_tooling.hwrepo.product import load_repository
from kicad_tooling.hwrepo.product_repository_models import ProductRepository
from kicad_tooling.hwrepo.product_source_inputs import (
    ProductIndexDocument,
    read_product_index_document,
)
from kicad_tooling.hwrepo.release_contract_models import ReleaseManifest
from tests.mcp_parity_support import parity_workspace

ROOT = Path()


def test_repository_result_model_has_one_owning_module() -> None:
    owner = Path(product_repository_models.__file__)

    assert len(owner.read_text(encoding="utf-8").splitlines()) < 500
    assert product.ProductRepository is product_repository_models.ProductRepository
    assert release.ProductRepository is product_repository_models.ProductRepository
    assert releasing.ProductRepository is product_repository_models.ProductRepository


def test_product_supporting_file_capture_has_one_small_shared_owner() -> None:
    owner = Path(product_validation_inputs.__file__).read_text(encoding="utf-8")

    assert len(owner.splitlines()) < 500
    assert product.capture_product_supporting_files is (
        product_validation_inputs.capture_product_supporting_files
    )
    assert product_visual.capture_product_supporting_files is (
        product_validation_inputs.capture_product_supporting_files
    )


def test_generation_projection_imports_remain_compatible() -> None:
    for name in (
        "bom_rows",
        "csv_bytes",
        "csv_cell",
        "electrical_view",
        "harness_schedule",
        "harness_schedule_csv_bytes",
        "model_json_bytes",
        "schema_json_bytes",
        "system_view",
    ):
        assert getattr(generation, name) is getattr(generation_outputs, name), name
    assert callable(generation.expected_outputs)
    assert callable(generation.library_sbom)


def test_product_repository_retains_the_captured_index_document() -> None:
    document = read_product_index_document(ROOT, layout(ROOT).products)

    repository = load_repository(ROOT, (), product_index_document=document)

    assert repository.product_index_document is document
    assert dict(repository.product_project_ids) == {
        entry.id: entry.project_ids for entry in document.value.products
    }


def test_product_repository_rejects_project_scope_diverged_from_captured_index() -> None:
    repository = load_repository(ROOT)
    project_scope: dict[Identifier, tuple[Identifier, ...]] = dict(repository.product_project_ids)
    if project_scope:
        product_id = next(iter(project_scope))
        authored_projects = project_scope[product_id]
        tampered_project_id: Identifier = "not-an-authored-project"
        while tampered_project_id in authored_projects:
            tampered_project_id += "-again"
        project_scope[product_id] = (*authored_projects, tampered_project_id)
    else:
        project_scope["not-an-authored-product"] = ("not-an-authored-project",)

    with pytest.raises(ValueError, match="differs from the captured product index"):
        replace(repository, product_project_ids=project_scope)


def test_product_repository_retains_and_rechecks_supporting_file_inputs(
    tmp_path: Path,
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    repository = load_repository(root)
    capture = repository.product_supporting_files["status-indicator-system"]
    drawing = next(item for item in capture.files if item.identity is not None)

    assert drawing.path.endswith("docs/mechanical.md")
    repository.require_sources_current(root)
    path = root / drawing.path
    original = path.read_bytes()
    path.write_bytes(original + b"\nchanged during capture\n")
    try:
        with pytest.raises(ValueError, match="Product supporting files changed during operation"):
            repository.require_sources_current(root)
    finally:
        path.write_bytes(original)


def test_product_repository_retains_exact_default_catalog_sources() -> None:
    snapshot = load_registry_snapshot(ROOT)
    repository = load_repository(ROOT, (), registry_snapshot=snapshot)

    assert repository.catalog_inputs is not None
    assert repository.catalog_inputs.parts.source.path == snapshot.registry.catalogs.parts
    assert repository.catalog_inputs.interfaces.source.path == snapshot.registry.catalogs.interfaces
    assert {record.id for record in repository.catalog_inputs.interfaces.value.interfaces} == set(
        repository.interfaces
    )


def test_product_repository_lookups_are_read_only_copies() -> None:
    product_project_ids: dict[Identifier, tuple[Identifier, ...]] = {"product": ("project",)}
    repository = ProductRepository(
        products=(),
        product_project_ids=product_project_ids,
        parts={},
        interfaces={},
        projects={},
        product_sources={},
        issues=(),
    )

    product_project_ids["later"] = ("other-project",)
    assert dict(repository.product_project_ids) == {"product": ("project",)}

    for lookup in (
        repository.product_project_ids,
        repository.parts,
        repository.interfaces,
        repository.projects,
        repository.product_sources,
        repository.product_supporting_files,
    ):
        with pytest.raises(TypeError):
            cast(MutableMapping[object, object], lookup)["later"] = object()


def test_product_repository_indexes_reject_mismatched_record_keys(
    tmp_path: Path,
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    repository = load_repository(root)
    indexes = (
        ("parts", repository.parts, "Part index keys"),
        ("interfaces", repository.interfaces, "Interface index keys"),
        ("projects", repository.projects, "Project index keys"),
        ("product_sources", repository.product_sources, "Product source index keys"),
        (
            "product_supporting_files",
            repository.product_supporting_files,
            "Product supporting-file captures",
        ),
    )

    for field_name, index, error in indexes:
        record_id, record = next(iter(index.items()))
        incorrect_id: Identifier = f"different-{record_id}"
        with pytest.raises(ValueError, match=error):
            replace(repository, **{field_name: {incorrect_id: record}})


def test_product_repository_indexes_match_their_captured_source_records(
    tmp_path: Path,
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    repository = load_repository(root)

    product_id, source = next(iter(repository.product_sources.items()))
    changed_source = product_source_inputs.ProductSourceIdentity(
        record=source.record,
        path=f"{source.path}.other",
        sha256=source.sha256,
    )
    with pytest.raises(ValueError, match="differs from captured product records"):
        replace(repository, product_sources={product_id: changed_source})

    part_id, part = next(iter(repository.parts.items()))
    changed_part = part.model_copy(update={"description": f"{part.description} changed"})
    with pytest.raises(ValueError, match="captured parts catalog"):
        replace(repository, parts={part_id: changed_part})

    interface_id, interface = next(iter(repository.interfaces.items()))
    changed_interface = interface.model_copy(update={"revision": f"{interface.revision}-changed"})
    with pytest.raises(ValueError, match="captured interface catalog"):
        replace(repository, interfaces={interface_id: changed_interface})


def test_generation_does_not_reread_the_product_index(monkeypatch: pytest.MonkeyPatch) -> None:
    original_read_document = product_source_inputs.read_product_index_document
    calls = 0

    def count_index_capture(root: Path, path: RepositoryPath) -> ProductIndexDocument:
        nonlocal calls
        calls += 1
        return original_read_document(root, path)

    monkeypatch.setattr(
        product_source_inputs,
        "read_product_index_document",
        count_index_capture,
    )

    assert generation.expected_outputs(ROOT)
    assert calls == 1
    assert isinstance(generation.drift(ROOT), tuple)
    assert calls == 2


def test_snapshot_uses_one_captured_product_repository(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    original_capture = generation.capture_generation_output_inputs
    calls = 0

    def count_output_capture(
        root: Path,
        selected_project_ids: tuple[str, ...] | None = None,
    ) -> generation_output_inputs.GenerationOutputInputs:
        nonlocal calls
        calls += 1
        return original_capture(root, selected_project_ids)

    def fixture_git_state(_root: Path, *_args: str) -> str:
        return "fixture-git-state"

    monkeypatch.setattr(generation, "capture_generation_output_inputs", count_output_capture)
    monkeypatch.setattr(generation, "_git", fixture_git_state)

    generation.snapshot(ROOT, tmp_path / "snapshot")

    assert calls == 1


def test_release_scope_passes_one_captured_index_to_repository(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    document = read_product_index_document(ROOT, layout(ROOT).products)
    sentinel: ProductRepository | None = None
    captured_root: Path | None = None
    captured_project_ids: tuple[str, ...] | None = None
    captured_index_document: ProductIndexDocument | None = None
    captured_registry_snapshot = None
    captured_toolchains_catalog = None
    captured_project_configuration_selection = None
    captured_related_project_configuration_selection = None

    def return_captured_document(_root: Path, _path: RepositoryPath) -> ProductIndexDocument:
        return document

    def capture_repository(
        root: Path,
        selected_project_ids: tuple[str, ...],
        *,
        registry_snapshot=None,
        toolchains_catalog=None,
        product_index_document: ProductIndexDocument | None = None,
        project_configuration_selection=None,
        related_project_configuration_selection=None,
    ) -> ProductRepository:
        nonlocal captured_root, captured_project_ids, captured_index_document
        nonlocal captured_registry_snapshot, captured_toolchains_catalog
        nonlocal captured_project_configuration_selection
        nonlocal captured_related_project_configuration_selection
        nonlocal sentinel
        captured_root = root
        captured_project_ids = selected_project_ids
        captured_index_document = product_index_document
        captured_registry_snapshot = registry_snapshot
        captured_toolchains_catalog = toolchains_catalog
        captured_project_configuration_selection = project_configuration_selection
        captured_related_project_configuration_selection = related_project_configuration_selection
        catalog_inputs = product_catalog_inputs.capture_product_catalog_inputs(
            root,
            registry_snapshot,
        )
        sentinel = ProductRepository(
            products=(),
            product_project_ids={},
            parts={part.id: part for part in catalog_inputs.parts.value.parts},
            interfaces={
                interface.id: interface for interface in catalog_inputs.interfaces.value.interfaces
            },
            projects={project.id: project for project in registry_snapshot.registry.projects},
            product_sources={},
            issues=(),
            catalog_inputs=catalog_inputs,
        )
        assert sentinel is not None
        return sentinel

    monkeypatch.setattr(release_repository, "read_product_index_document", return_captured_document)
    monkeypatch.setattr(release_repository, "load_repository", capture_repository)
    manifest = ReleaseManifest.model_construct(projects=(), variants=())

    result = release_repository.load_release_repository_capture(ROOT, manifest)

    assert result.repository is sentinel
    assert captured_root == ROOT
    assert captured_project_ids == ()
    assert captured_index_document is document
    assert captured_registry_snapshot is not None
    assert captured_project_configuration_selection is not None
    assert captured_project_configuration_selection.project_ids == ()
    assert captured_related_project_configuration_selection is not None
    assert captured_related_project_configuration_selection.registry is captured_registry_snapshot
    assert captured_toolchains_catalog is (
        captured_project_configuration_selection.toolchains_document.value
    )
    assert captured_related_project_configuration_selection.toolchains_document.value is (
        captured_toolchains_catalog
    )


def test_release_repository_captures_each_project_configuration_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    index = read_product_index_document(ROOT, layout(ROOT).products).value
    product_entry = next(entry for entry in index.products if entry.id == "status-indicator-system")
    manifest = ReleaseManifest.model_construct(
        projects=(product_entry.project_ids[0],),
        variants=(),
        libraries=(),
        interfaces=(),
    )
    original_capture = project_configuration_sources._capture_project_configuration
    captured_project_ids: list[str] = []

    def capture_once(root, registry, entry, toolchains_document):
        captured_project_ids.append(entry.record.id)
        return original_capture(root, registry, entry, toolchains_document)

    monkeypatch.setattr(
        project_configuration_sources,
        "_capture_project_configuration",
        capture_once,
    )

    capture = release.load_release_repository_capture(ROOT, manifest)

    expected_project_ids = set(product_entry.project_ids) | {
        project.id
        for project in capture.related_project_configuration_selection.registry.registry.projects
        if project.kind.value in {"system_wiring", "harness_interface"}
    }
    assert len(captured_project_ids) == len(set(captured_project_ids))
    assert set(captured_project_ids) == expected_project_ids
    assert capture.project_configuration_selection is not None
    assert set(capture.project_configuration_selection.project_ids) == {
        product_entry.project_ids[0]
    }
    assert capture.project_configuration_selection.registry is (
        capture.related_project_configuration_selection.registry
    )
    assert capture.catalog_inputs is not None
    assert capture.catalog_inputs.registry_snapshot is (
        capture.related_project_configuration_selection.registry
    )
    assert capture.catalog_inputs.product_catalog_inputs is capture.repository.catalog_inputs
    full_product_scope = capture.for_projects(product_entry.project_ids)
    assert set(full_product_scope.project_ids) == set(product_entry.project_ids)
    assert full_product_scope.registry is capture.related_project_configuration_selection.registry


@pytest.mark.evidence_lint
def test_release_repository_capture_rejects_project_records_outside_registry() -> None:
    capture = release.load_release_repository_capture(
        ROOT,
        ReleaseManifest.model_construct(projects=(), variants=()),
    )
    project_id, project = next(iter(capture.repository.projects.items()))
    changed_assurance = {
        "training": "development",
        "development": "production",
        "production": "training",
    }[project.assurance_profile]
    changed_project = project.model_copy(update={"assurance_profile": changed_assurance})
    changed_repository = replace(
        capture.repository,
        projects={**dict(capture.repository.projects), project_id: changed_project},
    )

    with pytest.raises(ValueError, match="differs from its captured project registry"):
        replace(capture, repository=changed_repository)


@pytest.mark.evidence_lint
def test_release_repository_capture_requires_selected_configuration_sources_to_be_reused() -> None:
    index = read_product_index_document(ROOT, layout(ROOT).products).value
    product_entry = next(entry for entry in index.products if entry.id == "status-indicator-system")
    manifest = ReleaseManifest.model_construct(
        projects=(product_entry.project_ids[0],),
        variants=(),
        libraries=(),
        interfaces=(),
    )
    capture = release.load_release_repository_capture(ROOT, manifest)
    selected = capture.project_configuration_selection
    assert selected is not None
    assert selected.projects
    copied_sources = tuple(replace(source) for source in selected.projects)
    independently_captured = project_configuration_sources.ProjectConfigurationSelection(
        registry=selected.registry,
        toolchains_document=selected.toolchains_document,
        projects=copied_sources,
    )

    with pytest.raises(ValueError, match="reuse the related configuration sources"):
        replace(capture, project_configuration_selection=independently_captured)


def test_release_dependency_validation_uses_captured_catalogs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    product_id = "status-indicator-system"
    index = read_product_index_document(ROOT, layout(ROOT).products).value
    product_entry = next(entry for entry in index.products if entry.id == product_id)
    manifest = ReleaseManifest.model_construct(
        projects=(product_entry.project_ids[0],),
        variants=(),
        libraries=(),
        interfaces=(),
    )
    capture = release.load_release_repository_capture(ROOT, manifest)
    catalogs = capture.require_catalog_inputs()
    project = capture.repository.projects[product_entry.project_ids[0]]

    def forbidden_reread(*_args, **_kwargs):
        raise AssertionError("release dependency validation reread a captured source")

    monkeypatch.setattr(release, "load_registry", forbidden_reread)
    monkeypatch.setattr(release, "read_model", forbidden_reread)

    release.validate_dependencies(ROOT, (project,), manifest, catalog_inputs=catalogs)
