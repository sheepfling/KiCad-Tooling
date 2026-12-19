"""Source-bound schematic connectivity snapshots and review deltas."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

from pydantic import Field, model_validator

from .design_lint_component_identity_models import NativeComponentIdentity
from .model_primitives import (
    Digest,
    Identifier,
    NetName,
    NonEmptyText,
    Reference,
    RepositoryPath,
    StrictModel,
)


class NetlistPinConnectivityState(StrictModel):
    """One pin's native net assignment and the other pins on that net."""

    net: NetName | None = None
    peers: tuple[Reference, ...] = ()
    explicitly_open: bool = Field(default=False, exclude_if=lambda value: not value)

    @model_validator(mode="after")
    def peers_are_canonical(self) -> NetlistPinConnectivityState:
        if self.explicitly_open and self.net is not None:
            raise ValueError("An explicitly open pin cannot have a net assignment")
        if self.net is None and self.peers:
            raise ValueError("An unassigned pin cannot have connected peers")
        if tuple(sorted(set(self.peers))) != self.peers:
            raise ValueError("Pin peers must be unique and sorted")
        return self


class NativePinMetadata(StrictModel):
    """Native symbol role labels retained for source-bound review comparisons."""

    function: NonEmptyText | None = None
    electrical_type: NonEmptyText | None = None


class DesignLintConnectivitySnapshot(StrictModel):
    """Native, project-bound pin assignments and roles suitable for later comparison."""

    schema_version: Literal["1", "2", "3", "4"] = "4"
    project_id: Identifier
    source_hashes: Mapping[RepositoryPath, Digest]
    netlist_sha256: Digest
    kicad_version: NonEmptyText
    toolchain_image: NonEmptyText
    coverage: Literal["COMPLETE", "PARTIAL"]
    pin_states: Mapping[Reference, NetlistPinConnectivityState] = Field(default_factory=dict)
    pin_metadata: Mapping[Reference, NativePinMetadata] = Field(default_factory=dict)
    pin_metadata_coverage: Literal["COMPLETE", "PARTIAL", "UNAVAILABLE"] = "UNAVAILABLE"
    component_identities: Mapping[Reference, NativeComponentIdentity] | None = None
    issue: NonEmptyText | None = None

    @model_validator(mode="after")
    def snapshot_is_source_bound_and_consistent(self) -> DesignLintConnectivitySnapshot:
        if not self.source_hashes:
            raise ValueError("A connectivity snapshot needs source hashes")
        if len({pin.casefold() for pin in self.pin_states}) != len(self.pin_states):
            raise ValueError("Connectivity pin identities must be unique ignoring case")
        if len({pin.casefold() for pin in self.pin_metadata}) != len(self.pin_metadata):
            raise ValueError("Pin metadata identities must be unique ignoring case")
        if self.coverage == "COMPLETE" and not self.pin_states:
            raise ValueError("A complete connectivity snapshot must inventory at least one pin")
        if self.coverage == "COMPLETE" and self.issue is not None:
            raise ValueError("A complete connectivity snapshot cannot have an issue")
        if (
            self.schema_version == "4"
            and self.coverage == "COMPLETE"
            and any(
                state.net is None and not state.explicitly_open
                for state in self.pin_states.values()
            )
        ):
            raise ValueError("Complete connectivity requires assigned or explicitly open pins")
        if self.coverage == "PARTIAL" and self.issue is None:
            raise ValueError("A partial connectivity snapshot must explain its evidence gap")
        for pin, state in self.pin_states.items():
            if pin in state.peers:
                raise ValueError("A pin cannot be its own connectivity peer")
            for peer in state.peers:
                peer_state = self.pin_states.get(peer)
                if peer_state is None or pin not in peer_state.peers or peer_state.net != state.net:
                    raise ValueError("Pin peer evidence must be symmetric on the same native net")
        if self.coverage == "COMPLETE":
            members: dict[str, set[str]] = {}
            for pin, state in self.pin_states.items():
                if state.net is not None:
                    members.setdefault(state.net, set()).add(pin)
            for pin, state in self.pin_states.items():
                if state.net is not None and set(state.peers) != members[state.net] - {pin}:
                    raise ValueError(
                        "Complete pin peer evidence must include every native net member"
                    )
        if set(self.pin_metadata) - set(self.pin_states):
            raise ValueError("Pin metadata must belong to an inventoried connectivity pin")
        if self.pin_metadata_coverage == "UNAVAILABLE" and self.pin_metadata:
            raise ValueError("Unavailable pin metadata coverage cannot contain pin metadata")
        if self.pin_metadata_coverage == "COMPLETE":
            if set(self.pin_metadata) != set(self.pin_states):
                raise ValueError("Complete pin metadata must cover every inventoried pin")
            if any(item.electrical_type is None for item in self.pin_metadata.values()):
                raise ValueError("Complete pin metadata needs an electrical type for every pin")
        return self


class DesignLintConnectivityChange(StrictModel):
    """A pin added, removed, or assigned to different native connectivity."""

    pin: Reference
    kind: Literal["PIN_ADDED", "PIN_REMOVED", "ASSIGNMENT_CHANGED"]
    baseline: NetlistPinConnectivityState | None = None
    current: NetlistPinConnectivityState | None = None

    @model_validator(mode="after")
    def changed_sides_match_kind(self) -> DesignLintConnectivityChange:
        if self.kind == "PIN_ADDED" and (self.baseline is not None or self.current is None):
            raise ValueError("An added pin must have only current connectivity evidence")
        if self.kind == "PIN_REMOVED" and (self.baseline is None or self.current is not None):
            raise ValueError("A removed pin must have only baseline connectivity evidence")
        if self.kind == "ASSIGNMENT_CHANGED" and (
            self.baseline is None or self.current is None or self.baseline == self.current
        ):
            raise ValueError("A connectivity change needs different states on both sides")
        return self


class DesignLintPinMetadataChange(StrictModel):
    """Changed native function or electrical type for a pin present on both sides."""

    pin: Reference
    fields_changed: tuple[Literal["function", "electrical_type"], ...]
    baseline: NativePinMetadata
    current: NativePinMetadata

    @model_validator(mode="after")
    def metadata_change_is_exact(self) -> DesignLintPinMetadataChange:
        if (
            not self.fields_changed
            or tuple(dict.fromkeys(self.fields_changed)) != self.fields_changed
        ):
            raise ValueError("Pin metadata changes need unique changed fields")
        expected = tuple(
            name
            for name in ("function", "electrical_type")
            if getattr(self.baseline, name) != getattr(self.current, name)
        )
        witnessed = tuple(
            name
            for name in expected
            if getattr(self.baseline, name) is not None and getattr(self.current, name) is not None
        )
        if tuple(
            name for name in expected if name in self.fields_changed
        ) != self.fields_changed or not set(witnessed) <= set(self.fields_changed):
            raise ValueError(
                "Changed fields must match the retained pin metadata in canonical order"
            )
        return self
