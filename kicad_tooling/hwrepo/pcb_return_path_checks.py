"""Deterministic evaluation of reviewed PCB return-path requirements."""

from __future__ import annotations

from .contract_coach import pinned_image
from .electrical_report_models import ElectricalCheck
from .pcb_connectivity_observations import (
    PcbNetTieObservation,
    PcbPadConnectivityObservation,
    PcbViaObservation,
)
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_pad_union_find import PcbPadUnionFind
from .pcb_return_bond_contact import return_bond_contact_check
from .pcb_return_logical_isolation import (
    return_logical_isolation_check,
    witnessed_return_net_collision,
)
from .pcb_return_path_ambiguity import ambiguous_return_components
from .pcb_return_path_bond_inventory import pcb_return_bond_inventory
from .pcb_return_path_models import PcbReturnPathsAnalysis
from .pcb_return_via_checks import pcb_return_via_checks


def _canonical_groups(groups: tuple[tuple[str, ...], ...]) -> tuple[tuple[str, ...], ...]:
    return tuple(
        sorted(
            (tuple(sorted((pad.casefold() for pad in group))) for group in groups),
        )
    )


def pcb_return_path_checks(
    spec: PcbReturnPathsAnalysis,
    snapshot: PcbConnectivitySnapshot,
    *,
    board_sha256: str,
    kicad_version: str,
    image: str,
    probe_sha256: str,
) -> tuple[ElectricalCheck, ...]:
    """Recompute endpoint, tie, domain and isolation findings from retained evidence."""
    checks: list[ElectricalCheck] = []
    try:
        expected_image = pinned_image(image)
        image_valid = snapshot.image == expected_image
    except ValueError:
        image_valid = False
    provenance = (
        ("board", snapshot.board_sha256 == board_sha256),
        (
            "KiCad version",
            snapshot.kicad_version == kicad_version and kicad_version.startswith("10."),
        ),
        ("digest-pinned image", image_valid),
        ("probe source", snapshot.probe_sha256 == probe_sha256),
        ("refilled zones", snapshot.zones_refilled),
    )
    for label, passed in provenance:
        checks.append(
            ElectricalCheck(
                id=f"pcb-return-paths/evidence/{label.replace(' ', '-')}",
                status="PASS" if passed else "FAIL",
                detail=(
                    f"Native PCB evidence matches the reviewed {label} input."
                    if passed
                    else f"Native PCB evidence does not establish the reviewed {label} input."
                ),
            )
        )

    evidence_valid = all(passed for _, passed in provenance)
    pads = {item.pad.casefold(): item for item in snapshot.pads}
    ties = {item.reference.casefold(): item for item in snapshot.net_ties}
    zones = {(item.uuid.casefold(), item.layer.casefold()): item for item in snapshot.zones}
    vias = {item.id: item for item in snapshot.vias}
    active_ties = PcbPadUnionFind(snapshot.pads)
    possible_ties = PcbPadUnionFind(snapshot.pads)
    native_copper = PcbPadUnionFind(snapshot.pads)
    contact_requirements = {
        bond.reference.casefold(): bond
        for domain in spec.domains
        for bond in domain.bonds
        if bond.require_direct_pad_contact
    }
    for tie in snapshot.net_ties:
        if tie.dnp:
            continue
        requirement = contact_requirements.get(tie.reference.casefold())
        contact_status = (
            return_bond_contact_check("isolation", requirement, tie, evidence_valid).status
            if requirement is not None
            else "PASS"
        )
        # An incomplete bridge can still short two domains through a contacting
        # subset of its pads. Preserve those measured edges for isolation.
        if (
            requirement is not None
            and evidence_valid
            and tie.footprint == requirement.footprint
            and tie.direct_pad_contacts is not None
        ):
            for first, second in tie.direct_pad_contacts:
                active_ties.join(first, second)
                possible_ties.join(first, second)
            continue
        for group in tie.pad_groups:
            for pad in group[1:]:
                if contact_status == "PASS":
                    active_ties.join(group[0], pad)
                if contact_status != "FAIL":
                    possible_ties.join(group[0], pad)

    valid_bonds: dict[str, bool] = {}
    unverified_bonds: set[str] = set()
    domain_pads: list[tuple[str, tuple[str, ...], bool]] = []
    witnessed_pads: dict[str, tuple[str, ...]] = {}
    for domain in spec.domains:
        endpoint_pads: list[str] = []
        verified_pads: list[str] = []
        witnessed: list[str] = []
        for endpoint in domain.endpoints:
            observed = pads.get(endpoint.pad.casefold())
            passed = (
                observed is not None
                and observed.net == endpoint.net
                and observed.footprint == endpoint.footprint
                and not observed.dnp
            )
            if observed is not None:
                if observed.footprint == endpoint.footprint and not observed.dnp:
                    witnessed.append(observed.pad)
                endpoint_pads.append(observed.pad)
                if passed:
                    verified_pads.append(observed.pad)
            checks.append(
                ElectricalCheck(
                    id=f"pcb-return-paths/{domain.id}/pad/{endpoint.pad}",
                    status="NOT_RUN" if not evidence_valid else "PASS" if passed else "FAIL",
                    detail=(
                        _endpoint_detail(endpoint.pad, endpoint.net, endpoint.footprint, observed)
                        if evidence_valid
                        else "Pad assignment requires source-matched native PCB evidence."
                    ),
                )
            )

        for bond in domain.bonds:
            observed_tie = ties.get(bond.reference.casefold())
            expected_groups = _canonical_groups(bond.pad_groups)
            actual_groups = (
                _canonical_groups(observed_tie.pad_groups) if observed_tie is not None else ()
            )
            passed = (
                observed_tie is not None
                and observed_tie.footprint == bond.footprint
                and not observed_tie.dnp
                and actual_groups == expected_groups
            )
            for bond_pad, expected_net in bond.schematic_nets.items():
                actual_pad = pads.get(bond_pad.casefold())
                net_matches = actual_pad is not None and actual_pad.net == expected_net
                checks.append(
                    ElectricalCheck(
                        id=f"pcb-return-paths/{domain.id}/bond-net/{bond_pad}",
                        status="NOT_RUN"
                        if not evidence_valid
                        else "PASS"
                        if net_matches
                        else "FAIL",
                        detail=(
                            "Bond pad net requires source-matched native PCB evidence."
                            if not evidence_valid
                            else f"{bond_pad} expected {expected_net!r}, "
                            f"native net={actual_pad.net if actual_pad else None!r}."
                        ),
                    )
                )
            if bond.require_direct_pad_contact:
                contact = return_bond_contact_check(domain.id, bond, observed_tie, evidence_valid)
                checks.append(contact)
                if contact.status == "NOT_RUN":
                    unverified_bonds.add(bond.reference.casefold())
                passed = passed and contact.status == "PASS"
            valid_bonds[bond.reference.casefold()] = passed
            checks.append(
                ElectricalCheck(
                    id=f"pcb-return-paths/{domain.id}/bond/{bond.reference}",
                    status="NOT_RUN" if not evidence_valid else "PASS" if passed else "FAIL",
                    detail=(
                        _bond_detail(bond.reference, bond.footprint, expected_groups, observed_tie)
                        if evidence_valid
                        else "Bond identity requires source-matched native PCB evidence."
                    ),
                )
            )

        local = PcbPadUnionFind(snapshot.pads)
        bonds_valid = True
        for bond in domain.bonds:
            if not valid_bonds.get(bond.reference.casefold(), False):
                bonds_valid = False
                continue
            actual_tie = ties[bond.reference.casefold()]
            for group in actual_tie.pad_groups:
                if group:
                    for pad in group[1:]:
                        local.join(group[0], pad)
        complete = len(verified_pads) == len(domain.endpoints) and bonds_valid
        ambiguous = ambiguous_return_components(snapshot, local, tuple(verified_pads))
        checks.extend(
            pcb_return_via_checks(
                domain,
                snapshot,
                local,
                tuple(verified_pads),
                evidence_valid=evidence_valid and not ambiguous and bonds_valid,
            )
        )
        if spec.require_declared_bonds:
            checks.append(
                pcb_return_bond_inventory(
                    domain,
                    snapshot,
                    tuple(verified_pads),
                    evidence_valid=evidence_valid and not ambiguous,
                    bonds_valid=bonds_valid,
                )
            )

        connected = (
            evidence_valid
            and complete
            and not ambiguous
            and len({local.find(pad) for pad in verified_pads}) == 1
        )
        witnessed_pads[domain.id] = tuple(witnessed)
        domain_pads.append(
            (
                domain.id,
                tuple(verified_pads),
                len(verified_pads) == len(domain.endpoints) and bonds_valid and not ambiguous,
            )
        )
        components: dict[str, list[str]] = {}
        for endpoint_pad in endpoint_pads:
            components.setdefault(local.find(endpoint_pad), []).append(endpoint_pad)
        observed_groups: list[str] = []
        zone_details: list[str] = []
        via_details: list[str] = []
        for component, endpoints in sorted(components.items()):
            copper_pads = sorted(
                (item.pad for item in snapshot.pads if local.find(item.pad) == component),
                key=str.casefold,
            )
            observed_groups.append(
                f"{', '.join(sorted(endpoints, key=str.casefold))} in copper group "
                f"[{', '.join(copper_pads)}]"
            )
            component_via_ids = sorted(
                {
                    via_id
                    for item in snapshot.pads
                    if local.find(item.pad) == component
                    for via_id in item.connected_vias
                }
            )
            component_vias = [vias[via_id] for via_id in component_via_ids]
            via_details.append(
                f"{', '.join(sorted(endpoints, key=str.casefold))}: "
                + (
                    ", ".join(_via_detail(via) for via in component_vias)
                    if component_vias
                    else "no component vias observed"
                )
            )
            for endpoint_pad in sorted(endpoints, key=str.casefold):
                observed = pads.get(endpoint_pad.casefold())
                if observed is None:
                    continue
                descriptions: list[str] = []
                for identity in observed.connected_zones:
                    zone = zones[(identity.uuid.casefold(), identity.layer.casefold())]
                    island_indices = sorted(
                        island.island_index
                        for island in observed.connected_islands
                        if island.uuid.casefold() == identity.uuid.casefold()
                        and island.layer.casefold() == identity.layer.casefold()
                    )
                    zone_name = zone.name or "unnamed"
                    descriptions.append(
                        f"{zone.layer} zone {zone.uuid} ({zone_name}; net={zone.net!r}; "
                        f"filled islands={zone.filled_island_count}; "
                        f"connected island indexes={island_indices}; "
                        "unanchored to pad indexes="
                        f"{list(zone.unanchored_pad_island_indexes)})"
                    )
                zone_details.append(
                    f"{endpoint_pad}: {', '.join(descriptions) if descriptions else 'no connected copper zone'}"
                )
        zone_evidence = "; ".join(zone_details) or "no endpoint zone observations"
        via_evidence = "; ".join(via_details) or "no endpoint via observations"
        checks.append(
            ElectricalCheck(
                id=f"pcb-return-paths/{domain.id}/connectivity",
                status=(
                    "NOT_RUN"
                    if not evidence_valid
                    or ambiguous
                    or any(bond.reference.casefold() in unverified_bonds for bond in domain.bonds)
                    else "PASS"
                    if connected
                    else "FAIL"
                ),
                detail=(
                    "Return connectivity requires source-matched native evidence."
                    if not evidence_valid
                    else "Required net-tie pad contact evidence is unavailable."
                    if any(bond.reference.casefold() in unverified_bonds for bond in domain.bonds)
                    else "Missing or multiple physical pad centers cannot establish one copper path: "
                    + ", ".join(ambiguous)
                    + "."
                    if ambiguous
                    else f"All reviewed return pads share the declared {domain.topology} copper path: "
                    f"{'; '.join(observed_groups)}. Zone observations: {zone_evidence}. "
                    "Native component-via membership (no serial route inferred): "
                    f"{via_evidence}."
                    if connected
                    else (
                        "The exact return pads are not all connected through the declared copper "
                        "and fitted net-tie groups. Observed: "
                        f"{' ; '.join(observed_groups) or 'no complete pad set'}. "
                        f"Zone observations: {zone_evidence}. "
                        "Native component-via membership (no serial route inferred): "
                        f"{via_evidence}."
                    )
                ),
            )
        )

    for left_index, (left_id, left_pads, left_complete) in enumerate(domain_pads):
        for right_id, right_pads, right_complete in domain_pads[left_index + 1 :]:
            collision = (
                witnessed_return_net_collision(
                    witnessed_pads[left_id], witnessed_pads[right_id], pads
                )
                if evidence_valid
                else None
            )
            if collision:
                checks.append(
                    ElectricalCheck(
                        id=f"pcb-return-paths/logical-isolation/{left_id}/{right_id}",
                        status="FAIL",
                        detail=f"Separate return domains share native net assignments: {collision}.",
                    )
                )
            else:
                checks.append(
                    return_logical_isolation_check(
                        left_id,
                        right_id,
                        left_pads,
                        right_pads,
                        pads,
                        complete=evidence_valid and left_complete and right_complete,
                    )
                )
            shared_pair = next(
                (
                    (left, right)
                    for left in left_pads
                    for right in right_pads
                    if active_ties.find(left)
                    and active_ties.find(right)
                    and active_ties.find(left) == active_ties.find(right)
                ),
                None,
            )
            possible_shared = any(
                possible_ties.find(left) and possible_ties.find(left) == possible_ties.find(right)
                for left in left_pads
                for right in right_pads
            )
            uncertain_bridge = possible_shared and shared_pair is None
            isolation_complete = (
                not uncertain_bridge
                and evidence_valid
                and left_complete
                and right_complete
                and not ambiguous_return_components(snapshot, active_ties, left_pads + right_pads)
            )
            proven_pair = next(
                (
                    (left, right)
                    for left in left_pads
                    for right in right_pads
                    if active_ties.find(left)
                    and active_ties.find(left) == active_ties.find(right)
                    and (
                        isolation_complete
                        or (
                            evidence_valid
                            and native_copper.find(left) != native_copper.find(right)
                            and not ambiguous_return_components(
                                snapshot, active_ties, (left, right)
                            )
                        )
                    )
                ),
                None,
            )
            checks.append(
                ElectricalCheck(
                    id=f"pcb-return-paths/isolation/{left_id}/{right_id}",
                    status=("FAIL" if proven_pair else "PASS" if isolation_complete else "NOT_RUN"),
                    detail=(
                        f"Separately declared return domains share a physical copper or fitted net-tie path: "
                        f"{proven_pair[0]} and {proven_pair[1]} are connected."
                        if proven_pair is not None
                        else "Return-domain isolation requires complete verified endpoints, bonds and unambiguous physical copper evidence."
                        if not isolation_complete
                        else "Separately declared return domains remain physically disconnected in the board evidence."
                    ),
                )
            )
    return tuple(checks)


