"""Tooling-owned synthetic Gerbers for outer mask and paste apertures."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Literal

ApertureKind = Literal["mask", "paste"]


def write_aperture_layer(
    fabrication: Path,
    side: Literal["top", "bottom"],
    aperture: ApertureKind,
    contacts: tuple[tuple[int, int], ...],
    diameter_mm: float = 1.0,
) -> Path:
    """Write a minimal polarity-declared layer with centered aperture flashes."""
    if side not in {"top", "bottom"}:
        raise ValueError("outer aperture side must be top or bottom")
    if aperture not in {"mask", "paste"}:
        raise ValueError("outer aperture type must be mask or paste")
    if not math.isfinite(diameter_mm) or diameter_mm <= 0:
        raise ValueError("aperture diameter must be a positive finite millimeter value")
    title = "Top" if side == "top" else "Bot"
    suffix = "Mask" if aperture == "mask" else "Paste"
    function = "Soldermask" if aperture == "mask" else "Paste"
    polarity = "Negative" if aperture == "mask" else "Positive"
    layer = f"{'F' if side == 'top' else 'B'}.{suffix}"
    commands = "".join(f"X{x_nm}Y{y_nm}D03*\n" for x_nm, y_nm in contacts)
    path = fabrication / f"board-{layer.replace('.', '_')}.gbr"
    path.write_text(
        f"%TF.FileFunction,{function},{title}*%\n"
        f"%TF.FilePolarity,{polarity}*%\n"
        f"%FSLAX46Y46*%\n%MOMM*%\n%LPD*%\n%ADD10C,{diameter_mm:.6f}*%\n"
        f"D10*\n{commands}M02*\n",
        encoding="utf-8",
    )
    return path


def remove_aperture(path: Path, x_nm: int, y_nm: int) -> None:
    """Remove exactly one synthetic mask or paste flash at the given source center."""
    text = path.read_text(encoding="utf-8")
    command = f"X{x_nm}Y{y_nm}D03*\n"
    if text.count(command) != 1:
        raise AssertionError(f"expected one aperture command {command!r}")
    path.write_text(text.replace(command, "", 1), encoding="utf-8")
