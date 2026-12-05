"""Source-bound analysis of exported copper connectivity and IPC-D-356 contacts."""

from __future__ import annotations

import hashlib
from pathlib import Path

from .fabrication_artwork import (
    Contact,
    UnsupportedFabricationFormat,
    classify_copper_files,
    parse_gerber,
    parse_ipc356,
)
from .fabrication_connectivity_apertures import evaluate_fabrication_apertures
from .fabrication_connectivity_findings import make_connectivity_finding as _finding
from .fabrication_connectivity_land_findings import (
    resolve_chamfered_land_geometry_coverage,
    source_land_flash_findings,
)
from .fabrication_connectivity_models import (
    FabricationConnectivityDrillEvidence,
    FabricationConnectivityFinding,
    FabricationConnectivityLandCoverageEvidence,
    FabricationConnectivitySettings,
    FabricationConnectivitySummary,
    RasterCheckState,
)
from .fabrication_contact_chamfer import (
    review_chamfered_land_outlines,
    source_chamfered_land_requirements,
)
from .fabrication_contact_geometry import (
    require_ipc356_source_pad_coordinates,
    require_ipc356_source_pad_dimensions,
)
from .fabrication_contact_inventory import require_ipc356_source_pad_inventory
from .fabrication_contact_land import source_land_assessment
from .fabrication_contact_layers import (
    require_ipc356_source_pad_access_codes,
    require_ipc356_source_pad_layers,
)
from .fabrication_contact_source import source_component_pads
from .fabrication_drill_binding import UnboundDrillHit, require_excellon_source_drills
from .fabrication_drill_files import drill_file_function, drill_file_is_plated
from .fabrication_excellon import DrillHit, parse_excellon
from .fabrication_via_binding import (
    require_ipc356_source_via_access_codes,
    require_ipc356_source_via_geometry,
    source_board_vias,
)
from .kicad_sexpr import sexpr_atoms, sexpr_children, sexpr_nodes, sexpr_root
from .pcb_board_net_inventory import pcb_board_net_names


def _source_copper_layers(board_text: str) -> tuple[str, ...]:
    root = sexpr_root(board_text, "kicad_pcb")
    layers = sexpr_nodes(board_text, root, "layers")
    if len(layers) != 1:
        raise UnsupportedFabricationFormat("board source has no unique copper-layer stack")
    copper_layers = tuple(
        atoms[1]
        for child in sexpr_children(board_text, layers[0].start + 1, layers[0].end - 1)
        if len(atoms := sexpr_atoms(board_text, child)) >= 3
        and atoms[2] == "signal"
        and atoms[1].casefold().endswith(".cu")
    )
    if (
        len(copper_layers) < 2
        or copper_layers[0].casefold() != "f.cu"
        or copper_layers[-1].casefold() != "b.cu"
        or tuple(layer.casefold() for layer in copper_layers[1:-1])
        != tuple(f"in{index}.cu" for index in range(1, len(copper_layers) - 1))
        or len({layer.casefold() for layer in copper_layers}) != len(copper_layers)
    ):
        raise UnsupportedFabricationFormat(
            "source board copper stack must run from F.Cu through consecutively numbered inner layers to B.Cu"
        )
    return copper_layers


def _require_full_span_plated_features(board_text: str, copper_layers: tuple[str, ...]) -> None:
    root = sexpr_root(board_text, "kicad_pcb")
    outer = (copper_layers[0].casefold(), copper_layers[-1].casefold())
    for via in sexpr_nodes(board_text, root, "via"):
        layer_nodes = sexpr_nodes(board_text, via, "layers")
        if len(layer_nodes) != 1:
            raise UnsupportedFabricationFormat("plated via has no unique layer span")
        span = tuple(value.casefold() for value in sexpr_atoms(board_text, layer_nodes[0])[1:])
        if span != outer:
            raise UnsupportedFabricationFormat(
                "fabrication connectivity supports only full-stack plated through vias"
            )
    for footprint in sexpr_nodes(board_text, root, "footprint"):
        for pad in sexpr_nodes(board_text, footprint, "pad"):
            atoms = sexpr_atoms(board_text, pad)
            if len(atoms) < 3 or atoms[2] != "thru_hole":
                continue
            layer_nodes = sexpr_nodes(board_text, pad, "layers")
            if len(layer_nodes) != 1:
                raise UnsupportedFabricationFormat("plated through pad has no unique layer set")
            pad_layers = {value.casefold() for value in sexpr_atoms(board_text, layer_nodes[0])[1:]}
            if (
                "*.cu" not in pad_layers
                and not {layer.casefold() for layer in copper_layers} <= pad_layers
            ):
                raise UnsupportedFabricationFormat(
                    "fabrication connectivity supports only full-stack plated through pads"
                )


