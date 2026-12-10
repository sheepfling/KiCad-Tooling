"""Cross-record product rules over validated Pydantic records.

This module never accepts raw JSON values.  File deserialization occurs once in
the repository loader and engineering policy uses typed immutable records only.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path

from kicad_tooling.hwrepo.interface_catalog_models import InterfaceRecord, InterfacesCatalog
from kicad_tooling.hwrepo.model_primitives import Identifier
from kicad_tooling.hwrepo.part_catalog_models import (
    PartRecord,
    PartsCatalog,
)
from kicad_tooling.hwrepo.product_models import (
    ProductPolicyReport,
    ProductRecord,
)

from . import project_models
from .contracts import repo_path
from .discovery import (
    ProjectRegistrySnapshot,
    load_registry_snapshot,
)
from .layout import RepositoryLayout, within_roots
from .policy_issue_models import PolicyIssue
from .product_catalog_inputs import (
    ProductCatalogInputs,
    resolve_product_catalogs,
)
from .product_netlist_identity import (
    check_project_netlist as check_project_netlist,  # noqa: PLC0414 - compatibility export
)
from .product_netlist_identity import (
    check_project_netlist_capture as check_project_netlist_capture,  # noqa: PLC0414 - compatibility export
)
from .product_occurrences import ProductOccurrenceIndex as ProductOccurrenceIndex  # noqa: PLC0414
from .product_occurrences import occurrences_for as occurrences_for  # noqa: PLC0414
from .product_occurrences import (
    product_occurrence_index as product_occurrence_index,  # noqa: PLC0414
)
from .product_repository_models import ProductRepository
from .product_source_inputs import (
    ProductIndexDocument,
    ProductRecordInput,
    ProductSourceIdentity,
    capture_product_record,
    resolve_product_index_document,
)
from .product_source_inputs import (
    read_product_source as read_product_source,  # noqa: PLC0414 - compatibility export
)
from .product_validation import index_by_id, validate_product
from .product_validation_inputs import (
    ProductSupportingFileCapture,
    capture_product_supporting_files,
)
from .product_view_contracts import (
    validate_harness_interface_contract,
    validate_system_wiring_contract,
)
from .project_configuration_sources import (
    ProjectConfigurationSelection,
    capture_project_configuration_selection,
)
from .project_models import ProductViewValidation

"""Cross-record product rules over validated Pydantic records.

