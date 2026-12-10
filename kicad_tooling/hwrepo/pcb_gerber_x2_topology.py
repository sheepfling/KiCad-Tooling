"""Compare exported copper continuity with bound IPC-D-356 contacts."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path

from .contracts import read_regular_bytes
from .pcb_gerber_x2_contact_checks import (
    add_contact_findings_and_connections,
    open_contact_net_findings,
    via_short_findings,
)
from .pcb_gerber_x2_errors import IncompleteGerberEvidence
from .pcb_gerber_x2_excellon import read_full_stack_plated_drill, read_plated_drill
from .pcb_gerber_x2_feature_geometry import (
    MAX_GERBER_FILE_BYTES,
    cross_net_feature_intersections,
)
from .pcb_gerber_x2_ipc356 import read_ipc356_contacts
from .pcb_gerber_x2_island_checks import (
    no_d356_contact_copper_findings,
    uncontacted_copper_findings,
)
from .pcb_gerber_x2_models import PcbGerberX2NetTieAuthorization
from .pcb_gerber_x2_native_pad_connections import connect_source_native_pads
from .pcb_gerber_x2_native_via_connections import connect_source_native_vias
from .pcb_gerber_x2_pin_relationship_checks import evaluate_exported_pin_relationships
from .pcb_gerber_x2_release_inputs import PcbGerberX2ReleaseInputs
from .pcb_gerber_x2_return_domain_checks import evaluate_exported_return_domains
from .pcb_gerber_x2_runtime import GERBONARA_VERSION, SHAPELY_VERSION
from .pcb_gerber_x2_topology_findings import make_topology_finding
from .pcb_gerber_x2_topology_graph import (
    build_copper_connectivity_graph,
)
from .pcb_gerber_x2_topology_models import (
    PcbGerberX2TopologyFinding,
    PcbGerberX2TopologyResult,
)
from .pcb_gerber_x2_via_spans import expected_partial_drill_file_functions

MAX_AUXILIARY_ARTIFACT_BYTES = 128 * 1024 * 1024


def _expected_file_function(index: int, count: int) -> tuple[str, str, str]:
    layer_number = index + 1
    side = "Top" if index == 0 else "Bot" if index == count - 1 else "Inr"
    return ("Copper", f"L{layer_number}", side)


def _artifact_digest(path: Path, expected_sha256: str, label: str, maximum: int) -> str:
    try:
        content = read_regular_bytes(path, maximum=maximum).content
    except (OSError, ValueError) as exc:
        raise IncompleteGerberEvidence(f"Cannot read current {label} artifact") from exc
    actual = sha256(content).hexdigest()
    if actual != expected_sha256:
        raise IncompleteGerberEvidence(f"Current {label} differs from its release binding")
    return actual


def _validate_release_bindings(inputs: PcbGerberX2ReleaseInputs) -> tuple[str, ...]:
    authorization = PcbGerberX2NetTieAuthorization.model_validate(inputs.authorization)
    if (
        inputs.source_commit != authorization.source_commit
        or inputs.board_sha256 != authorization.board_sha256
        or inputs.project_configuration_identity != authorization.project_configuration_identity
    ):
        raise IncompleteGerberEvidence("Gerber topology inputs differ from current source identity")
    count = len(inputs.copper_layers)
    declared_layers = tuple(layer.casefold() for layer in authorization.copper_layers)
    actual_layers = tuple(layer.layer.casefold() for layer in inputs.copper_layers)
    if count < 2 or actual_layers != declared_layers:
        raise IncompleteGerberEvidence(
            "Gerber topology input does not match the approved copper stack"
        )

    identity = authorization.project_configuration_identity
    evidence = [
        str(inputs.export_report_sha256),
        str(inputs.board_sha256),
        str(authorization.requirements_sha256),
        str(authorization.native_snapshot_sha256),
        str(authorization.native_command_sha256),
        str(authorization.probe_sha256),
        str(identity.project_manifest.sha256),
        str(identity.checks_contract.sha256),
        str(identity.toolchains_catalog.sha256),
    ]
    for index, layer in enumerate(inputs.copper_layers):
        expected = _expected_file_function(index, count)
        if (
            layer.geometry.file_function != expected
            or layer.geometry.source_sha256 != layer.artifact.sha256
            or layer.geometry.parser_version != GERBONARA_VERSION
            or layer.geometry.geometry_version != SHAPELY_VERSION
        ):
            raise IncompleteGerberEvidence("Gerber layer identity differs from release binding")
        evidence.append(
            _artifact_digest(
                layer.artifact.path,
                layer.artifact.sha256,
                f"{layer.layer} copper",
                MAX_GERBER_FILE_BYTES,
            )
        )
    for drill in inputs.partial_plated_drills:
        evidence.append(
            _artifact_digest(
                drill.path,
                drill.sha256,
                "partial-stack plated drill",
                MAX_AUXILIARY_ARTIFACT_BYTES,
            )
        )
    evidence.append(
        _artifact_digest(
            inputs.nonplated_drill.path,
            inputs.nonplated_drill.sha256,
            "nonplated drill",
            MAX_AUXILIARY_ARTIFACT_BYTES,
        )
    )
    return tuple(evidence)


def _cross_net_findings(
    inputs: PcbGerberX2ReleaseInputs,
    source_evidence: tuple[str, ...],
) -> tuple[tuple[PcbGerberX2TopologyFinding, ...], tuple[tuple[str, str], ...]]:
    findings: list[PcbGerberX2TopologyFinding] = []
    authorized_feature_links: set[tuple[str, str]] = set()
    for layer in inputs.copper_layers:
        for intersection in cross_net_feature_intersections(layer.geometry, inputs.authorization):
            if intersection.authorized_by_source_bound_tie:
                authorized_feature_links.add(
                    (intersection.left_feature_id, intersection.right_feature_id)
                )
                continue
            if intersection.approximation_only:
                code = "pcb.export_connectivity.possible_short"
                summary = (
                    f"Distinct nets may overlap in exported {layer.layer} copper "
                    "within round-feature approximation"
                )
            else:
                code = "pcb.export_connectivity.short"
                summary = f"Distinct nets overlap in exported {layer.layer} copper"
            findings.append(
                make_topology_finding(
                    code,
                    summary,
                    nets=(intersection.left_net, intersection.right_net),
                    layers=(layer.layer,),
                    contacts=(intersection.left_feature_id, intersection.right_feature_id),
                    evidence=source_evidence,
                )
            )
    return tuple(findings), tuple(sorted(authorized_feature_links))


def evaluate_pcb_gerber_x2_topology(
    inputs: PcbGerberX2ReleaseInputs,
    *,
    return_domains_active: bool = False,
) -> PcbGerberX2TopologyResult:
    """Return candidates for open nets, cross-net joins, and missing plated spans.

    This narrow evaluator supports native full-stack plated pads and via spans,
    connected IPC-D-356 pad or via records, and positive X2 copper from the
    pinned parser/geometry runtime.
    Findings are review candidates; they do not certify manufacturing
    connectivity or replace board-level electrical requirements.
    """
    evidence = _validate_release_bindings(inputs)
    copper_layer_count = len(inputs.copper_layers)
    drill = read_full_stack_plated_drill(inputs.plated_drill.path, copper_layer_count)
    if drill.source_sha256 != inputs.plated_drill.sha256:
        raise IncompleteGerberEvidence("Current PTH file differs from its release binding")
    partial_drills = tuple(
        read_plated_drill(item.path, copper_layer_count) for item in inputs.partial_plated_drills
    )
    if any(
        parsed.source_sha256 != artifact.sha256
        for parsed, artifact in zip(
            partial_drills,
            inputs.partial_plated_drills,
            strict=True,
        )
    ):
        raise IncompleteGerberEvidence(
            "Current partial-stack drill differs from its release binding"
        )
    missing_functions = expected_partial_drill_file_functions(inputs.authorization) - {
        item.file_function for item in partial_drills
    }
    if missing_functions:
        raise IncompleteGerberEvidence(
            "Partial-stack Excellon files do not cover every native via transition"
        )
    drill_evidence = (drill, *partial_drills)
    contacts = read_ipc356_contacts(inputs.ipc_d356.path)
    if contacts.source_sha256 != inputs.ipc_d356.sha256:
        raise IncompleteGerberEvidence("Current IPC-D-356 file differs from its release binding")
    source_evidence = tuple(
        dict.fromkeys(
            (*evidence, *(item.source_sha256 for item in drill_evidence), contacts.source_sha256)
        )
    )
    graph = build_copper_connectivity_graph(inputs.copper_layers)
    connect_source_native_pads(graph, drill_evidence, inputs.authorization)
    connect_source_native_vias(graph, drill_evidence, inputs.authorization)

    contact_findings, net_parts = add_contact_findings_and_connections(
        graph, contacts.contacts, drill_evidence, inputs.authorization, source_evidence
    )
    cross_net_findings, authorized_feature_links = _cross_net_findings(inputs, source_evidence)
    return_domain_findings = evaluate_exported_return_domains(
        inputs.authorization,
        contacts.contacts,
        graph,
        authorized_feature_links,
        source_evidence,
    )
    pin_relationship_findings = evaluate_exported_pin_relationships(
        inputs.authorization,
        contacts.contacts,
        source_evidence,
        unconnected_pads=contacts.unconnected_pads,
        return_domains_active=return_domains_active,
    )
    findings = [
        *cross_net_findings,
        *contact_findings,
        *via_short_findings(
            graph, contacts.contacts, drill_evidence, inputs.authorization, source_evidence
        ),
        *open_contact_net_findings(graph, contacts.contacts, net_parts, source_evidence),
        *uncontacted_copper_findings(graph, contacts.contacts, net_parts, source_evidence),
        *return_domain_findings,
        *pin_relationship_findings,
    ]
    findings.extend(
        no_d356_contact_copper_findings(
            graph,
            contacts.contacts,
            contact_findings,
            source_evidence,
        )
    )
    unique_findings = tuple(
        sorted(
            set(findings),
            key=lambda item: (
                item.code,
                tuple(net.casefold() for net in item.nets),
                tuple(layer.casefold() for layer in item.layers),
                tuple(contact.casefold() for contact in item.contacts),
                item.summary,
            ),
        )
    )
    return PcbGerberX2TopologyResult(
        source_commit=inputs.source_commit,
        project_configuration_identity=inputs.project_configuration_identity,
        kicad_version=inputs.authorization.kicad_version,
        image=inputs.authorization.image,
        gerbonara_version=GERBONARA_VERSION,
        geometry_version=SHAPELY_VERSION,
        source_sha256s=source_evidence,
        findings=unique_findings,
    )
