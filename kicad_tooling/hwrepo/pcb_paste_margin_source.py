"""Read signed absolute KiCad solder-paste margins."""

from .pcb_aperture_source import aperture_settings, signed_aperture_nm


def paste_margin_settings(source: str) -> tuple[int | None, tuple[tuple[str, int, str], ...]]:
    """Read the board setting and effective explicit local margins."""
    return aperture_settings(
        source, "pad_to_paste_clearance", "solder_paste_margin", signed_aperture_nm
    )
