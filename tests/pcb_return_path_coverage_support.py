"""Synthetic connector-map inputs shared by PCB return coverage regressions."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from kicad_tooling.hwrepo.connector_coverage_models import (
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
)
from kicad_tooling.hwrepo.contracts import read_model, repo_path, write_model
from kicad_tooling.hwrepo.discovery import load_registry
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import (
    InterfacePin,
    InterfaceRecord,
    InterfacesCatalog,
    NetlistContract,
    ProjectConfig,
    ProjectManifest,
    ValidationSummary,
)
from kicad_tooling.validate import hashes


def install_synthetic_connector_return_map(
    root: Path,
    manifest_path: Path,
    connector_pins: Mapping[str, tuple[str, ...]],
    *,
    interface_id: str,
    basis: str,
) -> str:
    """Install a complete, source-bound return-role map in a disposable checkout."""
    registry = load_registry(root)
    catalog_path = repo_path(root, registry.catalogs.interfaces)
    catalog = read_model(catalog_path, InterfacesCatalog)
    pin_numbers = sorted({number for numbers in connector_pins.values() for number in numbers})
    interface = InterfaceRecord(
        id=interface_id,
        revision="fixture-v1",
        pins=tuple(
            InterfacePin(
                number=number,
                signal="GND",
                role="return",
                direction="passive",
                voltage_domain="synthetic-return",
                mating="GND",
                orientation="straight",
                mechanical_clearance="synthetic",
            )
            for number in pin_numbers
        ),
    )
    write_model(
        catalog_path,
        catalog.model_copy(update={"interfaces": (*catalog.interfaces, interface)}),
    )
    manifest = read_model(manifest_path, ProjectManifest)
    reviews = tuple(
        ConnectorInterfaceReview(
            reference=reference,
            disposition="interface",
            basis=basis,
            interface_id=interface_id,
            pin_map={number: number for number in numbers},
        )
        for reference, numbers in sorted(connector_pins.items())
    )
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "interfaces": (interface_id,),
                "connector_reviews": reviews,
                "connector_inventory_review": ConnectorInventoryReview(
                    basis="Synthetic fixture connector inventory is complete"
                ),
            }
        ),
    )
    return registry.catalogs.interfaces


def install_synthetic_netlist_summary(observed: NetlistContract, summary_path: Path) -> None:
    """Update disposable native-summary artifacts with a typed synthetic netlist."""
    from tests.electrical_parity_support import contract_netlist_xml

    netlist_path = summary_path.parent / "netlist.xml"
    netlist_path.write_text(contract_netlist_xml(observed), encoding="utf-8")
    summary = read_model(summary_path, ValidationSummary)
    write_model(
        summary_path,
        summary.model_copy(
            update={
                "artifacts_sha256": {
                    **summary.artifacts_sha256,
                    "netlist.xml": digest(netlist_path),
                }
            }
        ),
    )


def refresh_synthetic_summary_source_binding(
    root: Path, config: ProjectConfig, summary_path: Path
) -> None:
    """Rebind fake native evidence after a synthetic PCB source is written."""
    summary = read_model(summary_path, ValidationSummary)
    current = hashes(root, config.source_roots)
    checks = dict(summary.checks)
    for key in ("source_scope", "source_unchanged"):
        checks[key] = checks[key].model_copy(update={"source_hashes": current})
    write_model(summary_path, summary.model_copy(update={"checks": checks}))
