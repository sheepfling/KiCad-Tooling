"""Compare authored power-path spans with source-bound native PCB copper."""

from __future__ import annotations

from .contract_coach import pinned_image
from .electrical_report_models import ElectricalCheck
from .netlist_contract_models import NetlistContract
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_pad_union_find import PcbPadUnionFind
from .pcb_return_path_ambiguity import ambiguous_return_components
from .power_path_models import PowerPathMap, PowerPathRequirement
from .power_paths import power_path_mismatches


def power_copper_requested(mapping: PowerPathMap | None) -> bool:
    """Return whether any path explicitly requires PCB evidence."""
    return mapping is not None and any(path.require_pcb_copper for path in mapping.paths)


def _spans(path: PowerPathRequirement) -> tuple[tuple[str, str, str, str, str], ...]:
    left = (path.start.pin, path.start.footprint)
    spans: list[tuple[str, str, str, str, str]] = []
    for element in path.elements:
        spans.append((left[0], left[1], element.side_a_pin, element.footprint, element.side_a_net))
        left = (element.side_b_pin, element.footprint)
    spans.append((left[0], left[1], path.end.pin, path.end.footprint, path.end.net))
    return tuple(spans)


def power_path_copper_checks(
    mapping: PowerPathMap,
    observed: NetlistContract | None,
    snapshot: PcbConnectivitySnapshot | None,
    *,
    board_sha256: str,
    kicad_version: str,
    image: str,
    probe_sha256: str,
) -> tuple[ElectricalCheck, ...]:
    """Check same-net copper spans between components without joining component pins."""
    paths = tuple(path for path in mapping.paths if path.require_pcb_copper)
    if not paths:
        return ()
    try:
        image_matches = snapshot is not None and snapshot.image == pinned_image(image)
    except ValueError:
        image_matches = False
    valid = (
        snapshot is not None
        and snapshot.board_sha256 == board_sha256
        and snapshot.kicad_version == kicad_version
        and kicad_version.startswith("10.")
        and image_matches
        and snapshot.probe_sha256 == probe_sha256
        and snapshot.zones_refilled
    )
    if not valid or snapshot is None or observed is None:
        return (
            ElectricalCheck(
                id="power-path-copper/evidence",
                status="NOT_RUN",
                detail="Source-matched native PCB and schematic evidence is required.",
            ),
        )
    selected = mapping.model_copy(update={"paths": paths})
    mismatches = {item.path_id for item in power_path_mismatches(selected, observed)}
    pads = {pad.pad.casefold(): pad for pad in snapshot.pads}
    copper = PcbPadUnionFind(snapshot.pads)
    checks: list[ElectricalCheck] = []
    for path in paths:
        if path.id in mismatches:
            checks.append(
                ElectricalCheck(
                    id=f"power-path-copper/{path.id}/schematic",
                    status="FAIL",
                    detail="The authored path does not match the native schematic. Resolve it before evaluating copper.",
                )
            )
            continue
        for index, (first, first_fp, second, second_fp, net) in enumerate(_spans(path)):
            a, b = pads.get(first.casefold()), pads.get(second.casefold())
            assigned = (
                a is not None
                and b is not None
                and a.net == b.net == net
                and a.footprint == first_fp
                and b.footprint == second_fp
                and not a.dnp
                and not b.dnp
            )
            ambiguous = ambiguous_return_components(snapshot, copper, (first, second))
            connected = bool(copper.find(first)) and copper.find(first) == copper.find(second)
            status = (
                "FAIL"
                if not assigned
                else "NOT_RUN"
                if ambiguous
                else "PASS"
                if connected
                else "FAIL"
            )
            checks.append(
                ElectricalCheck(
                    id=f"power-path-copper/{path.id}/span/{index}",
                    status=status,
                    detail=(
                        f"{first} and {second} share native copper on {net}."
                        if status == "PASS"
                        else f"{first} and {second} have ambiguous physical pad identities: {', '.join(ambiguous)}."
                        if status == "NOT_RUN"
                        else f"{first} and {second} do not establish the required fitted pad assignments and copper on {net}."
                    ),
                )
            )
    return tuple(checks)
