"""Typed source-bound records for PCB decoupling coverage."""

from __future__ import annotations

from math import isqrt
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import (
    Digest,
    Identifier,
    NetName,
    NonEmptyText,
    NonNegativeCount,
    PositiveCount,
    Reference,
    RepositoryPath,
    StrictModel,
)
from .pcb_connectivity_observations import PcbTrackUuid
from .pcb_decoupling_distance import placement_limits_satisfied
from .pcb_via_center_spacing import via_center_spacing_satisfied

PcbDecouplingViaKind = Literal["through", "blind", "buried", "micro"]


class PcbDecouplingCapacitor(StrictModel):
    """Exact capacitor pin mapping eligible to decouple one supply pin."""

    reference: Identifier
    footprint: NonEmptyText
    supply_pad: Reference
    return_pad: Reference

    @model_validator(mode="after")
    def exact_capacitor_pads(self) -> PcbDecouplingCapacitor:
        prefix = f"{self.reference}.".casefold()
        if any(
            not pad.casefold().startswith(prefix) or pad.count(".") != 1
            for pad in (self.supply_pad, self.return_pad)
        ):
            raise ValueError("Decoupling capacitor pads must belong to the declared component")
        if self.supply_pad.casefold() == self.return_pad.casefold():
            raise ValueError("Decoupling capacitor supply and return pads must differ")
        return self


class PcbDecouplingRequirement(StrictModel):
    """Project-reviewed IC power/return pin and candidate capacitor placement rule."""

    id: Identifier
    basis: NonEmptyText
    ic_reference: Identifier
    ic_footprint: NonEmptyText
    supply_pad: Reference
    return_pad: Reference
    supply_net: NetName
    return_net: NetName
    capacitors: Annotated[tuple[PcbDecouplingCapacitor, ...], Field(min_length=1)]
    selection: Literal["any", "all", "minimum"] = "any"
    minimum_capacitors: PositiveCount | None = None
    max_distance_um: PositiveCount | None = None
    max_return_via_distance_um: PositiveCount | None = None
    min_return_vias_within_distance: PositiveCount | None = None
    min_distinct_bank_return_vias: PositiveCount | None = None
    min_bank_return_via_spacing_um: PositiveCount | None = None
    return_via_kinds: Annotated[tuple[PcbDecouplingViaKind, ...], Field(min_length=1)] | None = None
    return_via_spans: (
        Annotated[tuple[tuple[NonEmptyText, NonEmptyText], ...], Field(min_length=1)] | None
    ) = None
    max_return_pad_distance_um: PositiveCount | None = None
    max_combined_pad_distance_um: PositiveCount | None = None
    pad_distance_mode: Literal["nearest", "farthest", "single"] = "nearest"
    require_same_side: bool = False
    require_return_via_mounting_side: bool = False
    require_direct_return_via_track: bool = False
    max_direct_return_via_track_length_um: PositiveCount | None = None
    min_direct_return_via_track_width_um: PositiveCount | None = None

    @model_validator(mode="after")
    def exact_supply_mapping(self) -> PcbDecouplingRequirement:
        if (
            self.min_direct_return_via_track_width_um is not None
            and not self.require_direct_return_via_track
        ):
            raise ValueError("A direct track width limit requires a direct return-via track")
        if (
            self.max_direct_return_via_track_length_um is not None
            and not self.require_direct_return_via_track
        ):
            raise ValueError("A direct track length limit requires a direct return-via track")
        if self.require_direct_return_via_track and self.max_return_via_distance_um is None:
            raise ValueError("Direct return-via track requires a maximum via distance")
        if self.require_return_via_mounting_side and self.max_return_via_distance_um is None:
            raise ValueError("Return-via mounting side requires a maximum via distance")
        if (
            self.min_bank_return_via_spacing_um is not None
            and self.min_distinct_bank_return_vias is None
        ):
            raise ValueError("Bank via spacing requires a distinct bank via minimum")
        if self.min_distinct_bank_return_vias is not None and (
            self.selection != "all" or self.max_return_via_distance_um is None
        ):
            raise ValueError(
                "A distinct bank via minimum requires all selection and a maximum via distance"
            )
        if (self.selection == "minimum") != (self.minimum_capacitors is not None) or (
            self.minimum_capacitors is not None and self.minimum_capacitors > len(self.capacitors)
        ):
            raise ValueError(
                "Minimum selection requires a count within the mapped capacitor inventory"
            )
        if self.return_via_spans is not None:
            spans = [
                frozenset(layer.casefold() for layer in span) for span in self.return_via_spans
            ]
            if (
                self.max_return_via_distance_um is None
                or any(len(span) != 2 for span in spans)
                or len(set(spans)) != len(spans)
            ):
                raise ValueError(
                    "Return-via spans require a maximum distance and unique distinct layer pairs"
                )
        if self.return_via_kinds is not None and (
            self.max_return_via_distance_um is None
            or len(set(self.return_via_kinds)) != len(self.return_via_kinds)
        ):
            raise ValueError("Return-via kinds require a maximum distance and unique kinds")
        if (
            self.min_return_vias_within_distance is not None
            and self.max_return_via_distance_um is None
        ):
            raise ValueError("A minimum nearby return-via count requires a maximum via distance")
        prefix = f"{self.ic_reference}.".casefold()
        if any(
            not pad.casefold().startswith(prefix) or pad.count(".") != 1
            for pad in (self.supply_pad, self.return_pad)
        ):
            raise ValueError("Decoupling IC pads must belong to the declared component")
        if self.supply_pad.casefold() == self.return_pad.casefold():
            raise ValueError("Decoupling IC supply and return pads must differ")
        if self.supply_net.casefold() == self.return_net.casefold():
            raise ValueError("Decoupling supply and return nets must differ")
        if len({item.reference.casefold() for item in self.capacitors}) != len(self.capacitors):
            raise ValueError("A decoupling requirement cannot repeat a capacitor reference")
        return self


