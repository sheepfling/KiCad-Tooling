"""Render a bounded offline trace with explicitly authored envelope lines."""

from __future__ import annotations

from decimal import Decimal
from html import escape


def render_measured_envelope_plot(
    quantity: str,
    unit: str,
    times: tuple[Decimal, ...],
    values: tuple[Decimal, ...],
    minimum_limit: Decimal | None,
    maximum_limit: Decimal | None,
) -> str:
    """Plot verified samples and optional exact limits using display-only coordinates."""
    if not times or not values:
        return '<p class="muted">No verified retained samples are available to plot.</p>'
    bounds = [*values]
    bounds.extend(value for value in (minimum_limit, maximum_limit) if value is not None)
    minimum, maximum = min(bounds), max(bounds)
    span = maximum - minimum or Decimal(1)
    padding = span * Decimal("0.08")
    floor, ceiling = minimum - padding, maximum + padding
    time_span = times[-1] - times[0]
    unit_text = escape(unit or "unknown unit")

    def x(value: Decimal) -> float:
        offset = Decimal("0.5") if time_span == 0 else (value - times[0]) / time_span
        return 70 + 790 * float(offset)

    def y(value: Decimal) -> float:
        return 280 - 235 * float((value - floor) / (ceiling - floor))

    marks: list[str] = []
    if len(values) <= 2000:
        points = " ".join(
            f"{x(time):.2f},{y(value):.2f}" for time, value in zip(times, values, strict=True)
        )
        marks.append(
            f'<polyline points="{points}" fill="none" stroke="#186a8a" stroke-width="1.7"/>'
        )
    else:
        bucket = (len(values) + 899) // 900
        for start in range(0, len(values), bucket):
            section = values[start : start + bucket]
            center = x(times[start + len(section) // 2])
            marks.append(
                f'<line x1="{center:.2f}" x2="{center:.2f}" y1="{y(min(section)):.2f}" '
                f'y2="{y(max(section)):.2f}" stroke="#186a8a" stroke-width="1.4"/>'
            )
    for label, value in (("Minimum", minimum_limit), ("Maximum", maximum_limit)):
        if value is not None:
            position = y(value)
            marks.append(
                f'<line x1="70" x2="860" y1="{position:.2f}" y2="{position:.2f}" '
                'stroke="#ad4c37" stroke-width="1.5" stroke-dasharray="7 5"/>'
                f'<text x="75" y="{position - 5:.2f}" fill="#873a2b" font-size="12">'
                f"Authored {label}: {escape(str(value))} {unit_text}</text>"
            )
    label = escape(quantity)
    return (
        f'<svg role="img" aria-label="Measured {label} and authored limit lines" '
        'viewBox="0 0 910 330" xmlns="http://www.w3.org/2000/svg">'
        '<rect x="0" y="0" width="910" height="330" fill="#fff"/>'
        '<path d="M70 35 V280 H860" fill="none" stroke="#657785"/>'
        + "".join(marks)
        + f'<text x="68" y="305" font-size="12">{escape(str(times[0]))} s</text>'
        + f'<text x="860" y="305" text-anchor="end" font-size="12">{escape(str(times[-1]))} s</text>'
        + f'<text x="10" y="44" font-size="12">{escape(str(ceiling))} {unit_text}</text>'
        + f'<text x="10" y="280" font-size="12">{escape(str(floor))} {unit_text}</text>'
        + "</svg>"
    )