def _require_full_stack_drill_file(
    path: Path, function: tuple[str, ...] | None, copper_layers: tuple[str, ...]
) -> None:
    if function is None:
        raise UnsupportedFabricationFormat(
            f"plated drill file has no explicit layer span: {path.name}"
        )
    if len(function) < 4 or function[0] != "plated" or function[3] != "pth":
        raise UnsupportedFabricationFormat(
            f"plated drill file has an unsupported FileFunction: {path.name}"
        )
    try:
        first_layer, last_layer = int(function[1]), int(function[2])
    except ValueError as exc:
        raise UnsupportedFabricationFormat(
            f"plated drill file has a malformed layer span: {path.name}"
        ) from exc
    if (first_layer, last_layer) != (1, len(copper_layers)):
        raise UnsupportedFabricationFormat(
            f"plated drill file does not declare the full source copper stack: {path.name}"
        )
    suffix = set(function[4:])
    if suffix & {"blind", "buried"}:
        raise UnsupportedFabricationFormat(
            f"plated drill file declares blind or buried holes outside the supported full-stack span: {path.name}"
        )
    if suffix - {"drill", "route", "mixed"}:
        raise UnsupportedFabricationFormat(
            f"plated drill file has an unsupported FileFunction suffix: {path.name}"
        )


def _require_supported_board(board_text: str, contacts: tuple[Contact, ...]) -> tuple[str, ...]:
    copper_layers = _source_copper_layers(board_text)
    _require_full_span_plated_features(board_text, copper_layers)
    net_names = pcb_board_net_names(board_text)
    if net_names is None:
        raise UnsupportedFabricationFormat("board source has an incomplete named-net inventory")
    if any(len(name) > 14 for name in net_names):
        raise UnsupportedFabricationFormat("IPC-D-356 net-name width is too short for board nets")
    declared = set(net_names)
    if any(
        contact.net not in declared and not contact.net.startswith("N/C:") for contact in contacts
    ):
        raise UnsupportedFabricationFormat("IPC-D-356 net names do not match the board source")
    return copper_layers


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _unbound_drill_findings(
    hits: tuple[UnboundDrillHit, ...],
) -> tuple[FabricationConnectivityFinding, ...]:
    """Group identical artifact-only hits and give them stable physical fingerprints."""
    grouped: dict[tuple[str, int, int, int, bool, int, int], int] = {}
    for item in hits:
        hit = item.hit
        start_x_nm = round(hit.x_mm * 1_000_000)
        start_y_nm = round(-hit.y_mm * 1_000_000)
        end_x_nm = end_y_nm = 0
        has_end = hit.end_mm is not None
        if hit.end_mm is not None:
            end_x_nm = round(hit.end_mm[0] * 1_000_000)
            end_y_nm = round(-hit.end_mm[1] * 1_000_000)
            if (end_x_nm, end_y_nm) < (start_x_nm, start_y_nm):
                start_x_nm, start_y_nm, end_x_nm, end_y_nm = (
                    end_x_nm,
                    end_y_nm,
                    start_x_nm,
                    start_y_nm,
                )
        key = (
            item.plating,
            start_x_nm,
            start_y_nm,
            round(hit.diameter_mm * 1_000_000),
            has_end,
            end_x_nm,
            end_y_nm,
        )
        grouped[key] = grouped.get(key, 0) + 1

    findings: list[FabricationConnectivityFinding] = []
    for key, multiplicity in sorted(grouped.items()):
        plating, start_x_nm, start_y_nm, diameter_nm, has_end, end_x_nm, end_y_nm = key
        start = (start_x_nm / 1_000_000, start_y_nm / 1_000_000)
        end = (end_x_nm / 1_000_000, end_y_nm / 1_000_000) if has_end else None
        evidence = FabricationConnectivityDrillEvidence(
            plating=plating,  # type: ignore[arg-type]
            start_mm=start,
            end_mm=end,
            diameter_mm=diameter_nm / 1_000_000,
            multiplicity=multiplicity,
        )
        center = (
            (start[0] + (end[0] if end is not None else start[0])) / 2,
            (start[1] + (end[1] if end is not None else start[1])) / 2,
        )
        findings.append(_finding("UNBOUND_DRILL_HIT", (), location=center, drill_evidence=evidence))
    return tuple(findings)


