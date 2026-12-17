"""Read signed KiCad paste ratios and resolve pad/footprint overrides."""

from decimal import Decimal, InvalidOperation

from .kicad_sexpr import SExprSpan, sexpr_leaf_scalar
from .pcb_aperture_source import aperture_settings


def _ratio(source: str, node: SExprSpan, field: str) -> int | None:
    value = sexpr_leaf_scalar(source, node, field, allow_quoted=False)
    if value is None:
        return None
    try:
        ppm = Decimal(value) * 1_000_000
    except InvalidOperation as exc:
        raise ValueError("Paste ratio must be a finite decimal") from exc
    if not ppm.is_finite() or ppm != ppm.to_integral_value():
        raise ValueError("Paste ratio must be finite with integer-ppm precision")
    return int(ppm)


def paste_ratio_settings(source: str) -> tuple[int | None, tuple[tuple[str, int, str], ...]]:
    """Return board ratio and effective explicit overrides, including zero."""
    return aperture_settings(
        source, "pad_to_paste_clearance_ratio", "solder_paste_margin_ratio", _ratio
    )
