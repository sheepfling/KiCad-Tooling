"""Tooling-owned synthetic Gerbers for outer mask and paste apertures."""

from __future__ import annotations

import math
import re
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


def shrink_native_circle_flash_aperture(
    text: str,
    x_mm: float,
    y_mm: float,
    *,
    expected_diameter_mm: float,
    replacement_diameter_mm: float = 0.3,
) -> str:
    """Shrink one exact native Gerber circular flash aperture for a fault test."""
    command = f"X{round(x_mm * 1_000_000)}Y{round(-y_mm * 1_000_000)}D03*"
    if text.count(command) != 1:
        raise AssertionError(f"expected one native Gerber contact flash {command!r}")
    prefix = text[: text.index(command)]
    selections = re.findall(r"(?m)^D(\d+)\*$", prefix)
    selected = next((int(code) for code in reversed(selections) if int(code) >= 10), None)
    if selected is None:
        raise AssertionError("native Gerber flash has no selected aperture")
    definition = re.compile(rf"%ADD{selected}C,([0-9]+(?:\.[0-9]+)?)\*%")
    matches = tuple(definition.finditer(text))
    if len(matches) != 1 or not math.isclose(
        float(matches[0].group(1)), expected_diameter_mm, abs_tol=1e-9
    ):
        raise AssertionError("native Gerber flash does not use the expected circular aperture")
    match = matches[0]
    replacement = match.group(0).replace(match.group(1), f"{replacement_diameter_mm:.6f}", 1)
    return text[: match.start()] + replacement + text[match.end() :]
