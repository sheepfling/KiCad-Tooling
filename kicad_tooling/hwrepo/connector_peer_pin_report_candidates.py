"""Capture and rebuild generic connector all-open report candidates."""

from __future__ import annotations

from typing import cast

from .connector_footprint_passive_return_divergence import (
    RULE_ID as PASSIVE_RETURN_DIVERGENCE_RULE_ID,
)
from .connector_footprint_passive_return_divergence import (
    footprint_passive_return_divergence_message,
)
from .connector_numeric_peer_open_evidence import ConnectorNumericPeerOpenCandidate
from .connector_numeric_peer_open_report_projection import (
    connector_numeric_peer_open_outlier_message,
    connector_numeric_peer_open_outlier_subject,
    project_connector_numeric_peer_open_evidence,
)
from .connector_peer_candidate_evidence import (
    ConnectorPeerPinAssignmentCandidate,
    RepeatedConnectorPinCandidate,
    connector_group_message,
    connector_peer_pin_assignment_outlier_message,
    connector_peer_pin_assignment_outlier_subject,
    project_connector_peer_pin_assignment_evidence,
    project_repeated_connector_pin_report_source,
    repeated_connector_pin_report_source_from_scan,
)
from .connector_peer_pin_assignment_outlier_source_models import (
    ConnectorPeerPinAssignmentEvidenceRow,
    ConnectorPeerPinAssignmentOutlierCandidateSource,
)
from .connector_peer_pin_generic_all_open_source_models import (
    ConnectorGenericPeerAllOpenCandidateSource,
    ConnectorGenericPeerOpenPinSource,
    ConnectorGenericPeerSharedAnchorSource,
)
from .connector_peer_pin_models import ConnectorRepeatedPinCandidateSource
from .connector_peer_pin_numeric_open_source_models import (
    ConnectorNumericPeerOpenAnchorSource,
    ConnectorNumericPeerOpenCandidateSource,
    ConnectorNumericPeerOpenNoConnectMarkerSource,
    ConnectorNumericPeerOpenPinSource,
)
from .connector_peer_pin_passive_return_source_models import (
    ConnectorFootprintPassiveReturnCandidateSource,
    ConnectorFootprintPassiveReturnPeerSource,
)
from .connector_peer_pin_report_source_primitives import ConnectorGenericPeerPinElectricalType
from .connector_peer_pin_scan import ConnectorPeerPinAssignmentOutlier
from .design_lint_connector_all_open_candidate_evidence import (
    ConnectorAllOpenPeerPinCandidate,
    connector_all_open_peer_pin_message,
    connector_all_open_peer_pin_subject,
    project_connector_all_open_peer_pin_evidence,
)
from .design_lint_connector_footprint_named_divergence_evidence import (
    ConnectorFootprintNamedDivergenceCandidate,
)
from .design_lint_types import Candidate
from .netlist_pin_assignments import netlist_observed_pin_numbers_by_reference


def connector_repeated_pin_report_source(
    candidate: RepeatedConnectorPinCandidate,
) -> ConnectorRepeatedPinCandidateSource:
    """Retain the source facts behind one live repeated-function candidate."""
    if candidate.rule_id != "connector.repeated_pin_function":
        raise ValueError("Repeated connector report rows need the repeated-function rule")
    return repeated_connector_pin_report_source_from_scan(candidate.source_evidence)


def connector_repeated_pin_report_candidate(
    source: ConnectorRepeatedPinCandidateSource,
) -> Candidate:
    """Rebuild a repeated-function candidate from report-retained source rows."""
    projection = project_repeated_connector_pin_report_source(source)
    return Candidate(
        rule_id=projection.rule_id,
        subject=f"{source.group.symbol}: {source.group.function}",
        message=connector_group_message(source.group),
        evidence=projection.evidence,
    )


