"""Readable evidence for reviewed resistor stress bounds."""

from fractions import Fraction

from .rating_utilization import finite_fraction_display
from .resistor_tolerance_models import ResistorTolerance


def resistor_stress_summary(
    bounds: tuple[tuple[str, Fraction | None, bool], ...],
    tolerances: tuple[ResistorTolerance, ...],
    *,
    quantity: str,
) -> str:
    """Show computed bounds and reviewed allowances without implying measured stress."""
    if quantity not in ("voltage", "power", "current"):
        raise ValueError("Unknown resistor stress quantity")
    reviewed = {item.reference.casefold(): item for item in tolerances}
    rows: list[str] = []
    for reference, upper, _ in bounds:
        item = reviewed.get(reference.casefold())
        if quantity == "voltage":
            allowance = item.allowable_voltage_v if item is not None else None
            unit = "V"
        elif quantity == "current":
            allowance = item.allowable_current_a if item is not None else None
            unit = "A"
        else:
            allowance = item.allowable_power_w if item is not None else None
            unit = "W"
        display = finite_fraction_display(upper) if upper is not None else None
        if upper is None:
            bound_text = "unresolved"
        elif display is None:
            bound_text = f"beyond report range {unit}"
        else:
            bound_text = f"{display:g} {unit}"
        limit_text = f"{allowance:g} {unit}" if allowance is not None else "missing"
        rows.append(f"{reference} upper {bound_text}, allowance {limit_text}")
    return f"DC {quantity} bounds [{'; '.join(rows)}]" if rows else ""
