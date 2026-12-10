"""Bind exact schematic no-connect markers to connector peer-open findings."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace

from .connector_numeric_peer_open_evidence import (
    ConnectorNumericPeerNoConnectMarkerEvidence,
    ConnectorNumericPeerOpenCandidate,
)
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .schematic_geometry_models import SchematicGeometryCoverage
from .schematic_geometry_no_connect_types import SchematicNoConnectMarker
from .schematic_geometry_types import SchematicGeometryScan

_FOOTPRINT_PASSIVE_RULE_ID: DesignLintRuleId = "connector.footprint_only_unconnected_passive_pin"


def source_bound_schematic_no_connect_markers(
    scan: SchematicGeometryScan | None,
    coverage: SchematicGeometryCoverage,
) -> tuple[SchematicNoConnectMarker, ...]:
    """Return markers only when resolved coverage matches the current scan bindings."""
    if scan is None or coverage.status not in {"COMPLETE", "PARTIAL", "UNSUPPORTED"}:
        return ()
    if (
        coverage.source_path != scan.source_path
        or coverage.source_sha256 != scan.source_sha256
        or coverage.source_tree_sha256 != scan.source_tree_sha256
        or coverage.kicad_version != scan.kicad_version
        or coverage.netlist_sha256 is None
    ):
        return ()
    scan_bindings = tuple(
        sorted(
            (
                item.source_path,
                item.source_sha256,
                item.sheet_instance_path,
                item.sheet_path,
            )
            for item in scan.source_bindings
        )
    )
    coverage_bindings = tuple(
        sorted(
            (
                item.source_path,
                item.source_sha256,
                item.sheet_instance_path,
                item.sheet_path,
            )
            for item in coverage.source_bindings
        )
    )
    if not scan_bindings or scan_bindings != coverage_bindings:
        return ()
    bound_instances = {
        (source_path, source_sha256, sheet_instance_path)
        for source_path, source_sha256, sheet_instance_path, _sheet_path in scan_bindings
    }
    if any(
        (item.source_path, item.source_sha256, item.sheet_instance_path) not in bound_instances
        for item in scan.no_connect_markers
    ):
        return ()
    return scan.no_connect_markers


def bind_schematic_no_connect_markers_to_peer_findings(
    candidates: Sequence[Candidate],
    markers: Iterable[SchematicNoConnectMarker],
) -> tuple[Candidate, ...]:
    """Keep the peer API while routing through the connector finding binder."""
    return bind_schematic_no_connect_markers_to_connector_findings(candidates, markers)


def bind_schematic_no_connect_markers_to_connector_findings(
    candidates: Sequence[Candidate],
    markers: Iterable[SchematicNoConnectMarker],
) -> tuple[Candidate, ...]:
    """Attach unique source-bound markers as review context; never suppress findings."""
    markers_by_pin: dict[str, list[SchematicNoConnectMarker]] = {}
    for marker in markers:
        if len(marker.matched_pins) != 1:
            continue
        pin = marker.matched_pins[0].pin
        markers_by_pin.setdefault(pin.casefold(), []).append(marker)

    for items in markers_by_pin.values():
        items.sort(key=_marker_sort_key)

    enriched: list[Candidate] = []
    for candidate in candidates:
        if not isinstance(candidate, ConnectorNumericPeerOpenCandidate):
            enriched.append(_bind_markers_to_footprint_passive_candidate(candidate, markers_by_pin))
            continue
        open_pin_keys = {
            pin.casefold()
            for pin, assignments in candidate.source_evidence.assignments.items()
            if not assignments
        }
        matched = tuple(
            sorted(
                (item for pin_key in open_pin_keys for item in markers_by_pin.get(pin_key, ())),
                key=_marker_sort_key,
            )
        )
        if not matched:
            enriched.append(candidate)
            continue
        source = replace(
            candidate.source_evidence,
            schematic_no_connect_markers=tuple(
                ConnectorNumericPeerNoConnectMarkerEvidence(
                    pin=marker.matched_pins[0].pin,
                    marker_uuid=marker.marker_uuid,
                    source_path=marker.source_path,
                    source_sha256=marker.source_sha256,
                    sheet_instance_path=marker.sheet_instance_path,
                    point_mm=marker.point_mm,
                )
                for marker in matched
            ),
        )
        enriched.append(
            ConnectorNumericPeerOpenCandidate.from_source_evidence(
                source,
                subject=candidate.subject,
                message=candidate.message,
            )
        )
    return tuple(enriched)


def _bind_markers_to_footprint_passive_candidate(
    candidate: Candidate,
    markers_by_pin: Mapping[str, Sequence[SchematicNoConnectMarker]],
) -> Candidate:
    if candidate.rule_id != _FOOTPRINT_PASSIVE_RULE_ID:
        return candidate
    open_pins = tuple(
        pin for pin, assignments in candidate.evidence.items() if "." in pin and not assignments
    )
    if len(open_pins) != 1:
        return candidate
    pin = open_pins[0]
    matched = tuple(markers_by_pin.get(pin.casefold(), ()))
    if not matched:
        return candidate
    evidence = dict(candidate.evidence)
    evidence["schematic_no_connect_markers"] = tuple(
        f"{pin}: {marker.display}; review only" for marker in matched
    )
    message = (
        f"{candidate.message} The source-bound schematic also places an explicit no-connect "
        "marker on this exact pin; review that intent against the approved pinout and any "
        "project-authored connection requirements."
    )
    return Candidate(
        rule_id=candidate.rule_id,
        subject=candidate.subject,
        message=message,
        evidence=evidence,
    )


def _marker_sort_key(
    marker: SchematicNoConnectMarker,
) -> tuple[str, str, str, str, str, str]:
    pin = marker.matched_pins[0].pin
    return (
        pin.casefold(),
        pin,
        marker.source_path,
        marker.sheet_instance_path,
        marker.marker_uuid,
        marker.source_sha256,
    )
