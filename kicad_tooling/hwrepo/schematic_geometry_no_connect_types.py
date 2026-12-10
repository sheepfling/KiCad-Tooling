"""Typed source identity for schematic no-connect markers and matched pins."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SchematicNoConnectPin:
    """One exact schematic pin that coincides with a no-connect marker."""

    reference: str
    number: str
    symbol_uuid: str
    pin_uuid: str | None

    def __post_init__(self) -> None:
        if not self.reference or not self.number or not self.symbol_uuid:
            raise ValueError("A no-connect pin match must retain its exact schematic identity")

    @property
    def pin(self) -> str:
        return f"{self.reference}.{self.number}"


@dataclass(frozen=True, slots=True)
class SchematicNoConnectMarker:
    """One source-bound marker and every pin geometrically matching its location."""

    marker_uuid: str
    point_mm: tuple[float, float]
    source_path: str
    source_sha256: str
    sheet_instance_path: str
    matched_pins: tuple[SchematicNoConnectPin, ...]

    @property
    def display(self) -> str:
        """Return deterministic source identity suitable for review evidence."""
        return (
            f"KiCad no_connect marker {self.marker_uuid} at "
            f"({self.point_mm[0]:.3f}, {self.point_mm[1]:.3f}) mm in {self.source_path} "
            f"[sheet instance {self.sheet_instance_path}; SHA-256 {self.source_sha256}]"
        )

    def __post_init__(self) -> None:
        matched_pins = tuple(self.matched_pins)
        object.__setattr__(self, "matched_pins", matched_pins)
        if not self.marker_uuid or not self.source_path or self.source_path.startswith("/"):
            raise ValueError("A no-connect marker must retain a project-local source")
        if "\\" in self.source_path or ".." in self.source_path.split("/"):
            raise ValueError("A no-connect marker source path must remain project-relative")
        if re.fullmatch(r"[0-9a-f]{64}", self.source_sha256) is None:
            raise ValueError("A no-connect marker must retain its source SHA-256")
        if not self.sheet_instance_path.startswith("/"):
            raise ValueError("A no-connect marker must retain its sheet-instance path")
        if len(self.point_mm) != 2 or not all(math.isfinite(value) for value in self.point_mm):
            raise ValueError("A no-connect marker must retain finite schematic coordinates")
        pin_keys = tuple(pin.pin.casefold() for pin in matched_pins)
        if len(pin_keys) != len(set(pin_keys)):
            raise ValueError("A no-connect marker cannot repeat a matched schematic pin")
        expected = tuple(
            sorted(
                matched_pins,
                key=lambda pin: (pin.reference.casefold(), pin.reference, pin.number),
            )
        )
        if matched_pins != expected:
            raise ValueError("No-connect marker pin matches must be deterministically ordered")
