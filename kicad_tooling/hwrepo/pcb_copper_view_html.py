"""Offline SVG rendering and inventory for shared native PCB copper groups."""

from __future__ import annotations

from collections.abc import Set as AbstractSet
from html import escape

from .pcb_copper_view_models import PcbCopperComponent, PcbCopperZoneIsland

COPPER_COMPONENT_STYLE = """
.component{border:1px solid #cbd5e1;border-radius:.6rem;padding:1rem;margin:1rem 0}
.copper-map{display:block;width:100%;height:min(65vh,600px);background:#f8fafc;border:1px solid #cbd5e1}
.legend{display:flex;gap:1rem;flex-wrap:wrap;padding:.5rem 0}
.legend i{display:inline-block;width:.8rem;height:.8rem;margin-right:.35rem;border:1px solid #111827}
details{margin-top:.75rem}summary{cursor:pointer;font-weight:650}
"""
_LAYER_PALETTE = ("#b45309", "#2563eb", "#15803d", "#9333ea", "#be123c", "#0f766e")
_MAX_INVENTORY_ROWS = 100


def _mm(value_nm: int) -> float:
    return value_nm / 1_000_000


def _point(point_nm: tuple[int, int]) -> tuple[float, float]:
    return _mm(point_nm[0]), -_mm(point_nm[1])


def _layer_colors(layers: AbstractSet[str]) -> dict[str, str]:
    ordered = sorted(layers, key=str.casefold)
    return {
        layer.casefold(): _LAYER_PALETTE[index % len(_LAYER_PALETTE)]
        for index, layer in enumerate(ordered)
    }


def _zone_path(zone: PcbCopperZoneIsland) -> str:
    rings = (zone.outline_nm, *zone.holes_nm)
    segments: list[str] = []
    for ring in rings:
        points = [_point(point) for point in ring]
        if not points:
            continue
        segments.append(f"M {points[0][0]:.6f} {points[0][1]:.6f}")
        segments.extend(f"L {x:.6f} {y:.6f}" for x, y in points[1:])
        segments.append("Z")
    return " ".join(segments)


def _component_svg(component: PcbCopperComponent) -> str:
    coordinates = [_point(pos) for pad in component.pads for pos in pad.positions_nm]
    for track in component.tracks:
        coordinates.extend((_point(track.start_nm), _point(track.end_nm)))
        if track.arc_mid_nm is not None:
            coordinates.append(_point(track.arc_mid_nm))
    coordinates.extend(_point((via.x_nm, via.y_nm)) for via in component.vias)
    for zone in component.zones:
        coordinates.extend(_point(pos) for pos in zone.outline_nm)
        coordinates.extend(_point(pos) for hole in zone.holes_nm for pos in hole)
    if not coordinates:
        return "<p>No native coordinates were retained for this copper group.</p>"
    min_x = min(pos[0] for pos in coordinates)
    max_x = max(pos[0] for pos in coordinates)
    min_y = min(pos[1] for pos in coordinates)
    max_y = max(pos[1] for pos in coordinates)
    padding = max((max_x - min_x) * 0.04, (max_y - min_y) * 0.04, 0.5)
    min_x, max_x = min_x - padding, max_x + padding
    min_y, max_y = min_y - padding, max_y + padding
    width, height = max(max_x - min_x, 1.0), max(max_y - min_y, 1.0)
    layers = {item.layer for item in component.tracks}
    layers.update(zone.layer for zone in component.zones)
    layers.update(layer for via in component.vias for layer in (via.start_layer, via.end_layer))
    colors = _layer_colors(layers)
    shapes: list[str] = []
    for zone in component.zones:
        color = colors[zone.layer.casefold()]
        shapes.append(
            f'<path d="{_zone_path(zone)}" fill="{color}" fill-opacity="0.12" '
            f'stroke="{color}" stroke-width="0.04" fill-rule="evenodd">'
            f"<title>{escape(zone.layer)} zone {escape(zone.name or zone.uuid)} "
            f"island {zone.island_index}</title></path>"
        )
    for track in component.tracks:
        color = colors[track.layer.casefold()]
        start, end = _point(track.start_nm), _point(track.end_nm)
        if track.arc_mid_nm is None:
            geometry = (
                f'<line x1="{start[0]:.6f}" y1="{start[1]:.6f}" '
                f'x2="{end[0]:.6f}" y2="{end[1]:.6f}" />'
            )
        else:
            middle = _point(track.arc_mid_nm)
            geometry = (
                f'<polyline points="{start[0]:.6f},{start[1]:.6f} '
                f'{middle[0]:.6f},{middle[1]:.6f} {end[0]:.6f},{end[1]:.6f}" />'
            )
        shapes.append(
            f'<g fill="none" stroke="{color}" stroke-width="{_mm(track.width_nm):.6f}" '
            f'stroke-linecap="round"><title>{escape(track.layer)} copper track '
            f"{escape(track.uuid)}; width {_mm(track.width_nm):.4f} mm</title>{geometry}</g>"
        )
    for via in component.vias:
        span = f"{via.start_layer} to {via.end_layer}"
        shapes.append(
            f'<circle cx="{_mm(via.x_nm):.6f}" cy="{-_mm(via.y_nm):.6f}" '
            f'r="{_mm(via.diameter_nm) / 2:.6f}" fill="#fff" stroke="#111827" '
            f'stroke-width="0.08"><title>{escape(via.kind)} via {escape(via.id)}; '
            f"{escape(span)}</title></circle>"
        )
    for pad in component.pads:
        for x_nm, y_nm in pad.positions_nm:
            shapes.append(
                f'<circle cx="{_mm(x_nm):.6f}" cy="{-_mm(y_nm):.6f}" r="0.12" '
                f'fill="#fff" stroke="#111827" stroke-width="0.07">'
                f"<title>Native center of pad {escape(pad.pad)}; "
                f"{escape(pad.net or 'no net')}; DNP={str(pad.dnp).lower()}</title></circle>"
            )
    legend = " ".join(
        f'<span><i style="background:{colors[layer.casefold()]}"></i>{escape(layer)}</span>'
        for layer in sorted(layers, key=str.casefold)
    )
    return (
        f'<svg class="copper-map" viewBox="{min_x:.6f} {min_y:.6f} '
        f'{width:.6f} {height:.6f}" role="img" '
        f'aria-label="Native PCB copper group {escape(component.id)}">'
        f'<g transform="scale(1,-1)">{"".join(shapes)}</g></svg><div class="legend">{legend}</div>'
    )


