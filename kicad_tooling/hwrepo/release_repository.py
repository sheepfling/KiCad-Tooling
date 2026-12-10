"""Selected product and project scopes for release evidence."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from .discovery import load_registry_snapshot
from .layout import layout
from .policy_issue_models import PolicyIssue
from .product import load_repository
from .product_models import ProductRecord
from .product_repository_models import ProductRepository
from .product_source_inputs import (
    ProductSourceIdentity as ProductSourceIdentity,  # noqa: PLC0414
)
from .product_source_inputs import (
    read_product_index_document,
)
from .project_configuration_sources import (
    ProjectConfigurationSelection,
    capture_project_configuration_selection,
)
from .project_models import ProjectKind, ProjectRecord
from .release_catalog_inputs import ReleaseCatalogInputs, capture_release_catalog_inputs
from .release_contract_models import (
    ReleaseManifest,
)
from .release_policy_inputs import ReleasePolicyInputs, capture_release_policy_inputs
from .release_population import (
    expected_board_population as expected_board_population,  # noqa: PLC0414
)
from .release_population import (
    verify_board_population as verify_board_population,  # noqa: PLC0414 - compatibility
)


def issue(code: str, location: str, message: str) -> PolicyIssue:
    """Create a concise, typed release-readiness finding."""
    return PolicyIssue(code=code, location=location, message=message)


@dataclass(frozen=True, slots=True)
class ReleaseRepositoryCapture:
    """Repository and project configurations captured from one registry route."""

    repository: ProductRepository
    project_configuration_selection: ProjectConfigurationSelection | None
    related_project_configuration_selection: ProjectConfigurationSelection
    catalog_inputs: ReleaseCatalogInputs | None
    catalog_input_issue: str | None
    policy_inputs: ReleasePolicyInputs

    def __post_init__(self) -> None:
        if (self.catalog_inputs is None) == (self.catalog_input_issue is None):
            raise ValueError("Release catalog capture requires either sources or one issue")
        related_selection = self.related_project_configuration_selection
        registry_projects = {
            project.id: project for project in related_selection.registry.registry.projects
        }
        if dict(self.repository.projects) != registry_projects:
            raise ValueError(
                "Release repository project index differs from its captured project registry"
            )
        selected_selection = self.project_configuration_selection
        if selected_selection is not None:
            if (
                selected_selection.registry is not related_selection.registry
                or selected_selection.toolchains_document
                is not related_selection.toolchains_document
            ):
                raise ValueError(
                    "Selected release projects must share the related configuration capture"
                )
            if any(
                related_selection.project(source.project.id) is not source
                for source in selected_selection.projects
            ):
                raise ValueError(
                    "Selected release projects must reuse the related configuration sources"
                )
        if self.catalog_inputs is not None:
            if self.catalog_inputs.registry_snapshot is not related_selection.registry:
                raise ValueError("Release catalogs and project configurations need one registry")
            if self.repository.catalog_inputs is not self.catalog_inputs.product_catalog_inputs:
                raise ValueError("Release repository and catalog inputs must share one capture")
        if self.policy_inputs.registry_snapshot is not related_selection.registry:
            raise ValueError("Release policies and project configurations need one registry")

    def for_projects(self, project_ids: tuple[str, ...]) -> ProjectConfigurationSelection:
        """Return the exact project scope as a view over this captured source set."""
        return self.related_project_configuration_selection.for_projects(project_ids)

    def require_current(self, root: Path) -> None:
        """Reject changes to selected project, product-index, and product-record inputs."""
        self.related_project_configuration_selection.require_current(
            root,
            label="Release repository project configuration",
        )
        product_index_document = self.repository.product_index_document
        if product_index_document is None:
            raise ValueError("Release repository capture omits its product index source")
        self.repository.require_sources_current(root)
        if self.catalog_inputs is not None:
            self.catalog_inputs.require_current(root)
        self.policy_inputs.require_current(root)

    def require_catalog_inputs(self) -> ReleaseCatalogInputs:
        """Return the captured release catalogs or explain why they are unavailable."""
        if self.catalog_inputs is None:
            raise ValueError(self.catalog_input_issue or "Release catalogs were not captured")
        return self.catalog_inputs


def load_release_repository_capture(
    root: Path,
    manifest: ReleaseManifest,
) -> ReleaseRepositoryCapture:
    """Load only projects selected explicitly or through release variants.

    Relevant product records and their board/view contracts are still loaded by
    the scoped product repository. An unrelated legacy island is not a release
    dependency merely because it appears in the project registry.
    """
    index_document = read_product_index_document(root, layout(root).products)
    index = index_document.value
    indexed = {product.id: product for product in index.products}
    if len(indexed) != len(index.products):
        raise ValueError("Product index has duplicate IDs")
    selected = set(manifest.projects)
    for variant in manifest.variants:
        product = indexed.get(variant.product)
        if product is not None:
            selected.update(product.project_ids)
    relevant_products = {
        entry.id for entry in index.products if not selected.isdisjoint(entry.project_ids)
    } | {variant.product for variant in manifest.variants}
    registry_snapshot = load_registry_snapshot(root)
    # Product-view projects name their product in the authored test contract.
    # Read that metadata before narrowing to indexed IDs: otherwise a missing
    # index membership would silently omit its view from release evidence.
    product_view_ids = tuple(
        project.id
        for project in registry_snapshot.registry.projects
        if project.kind in {ProjectKind.SYSTEM_WIRING, ProjectKind.HARNESS_INTERFACE}
    )
    related_project_ids = selected | {
        project_id
        for entry in index.products
        if not selected.isdisjoint(entry.project_ids)
        for project_id in entry.project_ids
    }
    captured_ids = tuple(sorted(related_project_ids | set(product_view_ids)))
    configuration_selection = capture_project_configuration_selection(
        root,
        captured_ids,
        registry_snapshot=registry_snapshot,
    )
    selected_configuration_selection = (
        configuration_selection.for_projects(tuple(sorted(selected)))
        if selected <= set(registry_snapshot.by_id)
        else None
    )
    for project_id in product_view_ids:
        sources = configuration_selection.project(project_id)
        if sources is None:
            raise ValueError(f"Missing captured product-view project {project_id}")
        project = sources.project
        if project.kind not in {ProjectKind.SYSTEM_WIRING, ProjectKind.HARNESS_INTERFACE}:
            continue
        validation = sources.config.validation
        if (
            validation.kind == ProjectKind.SYSTEM_WIRING
            or validation.kind == ProjectKind.HARNESS_INTERFACE
        ):
            product_id = validation.product_id
        else:
            raise TypeError(f"{project.config}: product-view validation contract is missing")
        entry = indexed.get(product_id)
        if product_id in relevant_products and (
            entry is None or project.id not in entry.project_ids
        ):
            raise ValueError(
                f"{layout(root).products}: product {product_id} omits "
                f"product-view project {project.id} declared by {project.config}"
            )
    repository = load_repository(
        root,
        tuple(sorted(selected)),
        registry_snapshot=registry_snapshot,
        toolchains_catalog=configuration_selection.toolchains_document.value,
        product_index_document=index_document,
        project_configuration_selection=selected_configuration_selection,
        related_project_configuration_selection=configuration_selection,
    )
    catalog_inputs: ReleaseCatalogInputs | None = None
    catalog_input_issue: str | None = None
    try:
        if repository.catalog_inputs is None:
            raise ValueError("Product repository did not retain its catalog source documents")
        catalog_inputs = capture_release_catalog_inputs(
            root,
            registry_snapshot,
            repository.catalog_inputs,
        )
    except (OSError, ValueError) as exc:
        catalog_input_issue = str(exc)
    policy_inputs = capture_release_policy_inputs(
        root,
        registry_snapshot,
        capture_team_policy=manifest.approval is not None,
    )
    configuration_selection.require_current(
        root,
        label="Release repository project configuration",
    )
    return ReleaseRepositoryCapture(
        repository=repository,
        project_configuration_selection=selected_configuration_selection,
        related_project_configuration_selection=configuration_selection,
        catalog_inputs=catalog_inputs,
        catalog_input_issue=catalog_input_issue,
        policy_inputs=policy_inputs,
    )


def load_release_repository(root: Path, manifest: ReleaseManifest) -> ProductRepository:
    """Compatibility projection returning the typed repository from one capture."""
    return load_release_repository_capture(root, manifest).repository


def selected_products(
    repository: ProductRepository, manifest: ReleaseManifest
) -> tuple[tuple[ProductRecord, ...], tuple[PolicyIssue, ...]]:
    """Resolve every explicit product/variant selection once and fail unknown values."""
    issues: list[PolicyIssue] = []
    products = {product.id: product for product in repository.products}
    selected: dict[str, ProductRecord] = {}
    seen: set[tuple[str, str]] = set()
    for selection in manifest.variants:
        key = (selection.product, selection.variant)
        if key in seen:
            issues.append(
                issue("RELEASE_VARIANT", selection.product, "Duplicate product/variant selection")
            )
            continue
        seen.add(key)
        product = products.get(selection.product)
        if product is None:
            issues.append(issue("RELEASE_PRODUCT", selection.product, "Unknown product"))
            continue
        if selection.variant not in {variant.id for variant in product.variants}:
            issues.append(
                issue("RELEASE_VARIANT", selection.product, f"Unknown variant {selection.variant}")
            )
            continue
        variant = next(variant for variant in product.variants if variant.id == selection.variant)
        if selection.product_revision != product.revision:
            issues.append(
                issue(
                    "RELEASE_PRODUCT_REVISION", selection.product, "Product revision does not match"
                )
            )
        if selection.variant_revision != variant.revision:
            issues.append(
                issue(
                    "RELEASE_VARIANT_REVISION", selection.variant, "Variant revision does not match"
                )
            )
        selected[product.id] = product
    if not manifest.variants and not manifest.projects:
        issues.append(issue("RELEASE_SELECTION", "projects", "Select a project or product/variant"))
    return tuple(selected[identifier] for identifier in sorted(selected)), tuple(issues)


def product_scope(product: ProductRecord) -> frozenset[str]:
    """Return the stable IDs a release deviation may explicitly affect."""
    return frozenset(
        (
            product.id,
            *(assembly.id for assembly in product.assemblies),
            *(terminal.id for terminal in product.terminals),
            *(connection.id for connection in product.connections),
            *(harness.id for harness in product.harnesses),
            *(handoff.id for handoff in product.mechanical),
            *(variant.id for variant in product.variants),
        )
    )


def selected_project_records(
    repository: ProductRepository, products: Iterable[ProductRecord], explicit: tuple[str, ...] = ()
) -> tuple[ProjectRecord, ...]:
    """Resolve controlled KiCad projects used by the selected product definitions."""
    projects: dict[str, ProjectRecord] = {}
    if len(set(explicit)) != len(explicit):
        raise ValueError("Duplicate standalone project selection")
    for identifier in explicit:
        if identifier not in repository.projects:
            raise ValueError(f"Unknown project {identifier}")
        projects[identifier] = repository.projects[identifier]
    for product in products:
        project_ids = repository.product_project_ids.get(product.id)
        if project_ids is None:
            raise ValueError(f"Selected product has no declared project scope: {product.id}")
        for project_id in project_ids:
            project = repository.projects.get(project_id)
            if project is None:
                raise ValueError(f"Selected product uses unknown project {project_id}")
            projects[project.id] = project
    return tuple(projects[identifier] for identifier in sorted(projects))


def configured_toolchains(
    root: Path,
    projects: Iterable[ProjectRecord],
    project_configuration_selection: ProjectConfigurationSelection | None = None,
) -> frozenset[str]:
    """Resolve declared toolchain identities used by selected KiCad projects."""
    selected_projects = tuple(projects)
    if project_configuration_selection is None:
        project_configuration_selection = capture_project_configuration_selection(
            root,
            tuple(project.id for project in selected_projects),
        )
    project_configuration_selection.require_scope(
        tuple(project.id for project in selected_projects),
        label="Configured toolchains",
    )
    project_configuration_selection.require_current(root, label="Configured project toolchains")
    known = {
        record.id for record in project_configuration_selection.toolchains_document.value.toolchains
    }
    used: set[str] = set()
    for project in selected_projects:
        sources = project_configuration_selection.project(project.id)
        if sources is None:
            raise ValueError(f"Project configuration capture omits {project.id}")
        config = sources.config
        if config.toolchain_id not in known:
            raise ValueError(f"Project has unknown toolchain {config.toolchain_id}")
        used.add(config.toolchain_id)
    project_configuration_selection.require_current(root, label="Configured project toolchains")
    return frozenset(used)