This module never accepts raw JSON values.  File deserialization occurs once in
the repository loader and engineering policy uses typed immutable records only.
"""


@dataclass(frozen=True, slots=True)
class ProductConfigurationRoute:
    """Registry and catalog shared by exact and related product project scopes."""

    registry_snapshot: ProjectRegistrySnapshot | None
    toolchains_catalog: project_models.ToolchainsCatalog | None
    project_configuration_selection: ProjectConfigurationSelection | None
    related_project_configuration_selection: ProjectConfigurationSelection | None


@dataclass(frozen=True, slots=True)
class ProductProjectConfigurationRoutes:
    """Exact selected scope and captured configs for product-related projects."""

    project_configuration_selection: ProjectConfigurationSelection | None
    related_project_configuration_selection: ProjectConfigurationSelection
    product_view_projects_by_product: Mapping[str, tuple[tuple[str, ProductViewValidation], ...]]


def _bind_product_configuration_routes(
    root: Path,
    registry_snapshot: ProjectRegistrySnapshot | None,
    toolchains_catalog: project_models.ToolchainsCatalog | None,
    project_configuration_selection: ProjectConfigurationSelection | None,
    related_project_configuration_selection: ProjectConfigurationSelection | None,
    selected_project_ids: tuple[str, ...] | None,
) -> ProductConfigurationRoute:
    """Validate and unify the exact and related source captures for repository loading."""
    if project_configuration_selection is not None:
        project_configuration_selection.require_scope(
            selected_project_ids,
            label="Product repository",
        )
        project_configuration_selection.require_current(
            root,
            label="Product repository project configuration",
        )
        if (
            registry_snapshot is not None
            and registry_snapshot is not project_configuration_selection.registry
        ):
            raise ValueError("Product and project-config routes must share one registry capture")
        if (
            toolchains_catalog is not None
            and toolchains_catalog != project_configuration_selection.toolchains_document.value
        ):
            raise ValueError("Product and project-config routes must share one toolchain catalog")
        registry_snapshot = project_configuration_selection.registry
        toolchains_catalog = project_configuration_selection.toolchains_document.value
    if related_project_configuration_selection is not None:
        related_project_configuration_selection.require_current(
            root,
            label="Product repository related-project configuration",
        )
        if (
            registry_snapshot is not None
            and registry_snapshot is not related_project_configuration_selection.registry
        ):
            raise ValueError("Product and related-project routes must share one registry capture")
        if project_configuration_selection is not None:
            if (
                related_project_configuration_selection.registry
                is not project_configuration_selection.registry
            ):
                raise ValueError(
                    "Product and related-project routes must share one registry capture"
                )
            for sources in project_configuration_selection.projects:
                if (
                    related_project_configuration_selection.project(sources.project.id)
                    is not sources
                ):
                    raise ValueError(
                        "Product scopes must share identical project configuration sources"
                    )
        if (
            toolchains_catalog is not None
            and toolchains_catalog
            != related_project_configuration_selection.toolchains_document.value
        ):
            raise ValueError("Product and related-project routes must share one toolchain catalog")
        registry_snapshot = related_project_configuration_selection.registry
        toolchains_catalog = related_project_configuration_selection.toolchains_document.value
    return ProductConfigurationRoute(
        registry_snapshot=registry_snapshot,
        toolchains_catalog=toolchains_catalog,
        project_configuration_selection=project_configuration_selection,
        related_project_configuration_selection=related_project_configuration_selection,
    )


def _capture_related_product_project_configurations(
    root: Path,
    registry_snapshot: ProjectRegistrySnapshot,
    projects: Mapping[str, project_models.ProjectRecord],
    selected_project_ids: tuple[str, ...] | None,
    relevant_project_ids: frozenset[str] | None,
    project_configuration_selection: ProjectConfigurationSelection | None,
    related_project_configuration_selection: ProjectConfigurationSelection | None,
    relevant_product_ids: frozenset[str] | None,
) -> ProductProjectConfigurationRoutes:
    """Capture selected and product-view configs from one registry/catalog source set."""
    registry = registry_snapshot.registry
    product_view_project_ids = frozenset(
        project.id
        for project in registry.projects
        if project.kind
        in {
            project_models.ProjectKind.SYSTEM_WIRING,
            project_models.ProjectKind.HARNESS_INTERFACE,
        }
    )
    related_project_scope = (
        set(projects)
        if relevant_project_ids is None
        else relevant_project_ids.intersection(projects)
    ) | product_view_project_ids
    related_configuration_scope = tuple(
        project.id for project in registry.projects if project.id in related_project_scope
    )
    if related_project_configuration_selection is None:
        if project_configuration_selection is not None:
            related_project_configuration_selection = (
                project_configuration_selection.capture_additional_projects(
                    root,
                    related_configuration_scope,
                )
            )
        else:
            related_project_configuration_selection = capture_project_configuration_selection(
                root,
                related_configuration_scope,
                registry_snapshot=registry_snapshot,
            )
    related_project_configuration_selection.require_contains_scope(
        related_configuration_scope,
        label="Product repository related-project",
    )
    if (
        project_configuration_selection is None
        and selected_project_ids is not None
        and set(selected_project_ids) <= set(related_project_configuration_selection.project_ids)
    ):
        project_configuration_selection = related_project_configuration_selection.for_projects(
            selected_project_ids
        )
    return ProductProjectConfigurationRoutes(
        project_configuration_selection=project_configuration_selection,
        related_project_configuration_selection=related_project_configuration_selection,
        product_view_projects_by_product=_index_product_view_projects(
            related_project_configuration_selection,
            relevant_product_ids,
        ),
    )


def _index_product_view_projects(
    project_configuration_selection: ProjectConfigurationSelection,
    relevant_product_ids: frozenset[str] | None,
) -> Mapping[str, tuple[tuple[str, ProductViewValidation], ...]]:
    """Index captured wiring and harness contracts by their product owner."""
    indexed: dict[str, list[tuple[str, ProductViewValidation]]] = {}
    for captured in project_configuration_selection.projects:
        project = captured.project
        if project.kind not in {
            project_models.ProjectKind.SYSTEM_WIRING,
            project_models.ProjectKind.HARNESS_INTERFACE,
        }:
            continue
        validation: project_models.ProjectValidationContract = captured.config.validation
        if not isinstance(
            validation,
            (
                project_models.SystemWiringValidationContract,
                project_models.HarnessInterfaceValidationContract,
            ),
        ):
            continue
        if relevant_product_ids is not None and validation.product_id not in relevant_product_ids:
            continue
        indexed.setdefault(validation.product_id, []).append((project.id, validation))
    return {product_id: tuple(rows) for product_id, rows in indexed.items()}


def _capture_product_assembly_project_configurations(
    root: Path,
    product: ProductRecord,
    projects: Mapping[str, project_models.ProjectRecord],
    related_project_configuration_selection: ProjectConfigurationSelection,
    *,
    related_configuration_supplied: bool,
) -> ProjectConfigurationSelection:
    """Add each assembly-mapped project config without changing shared captures."""
    mapped_project_ids = {
        assembly.project_id for assembly in product.assemblies if assembly.project_id is not None
    }
    missing_configuration_ids = tuple(
        project_id
        for project_id in sorted(
            mapped_project_ids - set(related_project_configuration_selection.project_ids)
        )
        if project_id in projects
    )
    if not missing_configuration_ids:
        return related_project_configuration_selection
    if related_configuration_supplied:
        raise ValueError(
            "Product repository related-project configuration omits mapped projects: "
            + ", ".join(missing_configuration_ids)
        )
    return related_project_configuration_selection.capture_additional_projects(
        root,
        missing_configuration_ids,
    )


def load_repository(
    root: Path,
    selected_project_ids: tuple[str, ...] | None = None,
    *,
    registry_snapshot: ProjectRegistrySnapshot | None = None,
    toolchains_catalog: project_models.ToolchainsCatalog | None = None,
    product_index_document: ProductIndexDocument | None = None,
    catalog_inputs: ProductCatalogInputs | None = None,
    parts_catalog: PartsCatalog | None = None,
    interfaces_catalog: InterfacesCatalog | None = None,
    project_configuration_selection: ProjectConfigurationSelection | None = None,
    related_project_configuration_selection: ProjectConfigurationSelection | None = None,
) -> ProductRepository:
    """Load product records from one registry route and typed catalog capture."""
    root = root.resolve()
    selected = None if selected_project_ids is None else frozenset(selected_project_ids)
    issues: list[PolicyIssue] = []
    index_document: ProductIndexDocument | None = None
    products: list[ProductRecord] = []
    product_sources: dict[str, ProductSourceIdentity] = {}
    product_supporting_files: dict[str, ProductSupportingFileCapture] = {}
    record_inputs: list[ProductRecordInput] = []
    product_project_ids: dict[Identifier, tuple[Identifier, ...]] = {}
    parts: Mapping[str, PartRecord] = {}
    interfaces: Mapping[str, InterfaceRecord] = {}
    projects: Mapping[str, project_models.ProjectRecord] = {}
    related_configuration_supplied = related_project_configuration_selection is not None
    try:
        configuration_route = _bind_product_configuration_routes(
            root,
            registry_snapshot,
            toolchains_catalog,
            project_configuration_selection,
            related_project_configuration_selection,
            selected_project_ids,
        )
        registry_snapshot = configuration_route.registry_snapshot
        toolchains_catalog = configuration_route.toolchains_catalog
        project_configuration_selection = configuration_route.project_configuration_selection
        related_project_configuration_selection = (
            configuration_route.related_project_configuration_selection
        )
        if registry_snapshot is None:
            registry_snapshot = load_registry_snapshot(root)
        configuration = registry_snapshot.discovery.repository_configuration.value.layout
        index_document = resolve_product_index_document(
            root, configuration.products, product_index_document
        )
        index = index_document.value
        registry = registry_snapshot.registry
        resolved_catalogs = resolve_product_catalogs(
            root,
            registry_snapshot,
            inputs=catalog_inputs,
            parts=parts_catalog,
            interfaces=interfaces_catalog,
        )
        catalog_inputs = resolved_catalogs.inputs
        parts_catalog = resolved_catalogs.parts
        interfaces_catalog = resolved_catalogs.interfaces
        parts, index_issues = index_by_id(parts_catalog.parts, "parts")
        issues.extend(index_issues)
        interfaces, index_issues = index_by_id(interfaces_catalog.interfaces, "interfaces")
        issues.extend(index_issues)
        projects, index_issues = index_by_id(registry.projects, "projects")
        issues.extend(index_issues)
        if selected is not None and (unknown := selected - projects.keys()):
            issues.append(
                PolicyIssue(
                    code="PROJECT_SELECTION",
                    location=configuration.discovery,
                    message=f"Unknown selected project IDs: {sorted(unknown)}",
                )
            )
        relevant_entries = (
            index.products
            if selected is None
            else tuple(
                entry for entry in index.products if not selected.isdisjoint(entry.project_ids)
            )
        )
        relevant_project_ids = (
            None
            if selected is None
            else selected
            | {project_id for entry in relevant_entries for project_id in entry.project_ids}
        )
        relevant_product_ids = (
            None if selected is None else frozenset(entry.id for entry in relevant_entries)
        )
        project_routes = _capture_related_product_project_configurations(
            root,
            registry_snapshot,
            projects,
            selected_project_ids,
            relevant_project_ids,
            project_configuration_selection,
            related_project_configuration_selection,
            relevant_product_ids,
        )
        project_configuration_selection = project_routes.project_configuration_selection
        related_configuration_selection = project_routes.related_project_configuration_selection
        product_view_projects_by_product = project_routes.product_view_projects_by_product
        toolchains_catalog = related_configuration_selection.toolchains_document.value

        declared: set[str] = set()
        for entry in index.products:
            product_project_ids[entry.id] = entry.project_ids
            if (
                not any(
                    within_roots(entry.path, (directory,))
                    and len(Path(entry.path).relative_to(directory).parts) == 2
                    for directory in configuration.product_roots
                )
                or Path(entry.path).suffix != ".json"
                or entry.path in declared
            ):
                raise ValueError(
                    "Products need unique .json paths in direct child directories of product_roots"
                )
            repo_path(root, entry.path)
            declared.add(entry.path)
            if len(set(entry.project_ids)) != len(entry.project_ids):
                issues.append(
                    PolicyIssue(
                        code="PRODUCT_PROJECTS",
                        location=entry.path,
                        message="Product index has duplicate project IDs",
                    )
                )
            if selected is not None and selected.isdisjoint(entry.project_ids):
                continue
            record_input = capture_product_record(root, entry)
            record_inputs.append(record_input)
            product_source = record_input.source
            if product_source is None:
                issues.append(
                    PolicyIssue(
                        code="PRODUCT_LOAD",
                        location=entry.path,
                        message=record_input.issue or "Product source is unavailable",
                    )
                )
                continue
            product = product_source.record
            product_sources[product.id] = product_source
            supporting_files = capture_product_supporting_files(root, product)
            product_supporting_files[product.id] = supporting_files
            if product.id != entry.id:
                issues.append(
                    PolicyIssue(
                        code="PRODUCT_ID",
                        location=entry.path,
                        message="Index and product identity differ",
                    )
                )
            related_project_configuration_selection = (
                _capture_product_assembly_project_configurations(
                    root,
                    product,
                    projects,
                    related_configuration_selection,
                    related_configuration_supplied=related_configuration_supplied,
                )
            )
            mapped_projects = {
                assembly.project_id
                for assembly in product.assemblies
                if assembly.project_id is not None
            }
            wiring_projects = product_view_projects_by_product.get(product.id, ())
            associated_projects = mapped_projects | {
                project_id for project_id, _ in wiring_projects
            }
            if associated_projects != set(entry.project_ids):
                issues.append(
                    PolicyIssue(
                        code="PRODUCT_PROJECTS",
                        location=entry.path,
                        message=(
                            "Product index project_ids must exactly match its "
                            "KiCad board-assembly, system-wiring, and harness-interface project IDs"
                        ),
                    )
                )
            product_issues = validate_product(
                root,
                product,
                parts,
                interfaces,
                projects,
                project_configuration_selection=related_configuration_selection,
                supporting_files=supporting_files,
            )
            for project_id, validation in wiring_projects:
                issue_code = (
                    "SYSTEM_WIRING_CONTRACT"
                    if isinstance(validation, project_models.SystemWiringValidationContract)
                    else "HARNESS_INTERFACE_CONTRACT"
                )
                try:
                    if isinstance(validation, project_models.SystemWiringValidationContract):
                        validate_system_wiring_contract(product, validation)
                    else:
                        validate_harness_interface_contract(product, validation)
                except ValueError as exc:
                    product_issues = (
                        *product_issues,
                        PolicyIssue(
                            code=issue_code,
                            location=project_id,
                            message=str(exc),
                        ),
                    )
            issues.extend(product_issues)
            if not product_issues:
                products.append(product)

        indexed_product_ids = {entry.id for entry in index.products}
        for product_id, project_items in product_view_projects_by_product.items():
            if product_id not in indexed_product_ids:
                issues.append(
                    PolicyIssue(
                        code="PRODUCT_VIEW_PRODUCT",
                        location=",".join(sorted(project_id for project_id, _ in project_items)),
                        message=f"Product-view project references missing product {product_id}",
                    )
                )

        if selected is None:
            found = {
                path.relative_to(root).as_posix()
                for product_root in configuration.product_roots
                if not (
                    configuration.product_roots == RepositoryLayout().product_roots
                    and product_root == "examples/products"
                    and not any(within_roots(name, ("examples",)) for name in declared)
                )
                for path in repo_path(root, product_root).glob("*/product.json")
                if repo_path(root, path.relative_to(root).as_posix()).is_file()
            }
            if declared != found:
                issues.append(
                    PolicyIssue(
                        code="PRODUCT_DISCOVERY",
                        location=", ".join(configuration.product_roots),
                        message=f"Unregistered or missing products: {sorted(declared ^ found)}",
                    )
                )
        related_configuration_selection.require_current(
            root,
            label="Product policy project configuration",
        )
    except (OSError, ValueError) as exc:
        issues.append(PolicyIssue(code="PRODUCT_LOAD", location="repository", message=str(exc)))
    repository = ProductRepository(
        products=tuple(products),
        product_project_ids=product_project_ids,
        parts=parts,
        interfaces=interfaces,
        projects=projects,
        product_sources=product_sources,
        issues=tuple(issues),
        record_inputs=tuple(record_inputs),
        product_index_document=index_document,
        catalog_inputs=catalog_inputs,
        product_supporting_files=product_supporting_files,
    )
    try:
        repository.require_sources_current(root)
    except (OSError, ValueError) as exc:
        repository = replace(
            repository,
            issues=(
                *repository.issues,
                PolicyIssue(code="PRODUCT_LOAD", location="repository", message=str(exc)),
            ),
        )
    return repository


def check(
    root: Path,
    release: bool = False,
    selected_project_ids: tuple[str, ...] | None = None,
    *,
    project_configuration_selection: ProjectConfigurationSelection | None = None,
) -> ProductPolicyReport:
    repository = load_repository(
        root,
        selected_project_ids,
        project_configuration_selection=project_configuration_selection,
    )
    issues = list(repository.issues)
    if release:
        issues.append(
            PolicyIssue(
                code="RELEASE_NOT_IMPLEMENTED",
                location="repository",
                message=(
                    "This lane produces engineering review evidence only; it cannot "
                    "authorize a build or release"
                ),
            )
        )
    open_items = {
        product.id: (
            *product.blocking_issues,
            *(item for handoff in product.mechanical for item in handoff.open_items),
        )
        for product in repository.products
    }
    return ProductPolicyReport(
        status="FAIL" if issues else "PASS",
        products=tuple(product.id for product in repository.products),
        open_items=open_items,
        issues=tuple(issues),
    )


def _load_product_view_repository(
    root: Path,
    config: project_models.ProjectConfig,
    project_configuration_selection: ProjectConfigurationSelection | None,
) -> ProductRepository:
    """Load the authored product using the view's captured project identity."""
    if project_configuration_selection is None:
        return load_repository(root, (config.project_id,))
    project_configuration_selection.require_scope(
        (config.project_id,),
        label="Product view",
    )
    project_configuration_selection.require_current(
        root,
        label="Product view project configuration",
    )
    sources = project_configuration_selection.project(config.project_id)
    if sources is None or sources.config != config:
        raise ValueError("Product view config differs from its captured project source")
    return load_repository(
        root,
        (config.project_id,),
        project_configuration_selection=project_configuration_selection,
    )


