"""Bind project connector reviews to source-matched native pin evidence."""

from __future__ import annotations

from pathlib import Path

from .connector_coverage import evaluate as evaluate_connector_coverage
from .connector_coverage_models import ConnectorCoverageReport
from .contracts import read_model, repo_path
from .discovery import ProjectConfig, load_registry
from .evidence import digest
from .interface_catalog_models import InterfaceRecord, InterfacesCatalog
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract


def connector_coverage_from_project(
    root: Path,
    config: ProjectConfig,
    observed: NetlistContract,
    netlist_sha256: Digest | None = None,
    project_manifest_sha256: Digest | None = None,
) -> ConnectorCoverageReport:
    """Bind connector reviews to the configured interface catalog when used."""
    needs_catalog = bool(config.interfaces) or any(
        review.disposition == "interface" for review in config.connector_reviews
    )
    if not needs_catalog:
        return evaluate_connector_coverage(
            observed,
            config.interfaces,
            config.connector_reviews,
            inventory_review=config.connector_inventory_review,
            netlist_sha256=netlist_sha256,
            project_manifest_sha256=project_manifest_sha256,
        )

    registry = load_registry(root)
    catalog_relative = registry.catalogs.interfaces
    catalog_path = repo_path(root, catalog_relative)
    catalog_hash: str | None = None
    catalog: InterfacesCatalog | None = None
    issues: list[str] = []
    try:
        catalog_hash = digest(catalog_path)
        catalog = read_model(catalog_path, InterfacesCatalog)
        if digest(catalog_path) != catalog_hash:
            issues.append("Interface catalog changed during connector coverage inspection")
    except (OSError, ValueError, TypeError) as exc:
        issues.append(f"Could not read the configured interface catalog: {exc}")

    interfaces: dict[str, InterfaceRecord] = {}
    if catalog is not None:
        for record in catalog.interfaces:
            if record.id in interfaces:
                issues.append(f"Interface catalog repeats ID {record.id}")
            else:
                interfaces[record.id] = record
        missing = sorted(set(config.interfaces) - interfaces.keys())
        issues.extend(
            f"Project interface ID is absent from the catalog: {identifier}"
            for identifier in missing
        )

    return evaluate_connector_coverage(
        observed,
        config.interfaces,
        config.connector_reviews,
        interfaces=interfaces,
        interface_catalog_path=catalog_relative,
        interface_catalog_sha256=catalog_hash,
        catalog_issues=tuple(issues),
        inventory_review=config.connector_inventory_review,
        netlist_sha256=netlist_sha256,
        project_manifest_sha256=project_manifest_sha256,
    )