def connector_generic_peer_pin_all_open_report_source(
    candidate: ConnectorAllOpenPeerPinCandidate,
) -> ConnectorGenericPeerAllOpenCandidateSource:
    """Retain the exact connector source rows used by one live all-open candidate."""
    source = candidate.source_evidence
    observed = source.observed
    components = {key.casefold(): value for key, value in observed.components.items()}
    symbols = {key.casefold(): value for key, value in observed.component_symbols.items()}
    inventories = {key.casefold(): value for key, value in observed.component_pin_numbers.items()}
    observed_pin_numbers = netlist_observed_pin_numbers_by_reference(observed)
    dnp_references = {reference.casefold() for reference in observed.dnp_components}
    open_pin_sources: list[ConnectorGenericPeerOpenPinSource] = []
    for pin in source.open_pins:
        reference = pin.pin.rpartition(".")[0]
        reference_key = reference.casefold()
        component = components.get(reference_key)
        symbol = symbols.get(reference_key)
        inventory = inventories.get(reference_key)
        if component is None or symbol is None or inventory is None:
            raise ValueError("All-open report sources require current component identity rows")
        open_pin_sources.append(
            ConnectorGenericPeerOpenPinSource(
                pin=pin.pin,
                assignments=pin.assignments,
                pin_function=pin.pin_function,
                pin_electrical_type=pin.pin_electrical_type,
                symbol=symbol,
                part_id=component.part_id,
                value=component.value,
                footprint=component.footprint,
                inventory_pin_numbers=inventory,
                observed_pin_numbers=tuple(
                    sorted(
                        observed_pin_numbers.get(reference_key, frozenset()),
                        key=lambda item: (item.casefold(), item),
                    )
                ),
                is_dnp=reference_key in dnp_references,
                reviewed_role=pin.reviewed_role,
            )
        )
    return ConnectorGenericPeerAllOpenCandidateSource(
        identity_basis=source.identity_basis,
        identity=source.identity,
        pin_number=source.pin_number,
        pin_electrical_type=source.pin_electrical_type,
        open_pins=tuple(open_pin_sources),
        shared_anchors=tuple(
            ConnectorGenericPeerSharedAnchorSource(pins=item.pins, net=item.net)
            for item in source.shared_anchors
        ),
        peer_symbols=source.peer_symbols,
        peer_assignment_group=source.peer_assignment_group,
        peer_assignment_basis=source.peer_assignment_basis,
    )


def connector_generic_peer_pin_all_open_report_candidate(
    source: ConnectorGenericPeerAllOpenCandidateSource,
) -> Candidate:
    """Rebuild the stable candidate projection from report-retained source rows."""
    projection = project_connector_all_open_peer_pin_evidence(source)
    return Candidate(
        rule_id=projection.rule_id,
        subject=connector_all_open_peer_pin_subject(source),
        message=connector_all_open_peer_pin_message(source),
        evidence=projection.evidence,
    )


def connector_peer_pin_assignment_outlier_report_source(
    candidate: ConnectorPeerPinAssignmentCandidate,
) -> ConnectorPeerPinAssignmentOutlierCandidateSource:
    """Retain the typed observations behind one generic connector outlier."""
    source = candidate.source_evidence
    if candidate.rule_id != "connector.peer_pin_assignment_outlier" or not isinstance(
        source, ConnectorPeerPinAssignmentOutlier
    ):
        raise ValueError("Connector outlier report rows require typed outlier source evidence")
    return ConnectorPeerPinAssignmentOutlierCandidateSource(
        symbol=source.symbol,
        pin_number=source.pin_number,
        assignments=tuple(
            ConnectorPeerPinAssignmentEvidenceRow(pin=pin, assignments=tuple(nets))
            for pin, nets in sorted(
                source.assignments.items(), key=lambda item: (item[0].casefold(), item[0])
            )
        ),
        outlier_pins=tuple(sorted(source.outlier_pins, key=lambda item: (item.casefold(), item))),
        peer_assignment_group=source.peer_assignment_group,
        peer_assignment_basis=source.peer_assignment_basis,
        peer_identity_basis=source.peer_identity_basis,
        peer_identity=source.peer_identity,
        peer_symbols=tuple(
            sorted(set(source.peer_symbols), key=lambda item: (item.casefold(), item))
        ),
        common_anchor_pin_numbers=tuple(
            sorted(set(source.common_anchor_pin_numbers), key=lambda item: (item.casefold(), item))
        ),
    )


