"""Nominal geometry screens for native vias on reviewed return copper."""

from .electrical_report_models import ElectricalCheck
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_pad_union_find import PcbPadUnionFind
from .pcb_return_path_models import PcbReturnDomainRequirement
from .pcb_return_via_allocation import pcb_return_via_allocation
from .pcb_return_via_allocation_survival import pcb_return_via_allocation_survival
from .pcb_return_via_copper_gap import pcb_return_via_copper_gap
from .pcb_return_via_layer_chain import pcb_return_via_layer_chain
from .pcb_return_via_multiple_loss import pcb_return_via_multiple_loss
from .pcb_return_via_nearest_spacing import pcb_return_via_nearest_spacing
from .pcb_return_via_proximity import pcb_return_via_proximity
from .pcb_return_via_redundancy import pcb_return_via_redundancy
from .pcb_return_via_spacing import pcb_return_via_spacing
from .pcb_return_via_stitch_chain import pcb_return_via_stitch_chain
from .pcb_via_aspect import via_aspect_satisfied
from .pcb_via_bank_current import via_bank_current_check, via_bank_surviving_current_check


def pcb_return_via_checks(
    domain: PcbReturnDomainRequirement,
    snapshot: PcbConnectivitySnapshot,
    copper: PcbPadUnionFind,
    endpoints: tuple[str, ...],
    *,
    evidence_valid: bool,
) -> tuple[ElectricalCheck, ...]:
    """Screen via membership, with no inference of current capacity or route order."""
    limits = domain.via_limits
    if limits is None:
        return ()
    prefix = f"pcb-return-paths/{domain.id}/vias"
    if (
        not evidence_valid
        or int(snapshot.schema_version) < 3
        or len(endpoints) != len(domain.endpoints)
    ):
        return (
            ElectricalCheck(
                id=prefix,
                status="NOT_RUN",
                detail="Via geometry requires verified endpoints and source-matched native via inventory.",
            ),
        )
    roots = {copper.find(pad) for pad in endpoints if copper.find(pad)}
    via_ids = {
        via_id
        for pad in snapshot.pads
        if copper.find(pad.pad) in roots
        for via_id in pad.connected_vias
    }
    if len(roots) != 1:
        return (
            ElectricalCheck(
                id=prefix,
                status="NOT_RUN",
                detail="Via geometry requires one connected reviewed return component.",
            ),
        )
    if limits.layer_span is not None and (
        int(snapshot.schema_version) < 7
        or not set(limits.layer_span) <= set(snapshot.copper_layers)
    ):
        return (
            ElectricalCheck(
                id=prefix,
                status="NOT_RUN",
                detail="Requested via span requires the matching native copper stack.",
            ),
        )
    vias = sorted(
        (
            via
            for via in snapshot.vias
            if via.id in via_ids
            and (limits.kind is None or via.kind == limits.kind)
            and (
                limits.net is None
                or via.net is not None
                and via.net.casefold() == limits.net.casefold()
            )
            and (
                limits.layer_span is None
                or {via.start_layer, via.end_layer} == set(limits.layer_span)
            )
        ),
        key=lambda via: via.id,
    )
    checks: list[ElectricalCheck] = []
    if limits.net is not None and not vias:
        checks.append(
            ElectricalCheck(
                id=f"{prefix}/net-inventory",
                status="FAIL",
                detail=f"No matching connected native via was observed on reviewed net {limits.net}.",
            )
        )
    if limits.bank_current is not None:
        bank_centers = {
            (via.x_nm, via.y_nm)
            for via in vias
            if limits.barrel_screen is None or limits.barrel_screen.bank_eligible(via.drill_nm)
        }
        checks.append(
            via_bank_current_check(
                prefix=prefix,
                scope=limits.bank_current,
                centers=bank_centers,
            )
        )
        surviving = via_bank_surviving_current_check(limits.bank_current, prefix, bank_centers)
        if surviving is not None:
            checks.append(surviving)
    if limits.minimum_count is not None:
        centers = {(via.x_nm, via.y_nm) for via in vias}
        checks.append(
            ElectricalCheck(
                id=f"{prefix}/minimum-count",
                status="PASS" if len(centers) >= limits.minimum_count else "FAIL",
                detail=(
                    f"Observed {len(centers)} distinct matching via centers on reviewed return "
                    f"copper; required at least {limits.minimum_count}."
                ),
            )
        )
    if limits.minimum_center_spacing_nm is not None:
        checks.append(pcb_return_via_spacing(prefix, vias, limits.minimum_center_spacing_nm))
    if limits.maximum_nearest_center_spacing_nm is not None:
        checks.append(
            pcb_return_via_nearest_spacing(prefix, vias, limits.maximum_nearest_center_spacing_nm)
        )
    if limits.maximum_stitch_hop_nm is not None:
        checks.append(pcb_return_via_stitch_chain(prefix, vias, limits.maximum_stitch_hop_nm))
        if limits.require_shared_layer_stitch_hops:
            checks.append(
                pcb_return_via_layer_chain(
                    prefix,
                    vias,
                    limits.maximum_stitch_hop_nm,
                    schema_version=int(snapshot.schema_version),
                )
            )
        if limits.require_redundant_stitch_hops:
            checks.append(pcb_return_via_redundancy(prefix, vias, limits.maximum_stitch_hop_nm))
            if limits.require_shared_layer_stitch_hops:
                checks.append(
                    pcb_return_via_redundancy(
                        prefix,
                        vias,
                        limits.maximum_stitch_hop_nm,
                        shared_layers=True,
                        schema_version=int(snapshot.schema_version),
                    )
                )
    if limits.minimum_copper_gap_nm is not None:
        checks.append(
            pcb_return_via_copper_gap(
                prefix,
                vias,
                limits.minimum_copper_gap_nm,
                schema_version=int(snapshot.schema_version),
            )
        )
    if limits.maximum_endpoint_distance_nm is not None:
        checks.extend(
            pcb_return_via_proximity(
                prefix,
                snapshot,
                endpoints,
                vias,
                limits.maximum_endpoint_distance_nm,
                limits.minimum_endpoint_via_count,
                [via for via in vias if limits.barrel_screen.bank_eligible(via.drill_nm)]
                if limits.require_endpoint_via_barrel_eligibility
                and limits.barrel_screen is not None
                else None,
                limits.endpoint_via_count_overrides,
                limits.endpoint_distance_overrides_nm,
                limits.require_same_net_endpoint_vias,
            )
        )
    if (
        limits.require_distinct_endpoint_via_allocation
        and limits.maximum_endpoint_distance_nm is not None
        and limits.minimum_endpoint_via_count is not None
    ):
        allocation_vias = [
            via
            for via in vias
            if not limits.require_endpoint_via_barrel_eligibility
            or limits.barrel_screen is not None
            and limits.barrel_screen.bank_eligible(via.drill_nm)
        ]
        checks.append(
            pcb_return_via_allocation(
                prefix,
                snapshot,
                endpoints,
                allocation_vias,
                limits.maximum_endpoint_distance_nm,
                limits.minimum_endpoint_via_count,
                limits.endpoint_via_count_overrides,
                limits.endpoint_distance_overrides_nm,
                limits.require_same_net_endpoint_vias,
            )
        )
        if limits.require_single_loss_endpoint_via_allocation:
            checks.append(
                pcb_return_via_allocation_survival(
                    prefix,
                    snapshot,
                    endpoints,
                    allocation_vias,
                    limits.maximum_endpoint_distance_nm,
                    limits.minimum_endpoint_via_count,
                    limits.endpoint_via_count_overrides,
                    limits.endpoint_distance_overrides_nm,
                    limits.require_same_net_endpoint_vias,
                )
            )
        if limits.endpoint_via_loss_count is not None:
            checks.append(
                pcb_return_via_multiple_loss(
                    prefix,
                    snapshot,
                    endpoints,
                    allocation_vias,
                    limits.maximum_endpoint_distance_nm,
                    limits.minimum_endpoint_via_count,
                    limits.endpoint_via_count_overrides,
                    limits.endpoint_distance_overrides_nm,
                    limits.require_same_net_endpoint_vias,
                    limits.endpoint_via_loss_count,
                )
            )
    if not vias:
        if checks:
            return tuple(checks)
        return (
            ElectricalCheck(
                id=prefix,
                status="NOT_RUN",
                detail="No native vias of the requested kind were observed on reviewed return copper.",
            ),
        )
    for via in vias:
        if limits.barrel_screen is not None:
            screen = limits.barrel_screen
            if screen.dc_loss_limit is not None:
                loss = screen.dc_loss_limit
                checks.append(
                    ElectricalCheck(
                        id=f"{prefix}/barrel-dc-loss/{via.id}",
                        status="PASS"
                        if loss.satisfied(
                            screen.area_nm2(via.drill_nm), screen.maximum_current_per_via_a
                        )
                        else "FAIL",
                        detail=(
                            f"Via {via.id}: uniform DC drop and loss at reviewed maximum "
                            f"{screen.maximum_current_per_via_a} A, resistivity "
                            f"{loss.maximum_resistivity_nanoohm_m} nΩ m and barrel length "
                            f"{loss.maximum_barrel_length_um} µm. Limits: "
                            f"{loss.maximum_drop_v} V, {loss.maximum_loss_w} W. "
                            f"Bound: {loss.measurement_text(screen.area_nm2(via.drill_nm), screen.maximum_current_per_via_a)}. "
                            f"Basis: {loss.basis}."
                        ),
                    )
                )
            if screen.maximum_current_density_a_per_mm2 is not None:
                checks.append(
                    ElectricalCheck(
                        id=f"{prefix}/barrel-current/{via.id}",
                        status="PASS" if screen.density_satisfied(via.drill_nm) else "FAIL",
                        detail=(
                            f"Via {via.id} drill {via.drill_nm} nm against reviewed per-via "
                            f"current {screen.maximum_current_per_via_a} A, minimum radial plating "
                            f"{screen.minimum_radial_plating_nm} nm, maximum bore reduction "
                            f"{screen.maximum_bore_reduction_nm} nm and uniform DC density limit "
                            f"{screen.maximum_current_density_a_per_mm2} A/mm². "
                            f"Bound: {screen.density_text(via.drill_nm)}. "
                            f"Basis: {screen.basis}; conditions: {screen.conditions}."
                        ),
                    )
                )
        failures: list[str] = []
        if limits.minimum_drill_nm is not None and via.drill_nm < limits.minimum_drill_nm:
            failures.append("drill below minimum")
        if limits.maximum_drill_nm is not None and via.drill_nm > limits.maximum_drill_nm:
            failures.append("drill above reviewed maximum")
        aspect = limits.aspect_limit
        if aspect is not None and not via_aspect_satisfied(
            via.drill_nm, aspect.drill_depth_um, aspect.maximum_ratio_milli
        ):
            failures.append("drill aspect ratio above reviewed maximum")
        if (
            limits.minimum_diameter_nm is not None
            or limits.maximum_diameter_nm is not None
            or limits.minimum_annular_width_nm is not None
        ) and not via.layer_widths:
            checks.append(
                ElectricalCheck(
                    id=f"{prefix}/{via.id}",
                    status="FAIL" if failures else "NOT_RUN",
                    detail=(
                        "Layer-specific native via widths are required for diameter and annular checks."
                        + (
                            f" Independent drill failures: {', '.join(failures)}."
                            if failures
                            else ""
                        )
                    ),
                )
            )
            continue
        minimum_diameter = min(
            (item.diameter_nm for item in via.layer_widths), default=via.diameter_nm
        )
        invalid = via.drill_nm >= minimum_diameter
        if invalid:
            failures.append("drill is at least the copper diameter")
        if limits.minimum_diameter_nm is not None and minimum_diameter < limits.minimum_diameter_nm:
            failures.append("diameter below minimum")
        maximum_diameter = max(
            (item.diameter_nm for item in via.layer_widths), default=via.diameter_nm
        )
        if limits.maximum_diameter_nm is not None and maximum_diameter > limits.maximum_diameter_nm:
            failures.append("diameter above reviewed maximum")
        radial_loss = limits.maximum_annular_radial_loss_nm or 0
        if limits.minimum_annular_width_nm is not None and (
            minimum_diameter - via.drill_nm - 2 * radial_loss < 2 * limits.minimum_annular_width_nm
        ):
            failures.append(
                "annular width after reviewed radial loss below minimum"
                if radial_loss
                else "nominal annular width below minimum"
            )
        checks.append(
            ElectricalCheck(
                id=f"{prefix}/{via.id}",
                status="FAIL" if failures else "PASS",
                detail=(
                    f"Via {via.id} ({via.kind}, {via.start_layer} to {via.end_layer}): "
                    f"layer diameter {minimum_diameter}–{maximum_diameter} nm, drill {via.drill_nm} nm, "
                    f"reviewed radial loss {radial_loss} nm; "
                    + (
                        f"reviewed depth {aspect.drill_depth_um} µm, maximum aspect "
                        f"{aspect.maximum_ratio_milli}/1000; "
                        if aspect is not None
                        else ""
                    )
                    + (", ".join(failures) if failures else "within reviewed nominal limits")
                    + "."
                ),
            )
        )
    return tuple(checks)