def _source_inputs(fabrication_dir: Path) -> tuple[tuple[Path, ...], Path, tuple[Path, ...]]:
    gerbers = tuple(sorted(fabrication_dir.glob("*.gbr")))
    drill_files = tuple(sorted(fabrication_dir.glob("*.drl")))
    ipc = fabrication_dir / "board.d356"
    if not gerbers:
        raise UnsupportedFabricationFormat("no exported Gerber copper files found")
    if not ipc.is_file():
        raise UnsupportedFabricationFormat("the configured IPC-D-356 artifact is missing")
    return gerbers, ipc, drill_files


def analyze_fabrication_connectivity(
    board_path: Path,
    fabrication_dir: Path,
    settings: FabricationConnectivitySettings,
) -> FabricationConnectivitySummary:
    """Compare supported exported copper with IPC-D-356 without inferring intent."""
    board_bytes = board_path.read_bytes()
    board_hash = _digest(board_bytes)
    reasons: list[str] = []
    findings: list[FabricationConnectivityFinding] = []
    raster_phase_check: RasterCheckState = (
        "unavailable" if settings.check_raster_phase_stability else "disabled"
    )
    raster_resolution_check: RasterCheckState = (
        "unavailable" if settings.check_raster_resolution_stability else "disabled"
    )
    solder_mask_aperture_coverage = (
        "unavailable" if settings.check_solder_mask_aperture_coverage else "disabled"
    )
    solder_mask_apertures_checked = 0
    solder_mask_apertures_unreviewed = 0
    mask_aperture_minimum_coverage = (
        "unavailable" if settings.mask_aperture_minimums else "disabled"
    )
    mask_aperture_minimums_checked = 0
    mask_aperture_minimums_unreviewed = len(settings.mask_aperture_minimums)
    solder_paste_aperture_coverage = (
        "unavailable" if settings.check_solder_paste_aperture_coverage else "disabled"
    )
    solder_paste_apertures_checked = 0
    solder_paste_apertures_unreviewed = 0
    paste_aperture_minimum_coverage = (
        "unavailable" if settings.paste_aperture_minimums else "disabled"
    )
    paste_aperture_minimums_checked = 0
    paste_aperture_minimums_unreviewed = len(settings.paste_aperture_minimums)
    try:
        board_text = board_bytes.decode("utf-8")
        gerber_paths, ipc_path, drill_paths = _source_inputs(fabrication_dir)
        contacts = parse_ipc356(ipc_path.read_text(encoding="utf-8", errors="replace"))
        copper_layers = _require_supported_board(board_text, contacts)
        source_pads = source_component_pads(board_text)
        require_ipc356_source_pad_inventory(source_pads, contacts)
        require_ipc356_source_pad_coordinates(source_pads, contacts)
        require_ipc356_source_pad_dimensions(source_pads, contacts)
        require_ipc356_source_pad_access_codes(source_pads, contacts, len(copper_layers))
        require_ipc356_source_pad_layers(source_pads, contacts)
        source_vias = source_board_vias(board_text)
        require_ipc356_source_via_geometry(source_vias, contacts)
        require_ipc356_source_via_access_codes(source_vias, contacts)
        land_assessment = source_land_assessment(source_pads, source_vias)
        chamfered_land_requirements = source_chamfered_land_requirements(source_pads)
        for unreviewed in land_assessment.unreviewed:
            location = (unreviewed.x_nm / 1_000_000, unreviewed.y_nm / 1_000_000)
            findings.append(
                _finding(
                    "SOURCE_LAND_GEOMETRY_UNREVIEWED",
                    (unreviewed.contact,),
                    unreviewed.net,
                    location,
                    land_coverage_evidence=FabricationConnectivityLandCoverageEvidence(
                        reason=unreviewed.reason,
                        pad_shape=unreviewed.pad_shape,
                        contact_layer=unreviewed.contact_layer,
                        size_x_nm=unreviewed.size_x_nm,
                        size_y_nm=unreviewed.size_y_nm,
                        rotation_mdeg=unreviewed.rotation_mdeg,
                    ),
                )
            )
        copper_paths = classify_copper_files(gerber_paths, copper_layers)
        layers = tuple(parse_gerber(path, layer) for path, layer in copper_paths)
        findings = resolve_chamfered_land_geometry_coverage(
            findings,
            review_chamfered_land_outlines(layers, chamfered_land_requirements),
        )
        aperture_review = evaluate_fabrication_apertures(
            gerber_paths,
            source_pads,
            check_mask=settings.check_solder_mask_aperture_coverage,
            check_paste=settings.check_solder_paste_aperture_coverage,
            mask_minimums=settings.mask_aperture_minimums,
            paste_minimums=settings.paste_aperture_minimums,
        )
        solder_mask_aperture_coverage = aperture_review.mask_coverage
        solder_mask_apertures_checked = aperture_review.mask_checked
        solder_mask_apertures_unreviewed = aperture_review.mask_unreviewed
        mask_aperture_minimum_coverage = aperture_review.mask_minimum_coverage
        mask_aperture_minimums_checked = aperture_review.mask_minimums_checked
        mask_aperture_minimums_unreviewed = aperture_review.mask_minimums_unreviewed
        solder_paste_aperture_coverage = aperture_review.paste_coverage
        solder_paste_apertures_checked = aperture_review.paste_checked
        solder_paste_apertures_unreviewed = aperture_review.paste_unreviewed
        paste_aperture_minimum_coverage = aperture_review.paste_minimum_coverage
        paste_aperture_minimums_checked = aperture_review.paste_minimums_checked
        paste_aperture_minimums_unreviewed = aperture_review.paste_minimums_unreviewed
        findings.extend(aperture_review.findings)
        reasons.extend(aperture_review.unsupported_reasons)
        plated: list[DrillHit] = []
        nonplated: list[DrillHit] = []
        for path in drill_paths:
            if drill_file_is_plated(path):
                _require_full_stack_drill_file(path, drill_file_function(path), copper_layers)
                plated.extend(parse_excellon(path.read_text(encoding="utf-8", errors="replace")))
            else:
                nonplated.extend(parse_excellon(path.read_text(encoding="utf-8", errors="replace")))
        unbound_drills = require_excellon_source_drills(
            source_pads,
            source_vias,
            tuple(plated),
            tuple(nonplated),
        )
        findings.extend(_unbound_drill_findings(unbound_drills))
        try:
            from .fabrication_connectivity_raster import RASTER_ALTERNATE_PHASES, analyze_raster
            from .fabrication_connectivity_resolution import different_raster_contact_partitions
        except ImportError as exc:
            raise UnsupportedFabricationFormat(
                "install the optional fabrication-connectivity dependencies to enable analysis"
            ) from exc
        raster = analyze_raster(
            layers,
            contacts,
            tuple(plated),
            settings.pixel_density,
        )
        findings.extend(
            source_land_flash_findings(
                layers,
                land_assessment.requirements,
                chamfered_land_requirements,
                raster.assignments,
            )
        )
        for assignment in raster.assignments:
            if (
                assignment.contact.layer == "through"
                and assignment.components
                and assignment.missing_layers
            ):
                findings.append(
                    _finding(
                        "LAYER_COPPER_MISSING",
                        (assignment.contact.label,),
                        assignment.contact.net,
                        missing_layers=assignment.missing_layers,
                    )
                )
        if settings.check_raster_phase_stability:
            for phase in RASTER_ALTERNATE_PHASES:
                phase_raster = analyze_raster(
                    layers,
                    contacts,
                    tuple(plated),
                    settings.pixel_density,
                    phase,
                )
                changed_contacts = different_raster_contact_partitions(raster, phase_raster)
                if changed_contacts:
                    findings.append(
                        _finding("RASTER_SENSITIVE", changed_contacts, raster_phase=phase)
                    )
            raster_phase_check = "checked"
        if settings.check_raster_resolution_stability:
            comparison_densities = tuple(
                density for density in (50, 100) if density > settings.pixel_density
            )
            if not comparison_densities:
                reasons.append(
                    "raster resolution stability check has no supported density above 100 px/mm"
                )
            else:
                raster_resolution_check = "checked"
                for density in comparison_densities:
                    try:
                        comparison_raster = analyze_raster(
                            layers,
                            contacts,
                            tuple(plated),
                            density,
                        )
                    except ValueError as exc:
                        raster_resolution_check = "unavailable"
                        reasons.append(
                            f"raster resolution stability check is unavailable at {density} px/mm: {exc}"
                        )
                        break
                    changed_contacts = different_raster_contact_partitions(
                        raster, comparison_raster
                    )
                    if changed_contacts:
                        findings.append(
                            _finding(
                                "RASTER_RESOLUTION_SENSITIVE",
                                changed_contacts,
                                raster_density=density,
                            )
                        )
        for net, endpoints in raster.opens:
            findings.append(_finding("OPEN", endpoints, net))
        for endpoints in raster.shorts:
            findings.append(_finding("SHORT", endpoints))
        for contact in raster.no_copper:
            findings.append(
                _finding(
                    "NO_COPPER",
                    (contact.label,),
                    contact.net,
                    (contact.x_mm, contact.y_mm),
                )
            )
        for contact in raster.no_drill:
            findings.append(
                _finding(
                    "NO_DRILL",
                    (contact.label,),
                    contact.net,
                    (contact.x_mm, contact.y_mm),
                )
            )
    except (OSError, UnicodeError, UnsupportedFabricationFormat, ValueError) as exc:
        reasons.append(str(exc))

    try:
        gerber_paths, ipc_path, drill_paths = _source_inputs(fabrication_dir)
        inputs = (*gerber_paths, *drill_paths, ipc_path)
    except (OSError, UnsupportedFabricationFormat):
        inputs = ()
    artifact_hashes = {
        (Path("fabrication") / path.name).as_posix(): _digest(path.read_bytes())
        for path in inputs
        if path.is_file()
    }

    fingerprinted = {finding.fingerprint: finding for finding in findings}
    ignore_map = {item.fingerprint: item for item in settings.ignores}
    ignored = tuple(fingerprinted[key] for key in sorted(fingerprinted.keys() & ignore_map.keys()))
    active = tuple(fingerprinted[key] for key in sorted(fingerprinted.keys() - ignore_map.keys()))
    stale = tuple(sorted(ignore_map.keys() - fingerprinted.keys()))
    if reasons:
        status = "UNSUPPORTED"
    elif stale or (active and settings.mode == "block"):
        status = "FAIL"
    elif active:
        status = "REVIEW"
    else:
        status = "PASS"
    return FabricationConnectivitySummary(
        status=status,
        board_sha256=board_hash,
        artifact_sha256=artifact_hashes,
        pixel_density=settings.pixel_density,
        raster_phase_check=raster_phase_check,
        raster_resolution_check=raster_resolution_check,
        solder_mask_aperture_coverage=solder_mask_aperture_coverage,  # type: ignore[arg-type]
        solder_mask_apertures_checked=solder_mask_apertures_checked,
        solder_mask_apertures_unreviewed=solder_mask_apertures_unreviewed,
        mask_aperture_minimum_coverage=mask_aperture_minimum_coverage,  # type: ignore[arg-type]
        mask_aperture_minimums_declared=len(settings.mask_aperture_minimums),
        mask_aperture_minimums_checked=mask_aperture_minimums_checked,
        mask_aperture_minimums_unreviewed=mask_aperture_minimums_unreviewed,
        solder_paste_aperture_coverage=solder_paste_aperture_coverage,  # type: ignore[arg-type]
        solder_paste_apertures_checked=solder_paste_apertures_checked,
        solder_paste_apertures_unreviewed=solder_paste_apertures_unreviewed,
        paste_aperture_minimum_coverage=paste_aperture_minimum_coverage,  # type: ignore[arg-type]
        paste_aperture_minimums_declared=len(settings.paste_aperture_minimums),
        paste_aperture_minimums_checked=paste_aperture_minimums_checked,
        paste_aperture_minimums_unreviewed=paste_aperture_minimums_unreviewed,
        findings=active,
        ignored_findings=ignored,
        stale_ignore_fingerprints=stale,
        unsupported_reasons=tuple(reasons),
    )