class PcbDecouplingMap(StrictModel):
    """Explicit per-project PCB decoupling scopes; no universal distance is assumed."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    requirements: Annotated[tuple[PcbDecouplingRequirement, ...], Field(min_length=1)]
    require_schematic_match: bool = False
    require_schematic_coverage: bool = False

    @model_validator(mode="after")
    def unique_supply_pins(self) -> PcbDecouplingMap:
        if len({item.id.casefold() for item in self.requirements}) != len(self.requirements):
            raise ValueError("PCB decoupling requirement IDs must be unique")
        supply_pads = [item.supply_pad.casefold() for item in self.requirements]
        if len(set(supply_pads)) != len(supply_pads):
            raise ValueError("An IC supply pad can belong to only one decoupling requirement")
        components: dict[str, str] = {}
        pad_nets: dict[str, str] = {}
        ic_references = {item.ic_reference.casefold() for item in self.requirements}
        for item in self.requirements:
            for reference, footprint in (
                (item.ic_reference, item.ic_footprint),
                *((cap.reference, cap.footprint) for cap in item.capacitors),
            ):
                previous = components.setdefault(reference.casefold(), footprint)
                if previous != footprint:
                    raise ValueError(f"Conflicting decoupling footprints for {reference}")
            if any(cap.reference.casefold() in ic_references for cap in item.capacitors):
                raise ValueError("A mapped IC cannot also be a decoupling capacitor")
            for pad, net in (
                (item.supply_pad, item.supply_net),
                (item.return_pad, item.return_net),
                *((cap.supply_pad, item.supply_net) for cap in item.capacitors),
                *((cap.return_pad, item.return_net) for cap in item.capacitors),
            ):
                previous_net = pad_nets.setdefault(pad.casefold(), net)
                if previous_net != net:
                    raise ValueError(f"Conflicting decoupling net for {pad}")
        return self


class PcbDecouplingCandidateObservation(StrictModel):
    """Observed exact capacitor identity, connectivity, and configured placement metrics."""

    reference: Identifier
    expected_footprint: NonEmptyText
    observed_footprint: NonEmptyText | None
    supply_pad: Reference
    return_pad: Reference
    observed_supply_net: NetName | None
    observed_return_net: NetName | None
    fitted: bool
    identity_matches: bool
    supply_connected: bool
    return_connected: bool
    distance_nm: NonNegativeCount | None
    distance_squared_nm2: NonNegativeCount | None
    connected_return_via_count: NonNegativeCount = 0
    nearby_return_via_ids: tuple[Digest, ...] = ()
    nearby_return_via_centers_nm: tuple[tuple[int, int], ...] = ()
    return_pad_distance_nm: NonNegativeCount | None = None
    return_pad_distance_squared_nm2: NonNegativeCount | None = None
    nearest_return_via_id: Digest | None = None
    return_via_distance_nm: NonNegativeCount | None = None
    return_via_distance_squared_nm2: NonNegativeCount | None = None
    eligible: bool
    same_side_verified: bool | None = None
    ic_side: Literal["F.Cu", "B.Cu"] | None = None
    capacitor_side: Literal["F.Cu", "B.Cu"] | None = None
    nearest_return_via_span: tuple[NonEmptyText, NonEmptyText] | None = None
    direct_return_via_track: PcbTrackUuid | None = None
    direct_return_via_track_layer: NonEmptyText | None = None
    direct_return_via_track_width_nm: PositiveCount | None = None
    direct_return_via_track_length_squared_nm2: NonNegativeCount | None = None
    issues: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def complete_distance(self) -> PcbDecouplingCandidateObservation:
        if (
            self.direct_return_via_track_width_nm is not None
            and self.direct_return_via_track is None
        ):
            raise ValueError("A direct track width requires a direct return-via track")
        if self.direct_return_via_track_layer is not None and self.direct_return_via_track is None:
            raise ValueError("A direct track layer requires a direct return-via track")
        if (self.direct_return_via_track is None) != (
            self.direct_return_via_track_length_squared_nm2 is None
        ):
            raise ValueError("A direct return-via track requires its squared length")
        if self.direct_return_via_track is not None and self.nearest_return_via_id is None:
            raise ValueError("A direct return-via track requires a measured return via")
        if self.nearest_return_via_span is not None and self.nearest_return_via_id is None:
            raise ValueError("A retained via span requires a measured return via")
        if self.same_side_verified is not None and self.same_side_verified != (
            self.ic_side is not None and self.ic_side == self.capacitor_side
        ):
            raise ValueError("Decoupling same-side result must agree with retained native sides")
        if self.nearby_return_via_centers_nm and (
            len(self.nearby_return_via_centers_nm) != len(self.nearby_return_via_ids)
        ):
            raise ValueError("Nearby return-via centers must correspond to their identities")
        for distance, squared in (
            (self.distance_nm, self.distance_squared_nm2),
            (self.return_pad_distance_nm, self.return_pad_distance_squared_nm2),
            (self.return_via_distance_nm, self.return_via_distance_squared_nm2),
        ):
            if squared is not None and distance != isqrt(squared):
                raise ValueError("Decoupling displayed distance must match its squared measurement")
        if len(set(self.nearby_return_via_ids)) != len(self.nearby_return_via_ids):
            raise ValueError("Nearby return-via identities must be unique")
        if len(self.nearby_return_via_ids) > self.connected_return_via_count or (
            self.nearby_return_via_ids
            and self.nearest_return_via_id not in self.nearby_return_via_ids
        ):
            raise ValueError("Nearby return vias must belong to the measured connected inventory")
        if (self.return_pad_distance_nm is None) != (self.return_pad_distance_squared_nm2 is None):
            raise ValueError("Decoupling return-pad distance fields must be present together")
        if (self.distance_nm is None) != (self.distance_squared_nm2 is None):
            raise ValueError("Decoupling candidate distance fields must be present together")
        if (self.return_via_distance_nm is None) != (self.return_via_distance_squared_nm2 is None):
            raise ValueError("Decoupling return-via distance fields must be present together")
        if (self.nearest_return_via_id is None) != (self.return_via_distance_nm is None):
            raise ValueError(
                "Decoupling return-via identity and measured distance must be present together"
            )
        if self.nearest_return_via_id is not None and self.connected_return_via_count == 0:
            raise ValueError("A nearest return via requires native-connected via evidence")
        if self.eligible and (
            not self.fitted
            or not self.identity_matches
            or not self.supply_connected
            or not self.return_connected
            or self.distance_nm is None
            or self.same_side_verified is False
        ):
            raise ValueError("An eligible decoupling capacitor needs fitted connected geometry")
        return self


class PcbDecouplingCoverageEntry(StrictModel):
    id: Identifier
    status: Literal["COMPLETE", "INCOMPLETE"]
    ic_supply_pad: Reference
    ic_return_pad: Reference
    ic_supply_net: NetName
    ic_return_net: NetName
    max_distance_um: PositiveCount | None
    max_return_via_distance_um: PositiveCount | None = None
    min_return_vias_within_distance: PositiveCount | None = None
    min_distinct_bank_return_vias: PositiveCount | None = None
    min_bank_return_via_spacing_um: PositiveCount | None = None
    return_via_kinds: tuple[PcbDecouplingViaKind, ...] | None = None
    return_via_spans: tuple[tuple[NonEmptyText, NonEmptyText], ...] | None = None
    max_return_pad_distance_um: PositiveCount | None = None
    max_combined_pad_distance_um: PositiveCount | None = None
    pad_distance_mode: Literal["nearest", "farthest", "single"] = "nearest"
    require_same_side: bool = False
    require_return_via_mounting_side: bool = False
    require_direct_return_via_track: bool = False
    max_direct_return_via_track_length_um: PositiveCount | None = None
    min_direct_return_via_track_width_um: PositiveCount | None = None
    selection: Literal["any", "all", "minimum"]
    minimum_capacitors: PositiveCount | None = None
    candidates: tuple[PcbDecouplingCandidateObservation, ...]
    selected_capacitors: tuple[Identifier, ...] = ()
    issues: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def consistent_selection(self) -> PcbDecouplingCoverageEntry:
        if (
            self.min_direct_return_via_track_width_um is not None
            and not self.require_direct_return_via_track
        ):
            raise ValueError("A direct track width limit requires a direct return-via track")
        if (
            self.max_direct_return_via_track_length_um is not None
            and not self.require_direct_return_via_track
        ):
            raise ValueError("A direct track length limit requires a direct return-via track")
        candidates = {item.reference.casefold(): item for item in self.candidates}
        selected = tuple(reference.casefold() for reference in self.selected_capacitors)
        if len(candidates) != len(self.candidates) or len(set(selected)) != len(selected):
            raise ValueError("Decoupling candidate and selected references must be unique")
        if any(
            reference not in candidates or not candidates[reference].eligible
            for reference in selected
        ):
            raise ValueError("Selected decoupling capacitors must be eligible candidates")
        for reference in selected:
            candidate = candidates[reference]
            if self.min_direct_return_via_track_width_um is not None and (
                candidate.direct_return_via_track_width_nm is None
                or candidate.direct_return_via_track_width_nm
                < self.min_direct_return_via_track_width_um * 1000
            ):
                raise ValueError("Selected direct return-via track must meet the minimum width")
            if self.require_direct_return_via_track and candidate.direct_return_via_track is None:
                raise ValueError("Selected decoupling return via requires a direct native track")
            if self.max_direct_return_via_track_length_um is not None and (
                candidate.direct_return_via_track_length_squared_nm2 is None
                or candidate.direct_return_via_track_length_squared_nm2
                > (self.max_direct_return_via_track_length_um * 1000) ** 2
            ):
                raise ValueError(
                    "Selected decoupling return via must meet the direct track length limit"
                )
            if self.require_return_via_mounting_side and (
                candidate.capacitor_side is None
                or candidate.nearest_return_via_span is None
                or candidate.capacitor_side.casefold()
                not in {layer.casefold() for layer in candidate.nearest_return_via_span}
            ):
                raise ValueError("Selected decoupling return via must reach the mounting side")
            if (
                self.require_return_via_mounting_side
                and self.require_direct_return_via_track
                and (candidate.direct_return_via_track_layer != candidate.capacitor_side)
            ):
                raise ValueError("Selected direct return-via track must use the mounting layer")
            if self.require_same_side and candidate.same_side_verified is not True:
                raise ValueError(
                    "Selected decoupling capacitors require verified same-side placement"
                )
            if not placement_limits_satisfied(
                supply_squared=candidate.distance_squared_nm2,
                return_squared=candidate.return_pad_distance_squared_nm2,
                via_squared=candidate.return_via_distance_squared_nm2,
                nearby_via_count=len(candidate.nearby_return_via_ids),
                max_supply_um=self.max_distance_um,
                max_return_um=self.max_return_pad_distance_um,
                max_via_um=self.max_return_via_distance_um,
                max_combined_um=self.max_combined_pad_distance_um,
                min_vias=self.min_return_vias_within_distance,
            ):
                raise ValueError("Selected decoupling capacitors must meet all authored limits")
        if self.selection == "any" and len(selected) > 1:
            raise ValueError("Any-selection decoupling coverage can select at most one capacitor")
        if (self.selection == "minimum") != (self.minimum_capacitors is not None) or (
            self.minimum_capacitors is not None and self.minimum_capacitors > len(candidates)
        ):
            raise ValueError("Minimum selection requires a count within the candidate inventory")
        satisfied = (
            bool(selected)
            if self.selection == "any"
            else len(selected) >= self.minimum_capacitors
            if self.selection == "minimum" and self.minimum_capacitors is not None
            else bool(candidates) and len(selected) == len(candidates)
        )
        if self.min_distinct_bank_return_vias is not None:
            if self.selection != "all" or self.max_return_via_distance_um is None:
                raise ValueError(
                    "A distinct bank via minimum requires all selection and a maximum via distance"
                )
            if any(
                len(candidates[reference].nearby_return_via_centers_nm)
                != len(candidates[reference].nearby_return_via_ids)
                for reference in selected
            ):
                raise ValueError("Bank via coverage requires native via centers")
            distinct = {
                center
                for reference in selected
                for center in candidates[reference].nearby_return_via_centers_nm
            }
            satisfied = satisfied and len(distinct) >= self.min_distinct_bank_return_vias
            if self.min_bank_return_via_spacing_um is not None:
                satisfied = satisfied and via_center_spacing_satisfied(
                    tuple(distinct), self.min_bank_return_via_spacing_um
                )
        elif self.min_bank_return_via_spacing_um is not None:
            raise ValueError("Bank via spacing requires a distinct bank via minimum")
        if (self.status == "COMPLETE") != satisfied:
            raise ValueError("Decoupling coverage status must agree with the capacitor selection")
        return self


class PcbDecouplingCoverageReport(StrictModel):
    """Native PCB evidence for the explicitly mapped decoupling placement review."""

    status: Literal["NOT_REQUESTED", "DISABLED", "COMPLETE", "INCOMPLETE", "BLOCKED"] = (
        "NOT_REQUESTED"
    )
    mode: Literal["review", "block", "off"] | None = None
    map_sha256: Digest | None = None
    board_path: RepositoryPath | None = None
    board_sha256: Digest | None = None
    snapshot_path: RepositoryPath | None = None
    snapshot_sha256: Digest | None = None
    probe_sha256: Digest | None = None
    kicad_version: NonEmptyText | None = None
    image: NonEmptyText | None = None
    netlist_sha256: Digest | None = None
    entries: tuple[PcbDecouplingCoverageEntry, ...] = ()
    issue: NonEmptyText | None = None

    @model_validator(mode="after")
    def source_bound_when_scanned(self) -> PcbDecouplingCoverageReport:
        if len({item.id.casefold() for item in self.entries}) != len(self.entries):
            raise ValueError("PCB decoupling coverage entry IDs must be unique")
        if self.status in {"COMPLETE", "INCOMPLETE"} and (
            not self.entries
            or (self.status == "COMPLETE")
            != all(item.status == "COMPLETE" for item in self.entries)
        ):
            raise ValueError("PCB decoupling report status must agree with its entries")
        if self.status not in {"COMPLETE", "INCOMPLETE"} and self.entries:
            raise ValueError("Unscanned PCB decoupling reports cannot contain coverage entries")
        if self.status in {"COMPLETE", "INCOMPLETE"} and any(
            item is None
            for item in (
                self.map_sha256,
                self.board_path,
                self.board_sha256,
                self.snapshot_path,
                self.snapshot_sha256,
                self.probe_sha256,
                self.kicad_version,
                self.image,
                self.netlist_sha256,
            )
        ):
            raise ValueError("Scanned PCB decoupling evidence must bind all source and tool inputs")
        if self.status == "BLOCKED" and self.issue is None:
            raise ValueError("Blocked PCB decoupling coverage must explain the evidence gap")
        return self
