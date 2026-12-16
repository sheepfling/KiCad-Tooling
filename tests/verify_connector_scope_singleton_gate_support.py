"""Synthetic source-bound projects for connector comparison-scope review."""

from pathlib import Path

from kicad_tooling.hwrepo.connector_coverage_models import (
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
)
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.interface_catalog_models import InterfacesCatalog
from kicad_tooling.hwrepo.models import ComponentContract, NetlistContract, ProjectManifest
from tests.design_lint_fixtures.connector_coverage import connector_return_role_catalog
from tests.design_lint_fixtures.connector_mixed_return import two_usb_one_serial_return_case
from tests.verify_connector_peer_gate_support import create_connector_peer_lint_project


def scope_singleton_case(
    *, shared_scope: bool = False, incomplete: bool = False
) -> tuple[NetlistContract, tuple[ConnectorInterfaceReview, ...]]:
    """Build reviewed scopes for two USB ports and one serial port."""
    groups = {"J1": "usb-returns", "J2": "serial-return", "J3": "usb-returns"}
    if shared_scope:
        groups = dict.fromkeys(groups, "all-returns")
    if incomplete:
        del groups["J2"]
    observed, coverage = two_usb_one_serial_return_case(
        common_return=True, return_comparison_groups=groups
    )
    observed = observed.model_copy(
        update={
            "components": {
                reference: ComponentContract(value="Synthetic port", footprint="Synthetic:Port")
                for reference in ("J1", "J2", "J3")
            }
        }
    )
    reviews = tuple(
        ConnectorInterfaceReview(
            reference=entry.reference,
            disposition="interface",
            basis=entry.basis or "Synthetic interface review",
            interface_id=entry.interface_id,
            pin_map=entry.interface_pin_map,
            peer_assignment_group=entry.peer_assignment_group,
            peer_assignment_basis=entry.peer_assignment_basis,
            return_comparison_group=entry.return_comparison_group,
            return_comparison_basis=entry.return_comparison_basis,
        )
        for entry in coverage.entries
    )
    return observed, reviews


def create_scope_singleton_project(
    path: Path, reviews: tuple[ConnectorInterfaceReview, ...]
) -> Path:
    """Bind the synthetic interface catalog and authored scopes to a project."""
    root = create_connector_peer_lint_project(path)
    catalog = connector_return_role_catalog()
    write_model(
        root / "catalog/interfaces.json",
        InterfacesCatalog(schema_version="1", interfaces=tuple(catalog.values())),
    )
    manifest_path = root / "examples/projects/controller/project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "interfaces": tuple(catalog),
                "connector_reviews": reviews,
                "connector_inventory_review": ConnectorInventoryReview(
                    basis="Synthetic inventory covers all three ports"
                ),
            }
        ),
    )
    return root