def _via_detail(via: PcbViaObservation) -> str:
    """Format one stable via observation without implying route order or capacity."""
    x_mm = via.x_nm / 1_000_000
    y_mm = via.y_nm / 1_000_000
    diameter_mm = via.diameter_nm / 1_000_000
    drill_mm = via.drill_nm / 1_000_000
    return (
        f"via {via.id} ({via.kind}, net={via.net!r}, center=({x_mm:g}, {y_mm:g}) mm, "
        f"{via.start_layer} to {via.end_layer}, diameter={diameter_mm:g} mm, "
        f"drill={drill_mm:g} mm, identical-geometry count={via.multiplicity})"
    )


def _endpoint_detail(
    pad: str,
    expected_net: str,
    expected_footprint: str,
    observed: PcbPadConnectivityObservation | None,
) -> str:
    if observed is None:
        return f"{pad} is absent from the native PCB pad inventory."
    if (
        observed.net == expected_net
        and observed.footprint == expected_footprint
        and not observed.dnp
    ):
        return f"{pad} has the reviewed net and footprint and is fitted."
    return (
        f"{pad} observed net={observed.net!r}, footprint={observed.footprint!r}, "
        f"DNP={observed.dnp}; expected net={expected_net!r}, "
        f"footprint={expected_footprint!r}, fitted."
    )


def _bond_detail(
    reference: str,
    expected_footprint: str,
    expected_groups: tuple[tuple[str, ...], ...],
    observed: PcbNetTieObservation | None,
) -> str:
    if observed is None:
        return f"{reference} is absent from the native net-tie inventory."
    actual_groups = _canonical_groups(observed.pad_groups)
    if (
        observed.footprint == expected_footprint
        and not observed.dnp
        and actual_groups == expected_groups
    ):
        return f"{reference} matches the reviewed fitted net-tie footprint and pad groups."
    return (
        f"{reference} observed footprint={observed.footprint!r}, DNP={observed.dnp}, "
        f"groups={actual_groups}; expected footprint={expected_footprint!r}, "
        f"fitted, groups={expected_groups}."
    )