def connector_peer_pin_assignment_outlier_report_candidate(
    source: ConnectorPeerPinAssignmentOutlierCandidateSource,
) -> Candidate:
    """Rebuild the stable outlier candidate from report-retained source rows."""
    source_evidence = ConnectorPeerPinAssignmentOutlier(
        symbol=source.symbol,
        pin_number=source.pin_number,
        assignments={item.pin: item.assignments for item in source.assignments},
        outlier_pins=source.outlier_pins,
        peer_assignment_group=source.peer_assignment_group,
        peer_assignment_basis=source.peer_assignment_basis,
        peer_identity_basis=source.peer_identity_basis,
        peer_identity=source.peer_identity,
        peer_symbols=source.peer_symbols,
        common_anchor_pin_numbers=source.common_anchor_pin_numbers,
    )
    projection = project_connector_peer_pin_assignment_evidence(source_evidence)
    return Candidate(
        rule_id=projection.rule_id,
        subject=connector_peer_pin_assignment_outlier_subject(source_evidence),
        message=connector_peer_pin_assignment_outlier_message(source_evidence),
        evidence=projection.evidence,
    )


def connector_numeric_peer_open_report_source(
    candidate: ConnectorNumericPeerOpenCandidate,
) -> ConnectorNumericPeerOpenCandidateSource:
    """Retain the native identity and assignment rows for one numeric open finding."""
    source = candidate.source_evidence
    observed = source.observed
    components = {key.casefold(): value for key, value in observed.components.items()}
    symbols = {key.casefold(): value for key, value in observed.component_symbols.items()}
    rows: list[ConnectorNumericPeerOpenPinSource] = []
    for pin, assignments in source.assignments.items():
        reference = pin.rpartition(".")[0]
        reference_key = reference.casefold()
        component = components.get(reference_key)
        component_symbol = symbols.get(reference_key)
        metadata = source.pin_metadata.get(pin)
        if component is None or component_symbol is None or metadata is None:
            raise ValueError("Numeric peer-open report sources require native identity rows")
        rows.append(
            ConnectorNumericPeerOpenPinSource(
                pin=pin,
                assignments=assignments,
                function=metadata.function,
                electrical_type=cast(
                    ConnectorGenericPeerPinElectricalType,
                    metadata.electrical_type,
                ),
                component_symbol=component_symbol,
                part_id=component.part_id,
                component_value=component.value,
                footprint=component.footprint,
            )
        )
    return ConnectorNumericPeerOpenCandidateSource(
        symbol=source.symbol,
        pin_number=source.pin_number,
        electrical_type=cast(ConnectorGenericPeerPinElectricalType, source.electrical_type),
        assignment_rows=tuple(rows),
        shared_anchors=tuple(
            ConnectorNumericPeerOpenAnchorSource(
                pin_number=item.pin_number,
                pins=item.pins,
                net=item.net,
            )
            for item in source.shared_anchors
        ),
        peer_assignment_group=source.peer_assignment_group,
        peer_assignment_basis=source.peer_assignment_basis,
        peer_identity_basis=source.peer_identity_basis,
        peer_identity=source.peer_identity,
        peer_symbols=source.peer_symbols,
        schematic_no_connect_markers=tuple(
            ConnectorNumericPeerOpenNoConnectMarkerSource(
                pin=item.pin,
                marker_uuid=item.marker_uuid,
                source_path=item.source_path,
                source_sha256=item.source_sha256,
                sheet_instance_path=item.sheet_instance_path,
                point_mm=item.point_mm,
            )
            for item in source.schematic_no_connect_markers
        ),
    )


def connector_numeric_peer_open_report_candidate(
    source: ConnectorNumericPeerOpenCandidateSource,
) -> Candidate:
    """Rebuild the stable numeric open projection from retained source rows."""
    projection = project_connector_numeric_peer_open_evidence(source)
    return Candidate(
        rule_id=projection.rule_id,
        subject=connector_numeric_peer_open_outlier_subject(source),
        message=connector_numeric_peer_open_outlier_message(source),
        evidence=projection.evidence,
    )