def render_copper_component_section(component: PcbCopperComponent) -> str:
    """Render a layer-aware copper group and a bounded retained object inventory."""
    pad_rows = "".join(
        "<tr>"
        f"<td>{escape(item.pad)}</td><td>{escape(item.net or '—')}</td>"
        f"<td>{escape(item.footprint)}</td><td>{'Yes' if item.dnp else 'No'}</td></tr>"
        for item in component.pads[:_MAX_INVENTORY_ROWS]
    )
    track_rows = "".join(
        "<tr>"
        f"<td>{escape(item.layer)}</td><td>{escape(item.uuid)}</td>"
        f"<td>{_mm(item.width_nm):.4f} mm</td><td>{escape(item.geometry_kind or 'segment')}</td></tr>"
        for item in component.tracks[:_MAX_INVENTORY_ROWS]
    )
    via_rows = "".join(
        "<tr>"
        f"<td>{escape(item.kind)}</td><td>{escape(item.id)}</td>"
        f"<td>{escape(item.start_layer)} → {escape(item.end_layer)}</td><td>{item.multiplicity}</td></tr>"
        for item in component.vias[:_MAX_INVENTORY_ROWS]
    )
    zone_rows = "".join(
        "<tr>"
        f"<td>{escape(item.layer)}</td><td>{escape(item.name or item.uuid)}</td>"
        f"<td>{item.island_index}</td><td>{escape(item.net or '—')}</td></tr>"
        for item in component.zones[:_MAX_INVENTORY_ROWS]
    )
    inventory = (
        "<details><summary>Native object inventory</summary>"
        "<h4>Pads in native component</h4><table><thead><tr><th>Pad</th><th>Net</th>"
        "<th>Footprint</th><th>DNP</th></tr></thead>"
        f"<tbody>{pad_rows}</tbody></table><h4>Tracks</h4><table><thead><tr>"
        "<th>Layer</th><th>UUID</th><th>Width</th><th>Kind</th></tr></thead>"
        f"<tbody>{track_rows}</tbody></table><h4>Vias</h4><table><thead><tr>"
        "<th>Kind</th><th>Identity</th><th>Layer span</th><th>Multiplicity</th></tr></thead>"
        f"<tbody>{via_rows}</tbody></table><h4>Filled copper islands</h4>"
        "<table><thead><tr><th>Layer</th><th>Zone</th><th>Island</th><th>Net</th></tr></thead>"
        f"<tbody>{zone_rows}</tbody></table></details>"
    )
    return (
        f'<section class="component"><h3>{escape(component.id)}</h3>'
        f"{_component_svg(component)}{inventory}</section>"
    )
