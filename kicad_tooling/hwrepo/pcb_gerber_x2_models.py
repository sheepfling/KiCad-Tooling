"""Typed source identities for Gerber X2 checks."""

from __future__ import annotations

from pydantic import model_validator

from .model_primitives import (
    Digest,
    GitCommit,
    Identifier,
    NetName,
    NonEmptyText,
    Reference,
    StrictModel,
)
from .pcb_connectivity_observations import PcbPadConnectivityObservation, PcbViaObservation
from .pcb_return_path_models import PcbReturnDomainRequirement
from .pin_connectivity_models import PinRelationshipRule
from .project_configuration_identity_models import ProjectConfigurationIdentity


class PcbGerberX2NetTieAuthorization(StrictModel):
    """Source-bound native pad/via and exact tie-pad evidence for Gerber X2 checks."""

    project_id: Identifier
    toolchain_id: Identifier
    source_commit: GitCommit
    project_configuration_identity: ProjectConfigurationIdentity
    requirements_sha256: Digest
    board_sha256: Digest
    native_snapshot_sha256: Digest
    native_command_sha256: Digest
    probe_sha256: Digest
    kicad_version: NonEmptyText
    image: NonEmptyText
    copper_layers: tuple[NonEmptyText, ...]
    native_vias: tuple[PcbViaObservation, ...] = ()
    native_pads: tuple[PcbPadConnectivityObservation, ...] = ()
    authorized_pad_pairs: tuple[tuple[Reference, Reference], ...] = ()
    authorized_pad_nets: tuple[tuple[Reference, NetName], ...] = ()
    unmatched_bond_references: tuple[Reference, ...] = ()
    return_domains: tuple[PcbReturnDomainRequirement, ...] = ()
    pin_relationships: tuple[PinRelationshipRule, ...] = ()

    @model_validator(mode="after")
    def exact_unique_authorized_pairs(self) -> PcbGerberX2NetTieAuthorization:
        if (
            self.project_configuration_identity.project_id != self.project_id
            or self.project_configuration_identity.toolchain_id != self.toolchain_id
        ):
            raise ValueError("Gerber tie authorization configuration identity differs")
        if len(self.copper_layers) < 2 or len(
            {layer.casefold() for layer in self.copper_layers}
        ) != len(self.copper_layers):
            raise ValueError("Gerber tie authorization requires a unique copper layer stack")
        if (
            self.copper_layers[0].casefold() != "f.cu"
            or self.copper_layers[-1].casefold() != "b.cu"
        ):
            raise ValueError("Gerber tie authorization requires front and back copper layers")
        layer_names = {layer.casefold() for layer in self.copper_layers}
        via_ids = tuple(item.id for item in self.native_vias)
        if len(set(via_ids)) != len(via_ids):
            raise ValueError("Native Gerber via span identities must be unique")
        pad_ids = tuple(item.pad.casefold() for item in self.native_pads)
        if len(set(pad_ids)) != len(pad_ids):
            raise ValueError("Native Gerber pad identities must be unique")
        if any(
            via.start_layer.casefold() not in layer_names
            or via.end_layer.casefold() not in layer_names
            for via in self.native_vias
        ):
            raise ValueError("Native Gerber via spans must use the authorized copper stack")
        pad_nets: dict[str, str] = {}
        for pad, net in self.authorized_pad_nets:
            if pad.count(".") != 1 or pad.casefold() in pad_nets:
                raise ValueError("Gerber tie net evidence requires unique exact reference.pad IDs")
            pad_nets[pad.casefold()] = net.casefold()
        normalized_pairs: set[tuple[str, str]] = set()
        for pair in self.authorized_pad_pairs:
            if len(pair) != 2 or any(pad.count(".") != 1 for pad in pair):
                raise ValueError("Authorized Gerber tie pairs require two exact reference.pad IDs")
            left, right = pair
            left_key, right_key = left.casefold(), right.casefold()
            normalized = (left_key, right_key) if left_key < right_key else (right_key, left_key)
            if normalized[0] == normalized[1] or normalized in normalized_pairs:
                raise ValueError("Authorized Gerber tie pairs must be distinct and unique")
            left_net = pad_nets.get(normalized[0])
            right_net = pad_nets.get(normalized[1])
            if left_net is None or right_net is None or left_net == right_net:
                raise ValueError(
                    "Authorized Gerber tie pairs need native evidence of two distinct nets"
                )
            normalized_pairs.add(normalized)
        if len({item.casefold() for item in self.unmatched_bond_references}) != len(
            self.unmatched_bond_references
        ):
            raise ValueError("Unmatched Gerber tie references must be unique")
        if len({item.id.casefold() for item in self.return_domains}) != len(self.return_domains):
            raise ValueError("Gerber return domains must be unique")
        relationship_ids = tuple(item.id.casefold() for item in self.pin_relationships)
        if len(set(relationship_ids)) != len(relationship_ids):
            raise ValueError("Gerber pin relationship IDs must be unique")
        return self
