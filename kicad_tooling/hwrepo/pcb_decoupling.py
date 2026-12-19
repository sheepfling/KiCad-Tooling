"""Deterministic review of project-mapped PCB decoupling pins and placement."""

from __future__ import annotations

from math import isqrt

from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_decoupling_direct_vias import direct_return_via_tracks
from .pcb_decoupling_distance import placement_limits_satisfied
from .pcb_decoupling_limit_review import capacitor_limit_issues
from .pcb_decoupling_measurements import nearest_connected_via, pad_center_distance_squared
from .pcb_decoupling_models import (
    PcbDecouplingCandidateObservation,
    PcbDecouplingCoverageEntry,
    PcbDecouplingMap,
)
from .pcb_decoupling_side import decoupling_placement_sides, decoupling_same_side_issues
from .pcb_decoupling_via_scope import via_in_scope
from .pcb_pad_review import pcb_pad_endpoint_issues
from .pcb_pad_union_find import PcbPadUnionFind
from .pcb_via_center_spacing import via_center_spacing_satisfied


def pcb_decoupling_entries(
    spec: PcbDecouplingMap, snapshot: PcbConnectivitySnapshot
) -> tuple[PcbDecouplingCoverageEntry, ...]:
    """Compare exact project pin mappings with native net, copper, DNP, and geometry data."""
    pads = {item.pad.casefold(): item for item in snapshot.pads}
    vias = {item.id: item for item in snapshot.vias}
    connected = PcbPadUnionFind(snapshot.pads)
    results: list[PcbDecouplingCoverageEntry] = []
    for requirement in spec.requirements:
        ic_supply = pads.get(requirement.supply_pad.casefold())
        ic_return = pads.get(requirement.return_pad.casefold())
        common_issues = pcb_pad_endpoint_issues(
            ic_supply,
            reference=requirement.supply_pad,
            expected_footprint=requirement.ic_footprint,
            expected_net=requirement.supply_net,
            role="IC supply",
        )
        if not snapshot.zones_refilled:
            common_issues.append(
                "Native PCB zones were not refilled; copper connectivity is unverified"
            )
        common_issues.extend(
            pcb_pad_endpoint_issues(
                ic_return,
                reference=requirement.return_pad,
                expected_footprint=requirement.ic_footprint,
                expected_net=requirement.return_net,
                role="IC return",
            )
        )
        observations: list[PcbDecouplingCandidateObservation] = []
        eligible_distances: list[tuple[int, str]] = []
        threshold_nm = (
            None if requirement.max_distance_um is None else requirement.max_distance_um * 1000
        )
        return_via_threshold_nm = (
            None
            if requirement.max_return_via_distance_um is None
            else requirement.max_return_via_distance_um * 1000
        )
        return_pad_threshold_nm = (
            None
            if requirement.max_return_pad_distance_um is None
            else requirement.max_return_pad_distance_um * 1000
        )
        combined_threshold_nm = (
            None
            if requirement.max_combined_pad_distance_um is None
            else requirement.max_combined_pad_distance_um * 1000
        )
        for candidate in requirement.capacitors:
            cap_supply = pads.get(candidate.supply_pad.casefold())
            cap_return = pads.get(candidate.return_pad.casefold())
            issues: list[str] = []
            supply_pad_issues = pcb_pad_endpoint_issues(
                cap_supply,
                reference=candidate.supply_pad,
                expected_footprint=candidate.footprint,
                expected_net=requirement.supply_net,
                role="Capacitor supply",
            )
            return_pad_issues = pcb_pad_endpoint_issues(
                cap_return,
                reference=candidate.return_pad,
                expected_footprint=candidate.footprint,
                expected_net=requirement.return_net,
                role="Capacitor return",
            )
            issues.extend(supply_pad_issues)
            issues.extend(return_pad_issues)
            if ic_supply is None or cap_supply is None:
                supply_connected = False
            else:
                supply_connected = connected.find(ic_supply.pad) == connected.find(cap_supply.pad)
            if ic_return is None or cap_return is None:
                return_connected = False
            else:
                return_connected = connected.find(ic_return.pad) == connected.find(cap_return.pad)
            if not supply_connected:
                issues.append(
                    f"Supply path {requirement.supply_pad} to {candidate.supply_pad} is not connected"
                )
            if not return_connected:
                issues.append(
                    f"Return path {requirement.return_pad} to {candidate.return_pad} is not connected"
                )
            measured = pad_center_distance_squared(
                ic_supply, cap_supply, requirement.pad_distance_mode
            )
            return_pad_distance_squared = pad_center_distance_squared(
                ic_return, cap_return, requirement.pad_distance_mode
            )
            return_pad_distance_nm = (
                None if return_pad_distance_squared is None else isqrt(return_pad_distance_squared)
            )
            distance_squared = measured
            distance_nm = None if distance_squared is None else isqrt(distance_squared)
            ic_side, capacitor_side = (
                decoupling_placement_sides(
                    snapshot,
                    requirement.ic_reference,
                    requirement.ic_footprint,
                    candidate.reference,
                    candidate.footprint,
                )
                if requirement.require_same_side or requirement.require_return_via_mounting_side
                else (None, None)
            )
            direct_tracks = (
                direct_return_via_tracks(
                    snapshot,
                    candidate.return_pad,
                    requirement.max_direct_return_via_track_length_um,
                    capacitor_side if requirement.require_return_via_mounting_side else None,
                    requirement.min_direct_return_via_track_width_um,
                )
                if requirement.require_direct_return_via_track
                else None
            )
            connected_via_count, nearest_via_id, return_via_distance_squared, nearby_vias = (
                nearest_connected_via(
                    cap_return,
                    vias,
                    return_via_threshold_nm,
                    requirement.return_via_kinds,
                    requirement.return_via_spans,
                    capacitor_side if requirement.require_return_via_mounting_side else None,
                    set(direct_tracks) if direct_tracks is not None else None,
                )
            )
            if requirement.require_return_via_mounting_side and capacitor_side is None:
                nearest_via_id, return_via_distance_squared, nearby_vias = None, None, ()
                issues.append(
                    "Return-via mounting side requires matching fitted native footprint evidence"
                )
            if requirement.require_direct_return_via_track and nearest_via_id is None:
                issues.append(
                    "No native single-track contact connects the return pad to an eligible via"
                )
            return_via_distance_nm = (
                None if return_via_distance_squared is None else isqrt(return_via_distance_squared)
            )
            if return_via_threshold_nm is not None:
                return_via_evidence_available = (
                    snapshot.schema_version.isdecimal()
                    and int(snapshot.schema_version) >= 3
                    and cap_return is not None
                    and "connected_vias" in cap_return.model_fields_set
                )
                if not return_via_evidence_available:
                    issues.append(
                        f"Native connected-via evidence for {candidate.return_pad} is unavailable "
                        f"in PCB snapshot schema {snapshot.schema_version}"
                    )
                elif cap_return is not None and (
                    len(cap_return.positions_nm) != 1 or cap_return.physical_count != 1
                ):
                    issues.append(
                        f"Return-via distance for {candidate.return_pad} requires exactly one "
                        "physical pad center"
                    )
                elif connected_via_count == 0:
                    issues.append(f"Return pad {candidate.return_pad} has no native-connected via")
                elif return_via_distance_squared is None:
                    if (
                        requirement.return_via_kinds is not None
                        or requirement.return_via_spans is not None
                    ) and not any(
                        via_in_scope(
                            via, requirement.return_via_kinds, requirement.return_via_spans
                        )
                        for via_id in (cap_return.connected_vias if cap_return else ())
                        if (via := vias.get(via_id)) is not None
                    ):
                        issues.append(
                            f"Return pad {candidate.return_pad} has no native-connected via "
                            "in the allowed kind and layer span"
                        )
                    else:
                        issues.append(
                            f"Return-via distance for {candidate.return_pad} cannot be measured from native pad geometry"
                        )
                elif return_via_distance_squared > return_via_threshold_nm**2:
                    assert return_via_distance_nm is not None
                    issues.append(
                        f"Nearest native-connected return via for {candidate.return_pad} is "
                        f"{return_via_distance_nm // 1000}.{return_via_distance_nm % 1000:03d} um "
                        f"away; the project limit is {requirement.max_return_via_distance_um} um"
                    )
            identity_matches = (
                cap_supply is not None
                and cap_return is not None
                and cap_supply.footprint == candidate.footprint
                and cap_return.footprint == candidate.footprint
            )
            fitted = (
                cap_supply is not None
                and cap_return is not None
                and not cap_supply.dnp
                and not cap_return.dnp
            )
            electrically_mapped = (
                not common_issues
                and not supply_pad_issues
                and not return_pad_issues
                and supply_connected
                and return_connected
            )
            if requirement.pad_distance_mode == "single":
                for role, pad in (
                    ("IC supply", ic_supply),
                    ("IC return", ic_return),
                    ("capacitor supply", cap_supply),
                    ("capacitor return", cap_return),
                ):
                    if pad is not None and (len(pad.positions_nm) != 1 or pad.physical_count != 1):
                        issues.append(
                            f"{role} {pad.pad} has {len(pad.positions_nm)} native centers; "
                            f"physical count={pad.physical_count}; single-center placement requires exactly one physical pad"
                        )
            geometrically_mapped = distance_squared is not None and (
                requirement.pad_distance_mode != "single" or return_pad_distance_squared is not None
            )
            side_issues = (
                decoupling_same_side_issues(
                    requirement.ic_reference, candidate.reference, ic_side, capacitor_side
                )
                if requirement.require_same_side
                else ()
            )
            issues.extend(side_issues)
            eligible = electrically_mapped and geometrically_mapped and not side_issues
            if requirement.min_return_vias_within_distance is not None and (
                len(nearby_vias) < requirement.min_return_vias_within_distance
            ):
                issues.append(
                    f"{candidate.return_pad} has {len(nearby_vias)} connected vias within "
                    f"{requirement.max_return_via_distance_um} um; "
                    f"the project requires {requirement.min_return_vias_within_distance}"
                )
            if eligible:
                assert distance_squared is not None
                eligible_distances.append((distance_squared, candidate.reference))
            observation = PcbDecouplingCandidateObservation(
                reference=candidate.reference,
                expected_footprint=candidate.footprint,
                observed_footprint=(
                    cap_supply.footprint
                    if cap_supply is not None
                    and cap_return is not None
                    and cap_supply.footprint == cap_return.footprint
                    else None
                ),
                supply_pad=candidate.supply_pad,
                return_pad=candidate.return_pad,
                observed_supply_net=None if cap_supply is None else cap_supply.net,
                observed_return_net=None if cap_return is None else cap_return.net,
                fitted=fitted,
                identity_matches=identity_matches,
                supply_connected=supply_connected,
                return_connected=return_connected,
                distance_nm=distance_nm,
                distance_squared_nm2=distance_squared,
                return_pad_distance_nm=return_pad_distance_nm,
                return_pad_distance_squared_nm2=return_pad_distance_squared,
                connected_return_via_count=connected_via_count,
                nearby_return_via_ids=(
                    nearby_vias
                    if requirement.min_return_vias_within_distance is not None
                    or requirement.min_distinct_bank_return_vias is not None
                    else ()
                ),
                nearby_return_via_centers_nm=(
                    tuple((vias[identity].x_nm, vias[identity].y_nm) for identity in nearby_vias)
                    if requirement.min_distinct_bank_return_vias is not None
                    else ()
                ),
                nearest_return_via_id=nearest_via_id,
                return_via_distance_nm=return_via_distance_nm,
                return_via_distance_squared_nm2=return_via_distance_squared,
                eligible=eligible,
                same_side_verified=(not side_issues) if requirement.require_same_side else None,
                ic_side=ic_side,
                capacitor_side=capacitor_side,
                direct_return_via_track=(
                    direct_tracks[nearest_via_id][0]
                    if direct_tracks is not None and nearest_via_id is not None
                    else None
                ),
                direct_return_via_track_length_squared_nm2=(
                    direct_tracks[nearest_via_id][1]
                    if direct_tracks is not None and nearest_via_id is not None
                    else None
                ),
                direct_return_via_track_width_nm=(
                    direct_tracks[nearest_via_id][2]
                    if direct_tracks is not None and nearest_via_id is not None
                    else None
                ),
                direct_return_via_track_layer=(
                    next(
                        (
                            track.layer
                            for track in snapshot.tracks
                            if track.uuid == direct_tracks[nearest_via_id][0]
                        ),
                        None,
                    )
                    if direct_tracks is not None and nearest_via_id is not None
                    else None
                ),
                nearest_return_via_span=(
                    (vias[nearest_via_id].start_layer, vias[nearest_via_id].end_layer)
                    if nearest_via_id is not None and requirement.require_return_via_mounting_side
                    else None
                ),
                issues=tuple(issues),
            )
            observations.append(
                observation.model_copy(
                    update={
                        "issues": (
                            *observation.issues,
                            *capacitor_limit_issues(observation, requirement),
                        )
                    }
                )
            )

        acceptable = {
            candidate.reference.casefold(): candidate.eligible
            and placement_limits_satisfied(
                supply_squared=candidate.distance_squared_nm2,
                return_squared=candidate.return_pad_distance_squared_nm2,
                via_squared=candidate.return_via_distance_squared_nm2,
                nearby_via_count=len(candidate.nearby_return_via_ids),
                max_supply_um=requirement.max_distance_um,
                max_return_um=requirement.max_return_pad_distance_um,
                max_via_um=requirement.max_return_via_distance_um,
                max_combined_um=requirement.max_combined_pad_distance_um,
                min_vias=requirement.min_return_vias_within_distance,
            )
            for candidate in observations
        }
        eligible_within_limit = [
            (distance_squared, reference)
            for distance_squared, reference in eligible_distances
            if acceptable[reference.casefold()]
        ]
        if requirement.selection == "any":
            selected = (min(eligible_within_limit)[1],) if eligible_within_limit else ()
        elif requirement.selection == "minimum":
            assert requirement.minimum_capacitors is not None
            selected = tuple(
                reference
                for _, reference in sorted(eligible_within_limit)[: requirement.minimum_capacitors]
            )
        else:
            selected = tuple(
                candidate.reference
                for candidate in observations
                if acceptable[candidate.reference.casefold()]
            )
        if requirement.selection == "any":
            capacitors_satisfied = bool(selected)
        elif requirement.selection == "minimum":
            assert requirement.minimum_capacitors is not None
            capacitors_satisfied = len(selected) >= requirement.minimum_capacitors
        else:
            capacitors_satisfied = len(selected) == len(requirement.capacitors)
        if requirement.min_distinct_bank_return_vias is not None:
            distinct_vias = {
                center
                for candidate in observations
                if candidate.reference in selected
                for center in candidate.nearby_return_via_centers_nm
            }
            if len(distinct_vias) < requirement.min_distinct_bank_return_vias:
                capacitors_satisfied = False
            if (
                requirement.min_bank_return_via_spacing_um is not None
                and not via_center_spacing_satisfied(
                    tuple(distinct_vias), requirement.min_bank_return_via_spacing_um
                )
            ):
                capacitors_satisfied = False
        issues = list(common_issues)
        if not capacitors_satisfied:
            if requirement.min_bank_return_via_spacing_um is not None:
                issues.append(
                    f"Bank return via centers must meet the {requirement.min_bank_return_via_spacing_um} um spacing limit"
                )
            if requirement.min_distinct_bank_return_vias is not None:
                issues.append(
                    f"The selected bank requires {requirement.min_distinct_bank_return_vias} "
                    "distinct nearby connected return vias"
                )
            if requirement.selection == "minimum":
                issues.append(
                    f"{len(selected)} mapped capacitors meet all placement limits; "
                    f"the project requires {requirement.minimum_capacitors}"
                )
            if combined_threshold_nm is not None and not any(acceptable.values()):
                issues.append(
                    f"No capacitor meets the configured placement limits including the {requirement.max_combined_pad_distance_um} um combined center-distance limit"
                )
            if return_pad_threshold_nm is not None and not any(
                candidate.eligible
                and candidate.return_pad_distance_squared_nm2 is not None
                and candidate.return_pad_distance_squared_nm2 <= return_pad_threshold_nm**2
                for candidate in observations
            ):
                issues.append(
                    f"No eligible capacitor meets the {requirement.max_return_pad_distance_um} um IC-to-capacitor return-pad limit"
                )
            if not eligible_distances:
                issues.append("No mapped capacitor has matching fitted pads and both copper paths")
            elif threshold_nm is not None and not any(
                candidate.eligible
                and candidate.distance_squared_nm2 is not None
                and candidate.distance_squared_nm2 <= threshold_nm**2
                for candidate in observations
            ):
                issues.append(
                    f"No acceptable capacitor selection meets the {requirement.max_distance_um} um center-distance limit"
                )
            elif return_via_threshold_nm is not None and not any(
                candidate.eligible
                and (
                    threshold_nm is None
                    or (
                        candidate.distance_squared_nm2 is not None
                        and candidate.distance_squared_nm2 <= threshold_nm**2
                    )
                )
                and candidate.return_via_distance_squared_nm2 is not None
                and candidate.return_via_distance_squared_nm2 <= return_via_threshold_nm**2
                for candidate in observations
            ):
                issues.append(
                    "No acceptable capacitor selection has a native-connected return via "
                    f"within {requirement.max_return_via_distance_um} um"
                )
            else:
                issues.append("The required capacitor selection is incomplete")
        if threshold_nm is None:
            issues.append(
                "No project IC-to-cap distance threshold is configured; measured placement needs review"
            )
        entry_status = "COMPLETE" if capacitors_satisfied and not common_issues else "INCOMPLETE"
        results.append(
            PcbDecouplingCoverageEntry(
                id=requirement.id,
                status=entry_status,
                ic_supply_pad=requirement.supply_pad,
                ic_return_pad=requirement.return_pad,
                ic_supply_net=requirement.supply_net,
                ic_return_net=requirement.return_net,
                max_distance_um=requirement.max_distance_um,
                max_return_via_distance_um=requirement.max_return_via_distance_um,
                min_return_vias_within_distance=requirement.min_return_vias_within_distance,
                min_distinct_bank_return_vias=requirement.min_distinct_bank_return_vias,
                min_bank_return_via_spacing_um=requirement.min_bank_return_via_spacing_um,
                return_via_kinds=requirement.return_via_kinds,
                return_via_spans=requirement.return_via_spans,
                max_return_pad_distance_um=requirement.max_return_pad_distance_um,
                max_combined_pad_distance_um=requirement.max_combined_pad_distance_um,
                pad_distance_mode=requirement.pad_distance_mode,
                require_same_side=requirement.require_same_side,
                require_return_via_mounting_side=requirement.require_return_via_mounting_side,
                require_direct_return_via_track=requirement.require_direct_return_via_track,
                max_direct_return_via_track_length_um=requirement.max_direct_return_via_track_length_um,
                min_direct_return_via_track_width_um=requirement.min_direct_return_via_track_width_um,
                selection=requirement.selection,
                minimum_capacitors=requirement.minimum_capacitors,
                candidates=tuple(observations),
                selected_capacitors=tuple(selected),
                issues=tuple(issues),
            )
        )
    return tuple(results)