def check_system_wiring_contract(
    root: Path,
    config: project_models.ProjectConfig,
    *,
    project_configuration_selection: ProjectConfigurationSelection | None = None,
) -> None:
    """Resolve a system-wiring project to its one typed product contract."""
    validation: project_models.ProjectValidationContract = config.validation
    if not isinstance(validation, project_models.SystemWiringValidationContract):
        raise TypeError("System wiring check requires a system_wiring configuration")
    repository = _load_product_view_repository(root, config, project_configuration_selection)
    if repository.issues:
        raise ValueError(f"Product policy failed: {repository.issues}")
    products = tuple(
        product for product in repository.products if product.id == validation.product_id
    )
    if len(products) != 1:
        raise ValueError(
            f"System wiring view must reference exactly one indexed product: {validation.product_id}"
        )
    validate_system_wiring_contract(products[0], validation)


def check_harness_interface_contract(
    root: Path,
    config: project_models.ProjectConfig,
    *,
    project_configuration_selection: ProjectConfigurationSelection | None = None,
) -> None:
    """Resolve a harness-interface project to its one typed product contract."""
    validation: project_models.ProjectValidationContract = config.validation
    if not isinstance(validation, project_models.HarnessInterfaceValidationContract):
        raise TypeError("Harness interface check requires a harness_interface configuration")
    repository = _load_product_view_repository(root, config, project_configuration_selection)
    if repository.issues:
        raise ValueError(f"Product policy failed: {repository.issues}")
    products = tuple(
        product for product in repository.products if product.id == validation.product_id
    )
    if len(products) != 1:
        raise ValueError(
            f"Harness interface must reference exactly one indexed product: {validation.product_id}"
        )
    validate_harness_interface_contract(products[0], validation)
