"""Synthetic project setup for mapped connector role split verification."""

from pathlib import Path
from typing import Literal

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.models import (
    ComponentContract,
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
    InterfacePin,
    InterfaceRecord,
    InterfacesCatalog,
    NetlistContract,
    ProjectManifest,
)
from tests.verify_connector_peer_gate_support import create_connector_peer_lint_project


def role_split_netlist() -> NetlistContract:
    """Named contacts with independent native net assignments."""
    return NetlistContract(
        components={"J1": ComponentContract(value="Synthetic port", footprint="Synthetic:Port")},
        nets={"NODE_A": ("J1.1",), "NODE_B": ("J1.2",)},
        component_symbols={"J1": "Synthetic:Port"},
        component_pin_numbers={"J1": ("1", "2")},
        pin_functions={"J1.1": "CONTACT_A", "J1.2": "CONTACT_B"},
        pin_electrical_types={"J1.1": "passive", "J1.2": "passive"},
    )


def create_role_split_project(
    path: Path, role: Literal["supply", "return"], *, separate_domains: bool = False
) -> Path:
    """Install the reviewed synthetic map in a disposable project."""
    root = create_connector_peer_lint_project(path)
    interface = InterfaceRecord(
        id="synthetic-role-port",
        revision="synthetic-1",
        pins=tuple(
            InterfacePin(
                number=str(index),
                signal=f"CONTACT_{index}",
                role=role,
                direction="passive",
                voltage_domain=f"{role}-{index}" if separate_domains else f"{role}-common",
                mating=f"CONTACT_{index}",
                orientation="straight",
                mechanical_clearance="synthetic",
            )
            for index in (1, 2)
        ),
    )
    write_model(
        root / "catalog/interfaces.json",
        InterfacesCatalog(schema_version="1", interfaces=(interface,)),
    )
    manifest_path = root / "examples/projects/controller/project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "interfaces": (interface.id,),
                "connector_reviews": (
                    ConnectorInterfaceReview(
                        reference="J1",
                        disposition="interface",
                        basis="Synthetic reviewed pinout",
                        interface_id=interface.id,
                        pin_map={"1": "1", "2": "2"},
                    ),
                ),
                "connector_inventory_review": ConnectorInventoryReview(
                    basis="Synthetic complete inventory"
                ),
            }
        ),
    )
    return root
