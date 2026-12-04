"""Tooling-owned synthetic solder-mask Gerber helpers."""

from __future__ import annotations

from pathlib import Path


def write_mask_layer(fabrication: Path, side: str, contacts: tuple[tuple[int, int], ...]) -> Path:
    """Write a minimal negative-polarity mask layer with centered pad openings."""
    if side not in {"top", "bottom"}:
        raise ValueError("solder-mask side must be top or bottom")
    layer = "F.Mask" if side == "top" else "B.Mask"
    title = "Top" if side == "top" else "Bot"
    commands = "".join(f"X{x_nm}Y{y_nm}D03*\n" for x_nm, y_nm in contacts)
    path = fabrication / f"board-{layer.replace('.', '_')}.gbr"
    path.write_text(
        f"%TF.FileFunction,Soldermask,{title}*%\n"
        "%TF.FilePolarity,Negative*%\n"
        "%FSLAX46Y46*%\n%MOMM*%\n%LPD*%\n%ADD10C,1.000000*%\n"
        f"D10*\n{commands}M02*\n",
        encoding="utf-8",
    )
    return path


def remove_mask_opening(path: Path, x_nm: int, y_nm: int) -> None:
    """Remove exactly one native or synthetic D03 opening at a source center."""
    text = path.read_text(encoding="utf-8")
    command = f"X{x_nm}Y{y_nm}D03*\n"
    if text.count(command) != 1:
        raise AssertionError(f"expected one mask opening command {command!r}")
    path.write_text(text.replace(command, "", 1), encoding="utf-8")