def connector_footprint_passive_return_report_source(
    candidate: ConnectorFootprintNamedDivergenceCandidate,
) -> ConnectorFootprintPassiveReturnCandidateSource:
    """Retain the native peer identities and assignments behind a return split."""
    if candidate.rule_id != PASSIVE_RETURN_DIVERGENCE_RULE_ID:
        raise ValueError("Passive-return report rows need the passive-return divergence rule")
    divergence = candidate.source_evidence.divergence
    observed = divergence.source.observed
    components = {key.casefold(): value for key, value in observed.components.items()}
    symbols = {key.casefold(): value for key, value in observed.component_symbols.items()}
    inventories = {key.casefold(): value for key, value in observed.component_pin_numbers.items()}
    functions = {key.casefold(): value for key, value in observed.pin_functions.items()}
    electrical_types = {
        key.casefold(): value for key, value in observed.pin_electrical_types.items()
    }
    dnp_references = {reference.casefold() for reference in observed.dnp_components}
    peer_sources: list[ConnectorFootprintPassiveReturnPeerSource] = []
    for pin, assignments in sorted(
        divergence.assignments.items(), key=lambda item: (item[0].casefold(), item[0])
    ):
        reference = pin.rpartition(".")[0]
        reference_key = reference.casefold()
        component = components.get(reference_key)
        symbol = symbols.get(reference_key)
        inventory = inventories.get(reference_key)
        pin_function = functions.get(pin.casefold())
        electrical_type = electrical_types.get(pin.casefold())
        if (
            component is None
            or symbol is None
            or inventory is None
            or pin_function is None
            or electrical_type is None
            or len(assignments) != 1
        ):
            raise ValueError("Passive-return report rows need complete current peer metadata")
        peer_sources.append(
            ConnectorFootprintPassiveReturnPeerSource(
                pin=pin,
                symbol=symbol,
                part_id=component.part_id,
                value=component.value,
                footprint=component.footprint,
                pin_function=pin_function,
                pin_electrical_type=electrical_type,
                assigned_net=assignments[0],
                inventory_pin_numbers=inventory,
                is_dnp=reference_key in dnp_references,
            )
        )
    return ConnectorFootprintPassiveReturnCandidateSource(
        value=divergence.value,
        footprint=divergence.footprint,
        pin_number=divergence.pin_number,
        pin_function=divergence.pin_function,
        pin_electrical_type=divergence.pin_electrical_type,
        peer_assignments=tuple(peer_sources),
        common_anchor_pin_numbers=divergence.common_anchor_pin_numbers,
        peer_assignment_group=divergence.peer_assignment_group,
        peer_assignment_basis=divergence.peer_assignment_basis,
    )


def connector_footprint_passive_return_report_candidate(
    source: ConnectorFootprintPassiveReturnCandidateSource,
) -> Candidate:
    """Rebuild a return split finding from its source-bound typed peer rows."""
    evidence: dict[str, tuple[str, ...]] = {
        "value": (source.value,),
        "footprint": (source.footprint,),
        "pin_number": (source.pin_number,),
        "pin_function": (source.pin_function,),
        "pin_electrical_type": (source.pin_electrical_type.strip().casefold(),),
        "assignments": tuple(f"{peer.pin}={peer.assigned_net}" for peer in source.peer_assignments),
        "symbols": tuple(
            sorted(
                {peer.symbol for peer in source.peer_assignments},
                key=lambda item: (item.casefold(), item),
            )
        ),
        "common_anchor_pin_numbers": source.common_anchor_pin_numbers,
    }
    if source.peer_assignment_group is not None:
        evidence["peer_assignment_group"] = (source.peer_assignment_group,)
        evidence["peer_assignment_basis"] = source.peer_assignment_basis
    return Candidate(
        rule_id=PASSIVE_RETURN_DIVERGENCE_RULE_ID,
        subject=(
            f"{source.value} [{source.footprint}] pin {source.pin_number} ({source.pin_function})"
        ),
        message=footprint_passive_return_divergence_message(source.peer_assignment_group),
        evidence=evidence,
    )
