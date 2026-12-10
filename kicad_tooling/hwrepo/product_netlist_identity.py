"""Source-bound product identity checks for captured KiCad netlists."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path
from types import MappingProxyType

from . import project_models
from .model_primitives import Reference
from .native_netlist_evidence import (
    capture_native_netlist,
    native_netlist_capture_matches,
)
from .native_netlist_evidence_models import NativeNetlistCapture
from .netlist_identity_models import (
    NetlistComponentIndex,
    NetlistComponentIndexBuilder,
    NetlistFieldName,
    NetlistIdentityReport,
)
from .part_catalog_models import PartStatus
from .project_configuration_sources import (
    ProjectConfigurationSelection,
    capture_project_configuration_selection,
)


def check_project_netlist(
    root: Path,
    project_id: str,
    path: Path,
    *,
    project_configuration_selection: ProjectConfigurationSelection | None = None,
) -> NetlistIdentityReport:
    """Verify actual exported KiCad PART_ID fields against typed product records."""
    capture = capture_native_netlist(path)
    result = check_project_netlist_capture(
        root,
        project_id,
        capture,
        project_configuration_selection=project_configuration_selection,
    )
    if not native_netlist_capture_matches(capture):
        raise ValueError("Native netlist changed during product identity validation")
    return result


def check_project_netlist_capture(
    root: Path,
    project_id: str,
    capture: NativeNetlistCapture,
    *,
    project_configuration_selection: ProjectConfigurationSelection | None = None,
) -> NetlistIdentityReport:
    """Compare product identity against component fields from one captured netlist."""
    if project_configuration_selection is None:
        project_configuration_selection = capture_project_configuration_selection(
            root,
            (project_id,),
        )
    project_configuration_selection.require_scope(
        (project_id,),
        label="Product netlist identity",
    )
    project_configuration_selection.require_current(
        root,
        label="Product netlist identity configuration",
    )
    from .product import load_repository

    repository = load_repository(
        root,
        (project_id,),
        project_configuration_selection=project_configuration_selection,
    )
    if repository.issues:
        raise ValueError(f"Product policy failed: {repository.issues}")
    bindings = tuple(
        assembly
        for product in repository.products
        for assembly in product.assemblies
        if assembly.project_id == project_id
    )
    project = repository.projects[project_id]
    project_sources = project_configuration_selection.project(project_id)
    if project_sources is None:
        raise ValueError(f"Product netlist identity omits captured project {project_id}")
    if not bindings and not project.component_identity.required:
        report = NetlistIdentityReport(
            status="NOT_APPLICABLE", reason="Project does not require component identity"
        )
        project_configuration_selection.require_current(
            root,
            label="Product netlist identity configuration",
        )
        return report
    components = _capture_netlist_component_index(ET.fromstring(capture.content))
    if project.component_identity.required:
        config: project_models.ProjectConfig = project_sources.config
        validation: project_models.ProjectValidationContract = config.validation
        if isinstance(
            validation,
            (project_models.PcbValidationContract, project_models.SchematicValidationContract),
        ):
            expected_parts = {
                ref: component.part_id for ref, component in validation.components.items()
            }
            if set(components) != set(expected_parts):
                raise ValueError("KiCad and project component inventories differ")
            for reference, identifier in expected_parts.items():
                if identifier is None or components[reference].get(_PART_ID_FIELD) != identifier:
                    raise ValueError(f"KiCad PART_ID mismatch: {reference}, expected {identifier}")
        actual_ids = {fields.get(_PART_ID_FIELD) for fields in components.values()}
        if not components or actual_ids != set(project.component_identity.part_ids):
            raise ValueError("KiCad PART_ID inventory differs from the standalone project")
        for reference, fields in components.items():
            part = repository.parts.get(fields.get(_PART_ID_FIELD, ""))
            if part is None:
                raise ValueError(f"Unknown KiCad PART_ID at {reference}")
            if part.status is PartStatus.APPROVED and (
                fields.get(_MANUFACTURER_FIELD) != part.manufacturer
                or fields.get(_MPN_FIELD) != part.mpn
            ):
                raise ValueError(f"KiCad Manufacturer/MPN mismatch: {reference}")
    for assembly in bindings:
        expected = {member.ref: member.item for member in assembly.members}
        if set(components) != set(expected):
            raise ValueError("KiCad and product instance inventories differ")
        for reference, identifier in expected.items():
            if components[reference].get(_PART_ID_FIELD) != identifier:
                raise ValueError(f"KiCad PART_ID mismatch: {reference}, expected {identifier}")
            part = repository.parts[identifier]
            if part.status is PartStatus.APPROVED:
                if components[reference].get(_MANUFACTURER_FIELD) != part.manufacturer:
                    raise ValueError(f"KiCad Manufacturer mismatch: {reference}")
                if components[reference].get(_MPN_FIELD) != part.mpn:
                    raise ValueError(f"KiCad MPN mismatch: {reference}")
    report = NetlistIdentityReport(
        status="PASS",
        assemblies=tuple(sorted(assembly.id for assembly in bindings)),
        components=len(components),
    )
    project_configuration_selection.require_current(
        root,
        label="Product netlist identity configuration",
    )
    return report


_PART_ID_FIELD = NetlistFieldName("PART_ID")

_MANUFACTURER_FIELD = NetlistFieldName("Manufacturer")

_MPN_FIELD = NetlistFieldName("MPN")


def _capture_netlist_component_index(tree: ET.Element) -> NetlistComponentIndex:
    """Parse the native component field index once and retain it read-only."""
    builder: NetlistComponentIndexBuilder = {}
    for component in tree.findall("./components/comp"):
        reference: Reference = component.attrib["ref"]
        if reference in builder:
            raise ValueError(f"Duplicate KiCad reference {reference}")
        fields: dict[NetlistFieldName, str] = {}
        for field in component.findall("./fields/field"):
            name = NetlistFieldName(field.attrib["name"])
            if name in fields:
                raise ValueError(f"Duplicate KiCad fields at {reference}")
            fields[name] = field.text or ""
        builder[reference] = fields
    return MappingProxyType(
        {reference: MappingProxyType(dict(fields)) for reference, fields in builder.items()}
    )
