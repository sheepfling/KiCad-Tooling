"""Project numeric connector peer-open evidence into report candidates."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal, Protocol

from .design_lint_types import CandidateEvidenceProjection
from .model_primitives import Reference

_RULE_ID = "connector.generic_peer_pin_open_outlier"


class _PinMetadataView(Protocol):
    @property
    def function(self) -> str: ...

    @property
    def electrical_type(self) -> str: ...


class _AnchorView(Protocol):
    @property
    def display(self) -> str: ...


class _NoConnectMarkerView(Protocol):
    @property
    def pin(self) -> str: ...

    @property
    def marker_uuid(self) -> str: ...

    @property
    def source_path(self) -> str: ...

    @property
    def sheet_instance_path(self) -> str: ...

    @property
    def source_sha256(self) -> str: ...

    @property
    def point_mm(self) -> tuple[float, float]: ...


class _NumericPeerOpenSourceView(Protocol):
    """Shared source view for live candidates and retained report rows."""

    @property
    def symbol(self) -> str: ...

    @property
    def pin_number(self) -> str: ...

    @property
    def assignments(self) -> Mapping[str, tuple[str, ...]]: ...

    @property
    def pin_metadata(self) -> Mapping[Reference, _PinMetadataView]: ...

    @property
    def shared_anchors(self) -> tuple[_AnchorView, ...]: ...

    @property
    def peer_assignment_group(self) -> str | None: ...

    @property
    def peer_assignment_basis(self) -> tuple[str, ...]: ...

    @property
    def peer_identity_basis(self) -> Literal["exact_symbol", "part_id"]: ...

    @property
    def peer_identity(self) -> str: ...

    @property
    def peer_symbols(self) -> tuple[str, ...]: ...

    @property
    def schematic_no_connect_markers(self) -> tuple[_NoConnectMarkerView, ...]: ...


def project_connector_numeric_peer_open_evidence(
    source: _NumericPeerOpenSourceView,
) -> CandidateEvidenceProjection:
    """Project numeric peer-open evidence into stable report fields."""
    evidence = dict(source.assignments)
    open_pins = tuple(pin for pin, nets in source.assignments.items() if not nets)
    assigned_net = next(nets[0] for nets in source.assignments.values() if nets)
    metadata_by_pin = {pin.casefold(): value for pin, value in source.pin_metadata.items()}
    evidence.update(
        {
            "symbol": (source.symbol,),
            "peer_identity_basis": (source.peer_identity_basis,),
            "pin_number": (source.pin_number,),
            "open_outlier_pins": open_pins,
            "assigned_peer_pins": tuple(pin for pin, nets in source.assignments.items() if nets),
            "assigned_net": (assigned_net,),
            "native_pin_functions": tuple(
                f"{pin}={metadata_by_pin[pin.casefold()].function}" for pin in source.assignments
            ),
            "native_pin_electrical_types": tuple(
                f"{pin}={metadata_by_pin[pin.casefold()].electrical_type}"
                for pin in source.assignments
            ),
            "shared_anchor_contacts": tuple(anchor.display for anchor in source.shared_anchors),
        }
    )
    if source.peer_identity_basis == "part_id":
        evidence["peer_identity"] = (source.peer_identity,)
        evidence["peer_symbols"] = source.peer_symbols
    if source.peer_assignment_group is not None:
        evidence["peer_assignment_group"] = (source.peer_assignment_group,)
        evidence["peer_assignment_basis"] = source.peer_assignment_basis
    if source.schematic_no_connect_markers:
        evidence["schematic_no_connect_markers"] = tuple(
            f"{item.pin}: KiCad no_connect marker {item.marker_uuid} at "
            f"({item.point_mm[0]:.3f}, {item.point_mm[1]:.3f}) mm in "
            f"{item.source_path} [sheet instance {item.sheet_instance_path}; "
            f"SHA-256 {item.source_sha256}]; review only"
            for item in source.schematic_no_connect_markers
        )
    return CandidateEvidenceProjection(rule_id=_RULE_ID, evidence=evidence)


def connector_numeric_peer_open_outlier_subject(source: _NumericPeerOpenSourceView) -> str:
    """Render the stable subject for live candidates and serialized report rows."""
    open_references = tuple(
        pin.rpartition(".")[0] for pin, nets in source.assignments.items() if not nets
    )
    peer_description = (
        f"PART_ID {source.peer_identity} aliases"
        if source.peer_identity_basis == "part_id"
        else "exact-symbol peers"
    )
    return (
        f"{peer_description} pin {source.pin_number}: generic contact is open on "
        f"{', '.join(open_references)}"
    )


def connector_numeric_peer_open_outlier_message(source: _NumericPeerOpenSourceView) -> str:
    """Render the bounded review guidance for one numeric connector open outlier."""
    assigned_net = next(nets[0] for nets in source.assignments.values() if nets)
    peer_description = (
        f"PART_ID {source.peer_identity} aliases"
        if source.peer_identity_basis == "part_id"
        else "exact-symbol peers"
    )
    return (
        "This numeric-only connector contact is unassigned on one or more fitted "
        f"{peer_description} while assigned peers use {assigned_net}. Another contact "
        "supplies a shared schematic-net anchor. Review the approved pinout for an "
        "intentional open, per-port isolation, or a missing connection; these similarity "
        "and assignment clues do not establish that this contact must connect."
        + (
            " The comparison is scoped by a source-reviewed peer-assignment group."
            if source.peer_assignment_group is not None
            else ""
        )
    )
