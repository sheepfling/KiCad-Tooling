"""Disposable project setup for mapped connector return-domain review."""

from pathlib import Path

from kicad_tooling.hwrepo.contracts import write_model
from kicad_tooling.hwrepo.interface_catalog_models import InterfacesCatalog
from kicad_tooling.hwrepo.models import NetlistContract
from tests.design_lint_fixtures.connector_return_domain_sharing import (
    return_domain_catalog,
    return_domain_fixture,
)
from tests.verify_connector_supply_domain_gate_support import (
    create_supply_domain_project,
    supply_domain_netlist,
)


def return_domain_netlist(*, common: bool = True) -> NetlistContract:
    observed, _ = return_domain_fixture(common=common)
    return observed.model_copy(update={"components": supply_domain_netlist().components})


def create_return_domain_project(path: Path, *, same_domain: bool = False) -> Path:
    root = create_supply_domain_project(path, same_domain=same_domain)
    interfaces = tuple(return_domain_catalog(same_domain=same_domain).values())
    write_model(
        root / "catalog/interfaces.json",
        InterfacesCatalog(schema_version="1", interfaces=interfaces),
    )
    return root
