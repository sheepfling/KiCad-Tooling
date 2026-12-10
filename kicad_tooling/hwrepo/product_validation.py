"""Cross-record validation for typed product and project records."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Protocol, TypeVar

from kicad_tooling.hwrepo.interface_catalog_models import InterfaceRecord
from kicad_tooling.hwrepo.part_catalog_models import (
    PartRecord,
)
from kicad_tooling.hwrepo.product_models import (
    AssemblyKind,
    Assurance,
    Connection,
    ConnectionKind,
    EvidenceKind,
    Harness,
    MechanicalHandoff,
    ProductInstancePath,
    ProductRecord,
    Terminal,
    TerminalKind,
)

from . import project_models
from .discovery import (
    load_config,
)
from .policy_issue_models import PolicyIssue
from .product_occurrences import excluded, occurrences
from .product_validation_inputs import (
    ProductSupportingFileCapture,
    capture_product_supporting_files,
)
from .project_configuration_sources import (
    ProjectConfigurationSelection,
)


class HasIdentifier(Protocol):
    id: str


Record = TypeVar("Record", bound=HasIdentifier)


def index_by_id(
    records: Iterable[Record], label: str
) -> tuple[dict[str, Record], tuple[PolicyIssue, ...]]:
    result: dict[str, Record] = {}
    issues: list[PolicyIssue] = []
    casefolded: set[str] = set()
    for record in records:
        if record.id.casefold() in casefolded:
            issues.append(PolicyIssue(code="DUPLICATE_ID", location=label, message=record.id))
        casefolded.add(record.id.casefold())
        result[record.id] = record
    return result, tuple(issues)


def validate_product(
    root: Path,
    product: ProductRecord,
    parts: Mapping[str, PartRecord],
    interfaces: Mapping[str, InterfaceRecord],
    projects: Mapping[str, project_models.ProjectRecord],
    *,
    project_configuration_selection: ProjectConfigurationSelection | None = None,
    supporting_files: ProductSupportingFileCapture | None = None,
) -> tuple[PolicyIssue, ...]:
    """Apply cross-record rules that cannot be expressed in one Pydantic model."""
    supporting_files = (
        capture_product_supporting_files(root, product)
        if supporting_files is None
        else supporting_files
    )
    supporting_files.require_product_scope(product)
    issues: list[PolicyIssue] = []

    def fail(code: str, location: str, message: str) -> None:
        issues.append(PolicyIssue(code=code, location=location, message=message))

    assemblies, index_issues = index_by_id(product.assemblies, "assemblies")
    issues.extend(index_issues)
    terminals, index_issues = index_by_id(product.terminals, "terminals")
    issues.extend(index_issues)
    connections, index_issues = index_by_id(product.connections, "connections")
    issues.extend(index_issues)
    variants, index_issues = index_by_id(product.variants, "variants")
    issues.extend(index_issues)
    evidence, index_issues = index_by_id(product.evidence, "evidence")
    issues.extend(index_issues)
    harnesses, index_issues = index_by_id(product.harnesses, "harnesses")
    issues.extend(index_issues)
    mechanical, index_issues = index_by_id(product.mechanical, "mechanical")
    issues.extend(index_issues)

    for identifier in set(assemblies) & set(parts):
        fail("DUPLICATE_ID", identifier, "Part and assembly identities must not collide")
    if product.root_assembly not in assemblies:
        fail("ASSEMBLY_REF", "root_assembly", "Missing root assembly")

    configurations: dict[str, project_models.PcbValidationContract] = {}
    project_bindings: dict[str, project_models.ProjectRecord] = {}
    for assembly in assemblies.values():
        member_refs: set[str] = set()
        for member in assembly.members:
            if member.ref.casefold() in member_refs:
                fail("DUPLICATE_INSTANCE", assembly.id, member.ref)
            member_refs.add(member.ref.casefold())
            if member.item not in parts and member.item not in assemblies:
                fail("PART_REF", assembly.id, member.item)

        if assembly.kind is AssemblyKind.PURCHASED:
            if (
                assembly.purchase_part not in parts
                or assembly.members
                or assembly.project_id is not None
            ):
                fail(
                    "PURCHASED_ASSEMBLY",
                    assembly.id,
                    "Needs one catalog purchase_part, no expanded members or project",
                )
        elif not assembly.members or assembly.purchase_part is not None:
            fail(
                "ASSEMBLY_KIND",
                assembly.id,
                "Built/phantom assemblies need members and no purchase_part",
            )

        if assembly.project_id is not None:
            project = projects.get(assembly.project_id)
            if project is None:
                fail("PROJECT_REF", assembly.id, assembly.project_id)
                continue
            try:
                captured = (
                    None
                    if project_configuration_selection is None
                    else project_configuration_selection.project(project.id)
                )
                project_config: project_models.ProjectConfig = (
                    captured.config if captured is not None else load_config(root, project.config)
                )
                validation: project_models.ProjectValidationContract = project_config.validation
                project_bindings[assembly.id] = project
                if (
                    assembly.kind is not AssemblyKind.BUILT
                    or project_config.kind is not project_models.ProjectKind.PCB
                    or not isinstance(validation, project_models.PcbValidationContract)
                ):
                    fail("KICAD_MEMBERS", assembly.id, "Only a built assembly may map to KiCad")
                else:
                    configurations[assembly.id] = validation
                    if set(validation.components) != {member.ref for member in assembly.members}:
                        fail(
                            "KICAD_MEMBERS",
                            assembly.id,
                            "Assembly members must match every KiCad component reference",
                        )
                if any(
                    member.quantity != 1 or member.item not in parts for member in assembly.members
                ):
                    fail(
                        "KICAD_MEMBERS",
                        assembly.id,
                        "Each mapped symbol must identify one catalog part",
                    )
            except (OSError, ValueError) as exc:
                fail("PROJECT_REF", assembly.id, str(exc))

    # Check every assembly, including a definition accidentally disconnected from root.
    for assembly in assemblies.values():
        try:
            occurrences(product.model_copy(update={"root_assembly": assembly.id}))
        except ValueError as exc:
            fail("ASSEMBLY_GRAPH", assembly.id, str(exc))
    if issues:
        return tuple(issues)

    instances = occurrences(product)
    used_parts = {occurrence.item for occurrence in instances.values() if occurrence.item in parts}
    used_parts.update(
        assembly.purchase_part
        for assembly in assemblies.values()
        if assembly.kind is AssemblyKind.PURCHASED and assembly.purchase_part is not None
    )
    for identifier in sorted(used_parts):
        part = parts[identifier]
        if not part.revision or part.unit != "each":
            fail(
                "PART_METADATA",
                identifier,
                "Needs a revision and unit=each; fractional consumables are not supported in v1",
            )

    for variant in variants.values():
        if len(set(variant.exclude)) != len(variant.exclude):
            fail("VARIANT_REF", variant.id, "Duplicate exclusion")
        for path in variant.exclude:
            if path not in instances:
                fail("VARIANT_REF", variant.id, f"Unknown excluded instance {path}")
        for project_id in variant.board_variants:
            matching = (
                path
                for path, occurrence in instances.items()
                if (assembly := assemblies.get(occurrence.item)) is not None
                and assembly.project_id == project_id
                and not excluded(path, variant)
            )
            if not any(matching):
                fail(
                    "VARIANT_BOARD",
                    variant.id,
                    f"Board variant maps {project_id} without an included board occurrence",
                )

    terminal_pairs: set[tuple[str, str]] = set()
    for terminal in terminals.values():
        occurrence = instances.get(ProductInstancePath(terminal.instance))
        if occurrence is None or occurrence.quantity != 1:
            fail(
                "TERMINAL_REF",
                terminal.id,
                "Endpoint needs one uniquely addressed instance",
            )
            continue
        pair = (terminal.instance, terminal.pin)
        if pair in terminal_pairs:
            fail("DUPLICATE_TERMINAL", terminal.id, str(pair))
        terminal_pairs.add(pair)
        parent, _, reference = terminal.instance.rpartition(".")
        parent_item = instances.get(ProductInstancePath(parent))
        config = configurations.get(parent_item.item) if parent_item is not None else None
        project = project_bindings.get(parent_item.item) if parent_item is not None else None
        if config is not None:
            nodes = {node for values in config.nets.values() for node in values}
            if (
                terminal.kind is not TerminalKind.ELECTRICAL
                or f"{reference}.{terminal.pin}" not in nodes
            ):
                fail(
                    "KICAD_TERMINAL",
                    terminal.id,
                    "Terminal absent from the declared KiCad netlist contract",
                )
        if (terminal.interface_id is None) != (terminal.interface_pin is None):
            fail(
                "INTERFACE_BINDING",
                terminal.id,
                "Interface ID and interface pin must be present together",
            )
        elif terminal.interface_id is not None and terminal.interface_pin is not None:
            interface = interfaces.get(terminal.interface_id)
            if terminal.kind is not TerminalKind.ELECTRICAL:
                fail(
                    "INTERFACE_BINDING", terminal.id, "Bound interface terminal must be electrical"
                )
            if project is None or terminal.interface_id not in project.interfaces:
                fail(
                    "INTERFACE_BINDING",
                    terminal.id,
                    "Terminal interface is not declared by its KiCad project",
                )
            elif interface is None:
                fail("INTERFACE_REF", terminal.id, terminal.interface_id)
            elif terminal.interface_pin not in {pin.number for pin in interface.pins}:
                fail("INTERFACE_PIN", terminal.id, terminal.interface_pin)

    claims: dict[str, Connection | Harness | MechanicalHandoff] = {
        **connections,
        **harnesses,
        **mechanical,
    }
    if len(claims) != len(connections) + len(harnesses) + len(mechanical):
        fail(
            "DUPLICATE_ID",
            product.id,
            "Claim identities must be unique across relation, harness and mechanical records",
        )

    for record in evidence.values():
        captured_file = supporting_files.for_path(record.path)
        if captured_file.state != "PRESENT":
            fail(
                "EVIDENCE_PATH",
                record.id,
                captured_file.issue or "Evidence file is unavailable",
            )
        elif captured_file.identity is None or captured_file.identity.sha256 != record.sha256:
            fail("EVIDENCE_HASH", record.id, "Evidence content changed")
        for claim in record.claims:
            if claim not in claims:
                fail("EVIDENCE_CLAIM", record.id, claim)

    required_kind = {
        Assurance.VERIFIED: EvidenceKind.TEST_REPORT,
        Assurance.MANUFACTURER_DOCUMENTED: EvidenceKind.DATASHEET,
        Assurance.OBSERVED: EvidenceKind.OBSERVATION,
    }
    all_claims: tuple[Connection | Harness | MechanicalHandoff, ...] = (
        *connections.values(),
        *harnesses.values(),
        *mechanical.values(),
    )
    for claim in all_claims:
        evidence_kinds: set[EvidenceKind] = set()
        for evidence_id in claim.evidence:
            record = evidence.get(evidence_id)
            if record is None or claim.id not in record.claims:
                fail("EVIDENCE_REF", claim.id, evidence_id)
            else:
                evidence_kinds.add(record.kind)
        required = required_kind.get(claim.assurance)
        if required is not None and required not in evidence_kinds:
            fail(
                "ASSURANCE_EVIDENCE",
                claim.id,
                f"{claim.assurance.value} requires scoped {required.value}",
            )

    allocated: set[tuple[str, str]] = set()
    used_harnesses: set[str] = set()
    endpoint_types = {
        ConnectionKind.ELECTRICAL: TerminalKind.ELECTRICAL,
        ConnectionKind.MECHANICAL: TerminalKind.MECHANICAL,
        ConnectionKind.PROTOCOL: TerminalKind.LOGICAL,
    }
    for connection in connections.values():
        from_endpoint = terminals.get(connection.from_terminal)
        to_endpoint = terminals.get(connection.to_terminal)
        if from_endpoint is None or to_endpoint is None:
            fail("ENDPOINT_REF", connection.id, "Missing terminal")
            continue
        endpoints: tuple[Terminal, Terminal] = (from_endpoint, to_endpoint)
        if connection.from_terminal == connection.to_terminal:
            fail("ENDPOINT_REF", connection.id, "Self-connection")
        expected_kind = endpoint_types.get(connection.kind)
        if expected_kind is not None and any(
            endpoint.kind is not expected_kind for endpoint in endpoints
        ):
            fail(
                "RELATION_KIND",
                connection.id,
                "Relation and endpoint semantics disagree",
            )

        harness = harnesses.get(connection.harness) if connection.harness is not None else None
        if connection.harness is not None:
            if connection.kind is not ConnectionKind.ELECTRICAL or harness is None:
                fail(
                    "HARNESS_REF",
                    connection.id,
                    "Only electrical relations may reference an existing harness",
                )
            else:
                used_harnesses.add(harness.id)
                if not any(endpoint.interface_id is not None for endpoint in endpoints):
                    fail(
                        "HARNESS_INTERFACE",
                        connection.id,
                        "Harness conductor needs at least one controlled interface endpoint",
                    )

        if len(set(connection.variants)) != len(connection.variants):
            fail("VARIANT_REF", connection.id, "Duplicate variant")
        for variant_id in connection.variants:
            variant = variants.get(variant_id)
            if variant is None:
                fail("VARIANT_REF", connection.id, variant_id)
                continue
            for endpoint in endpoints:
                if excluded(endpoint.instance, variant):
                    fail(
                        "VARIANT_ENDPOINT",
                        connection.id,
                        f"{variant_id} excludes {endpoint.instance}",
                    )
                allocation = (variant_id, endpoint.id)
                if connection.kind is ConnectionKind.ELECTRICAL and endpoint.exclusive:
                    if allocation in allocated:
                        fail(
                            "TERMINAL_ALLOCATION",
                            connection.id,
                            f"{variant_id}: {endpoint.id} already allocated",
                        )
                    allocated.add(allocation)
            if harness is not None and excluded(harness.instance, variant):
                fail("VARIANT_HARNESS", connection.id, variant_id)

    for harness in harnesses.values():
        occurrence = instances.get(ProductInstancePath(harness.instance))
        if occurrence is None or occurrence.quantity != 1:
            fail(
                "HARNESS_INSTANCE",
                harness.id,
                "Missing or non-unique harness instance",
            )
        if harness.id not in used_harnesses:
            fail("HARNESS_UNUSED", harness.id, "No electrical conductor references this harness")

    for handoff in mechanical.values():
        for instance in handoff.instances:
            if instance not in instances:
                fail("MECHANICAL_INSTANCE", handoff.id, instance)
        drawing = supporting_files.for_path(handoff.drawing)
        if drawing.state == "MISSING":
            fail("MECHANICAL_DRAWING", handoff.id, "Missing drawing/reference")
        elif drawing.state == "UNAVAILABLE":
            fail(
                "MECHANICAL_DRAWING",
                handoff.id,
                drawing.issue or "Drawing is unavailable",
            )
    return tuple(issues)
