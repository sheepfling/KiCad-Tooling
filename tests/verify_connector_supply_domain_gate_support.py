"""Source-bound synthetic project setup for connector supply-domain review."""

from pathlib import Path

from kicad_tooling.hwrepo.connector_coverage_models import ConnectorInventoryReview
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.interface_catalog_models import InterfacesCatalog
from kicad_tooling.hwrepo.models import ComponentContract, NetlistContract, ProjectManifest
from tests.design_lint_fixtures.connector_coverage import (
    connector_supply_role_catalog,
    connector_supply_role_netlist,
    connector_supply_role_reviews,
)
from tests.verify_connector_peer_gate_support import create_connector_peer_lint_project


def supply_domain_netlist(*, common: bool = True) -> NetlistContract:
    """Add native component records required by the XML evidence adapter."""
    observed = connector_supply_role_netlist(common_supply=common)
    return observed.model_copy(
        update={
            "components": {
                reference: ComponentContract(value="Synthetic port", footprint="Synthetic:Port")
                for reference in ("J1", "J2")
            }
        }
    )


def create_supply_domain_project(path: Path, *, same_domain: bool = False) -> Path:
    """Write the reviewed synthetic interface map into a disposable project."""
    root = create_connector_peer_lint_project(path)
    catalog = connector_supply_role_catalog(
        serial_voltage_domain="external-5v" if same_domain else "serial-vbus"
    )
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
                "connector_reviews": connector_supply_role_reviews(),
                "connector_inventory_review": ConnectorInventoryReview(
                    basis="Synthetic inventory covers both ports"
                ),
            }
        ),
    )
    return root
