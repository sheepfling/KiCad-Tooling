"""Native polygonal thermal-zone control and open-region fault."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .ci_hosted_fabrication_copper_support import (
    replace_gerber as _replace_gerber,
)
from .ci_hosted_fabrication_copper_support import (
    require_finding as _require_finding,
)
from .ci_hosted_fabrication_copper_support import (
    review_copper_outputs as _review,
)
from .hwrepo.release_fabrication_copper_models import FabricationCopperReview


@dataclass(frozen=True, slots=True)
class NativeThermalZoneEvidence:
    """A bounded polygonal thermal-zone control and its removed-region fault."""

    control: FabricationCopperReview
    removed_fault: FabricationCopperReview
    removed_gerber: Path


def review_thermal_zone_export(
    output_directory: Path, fault_directory: Path, kicad_version: str
) -> NativeThermalZoneEvidence:
    """Require a supported thermal-zone polygon and detect its output-only removal."""
    d356 = output_directory / "board.d356"
    gerbers = tuple(sorted(output_directory.glob("*.gbr")))
    control = _review(gerbers, d356, kicad_version)
    if (
        control.status != "MATCHED"
        or control.terminal_count != 2
        or control.primitive_count != 2
        or control.region_count != 1
    ):
        raise ValueError(f"Native thermal-zone control did not match: {control.findings}")

    front_copper = next((path for path in gerbers if "F_Cu" in path.name), None)
    if front_copper is None:
        raise ValueError("Native thermal-zone output did not contain F.Cu")
    original = front_copper.read_text(encoding="ascii")
    if original.count("G36*\n") != 1 or original.count("G37*\n") != 1:
        raise ValueError("Native thermal-zone output did not contain exactly one region")
    start = original.index("G36*\n")
    end = original.index("G37*\n", start) + len("G37*\n")
    removed_gerber = fault_directory / f"thermal-zone-removed-{front_copper.name}"
    removed_gerber.write_text(original[:start] + original[end:], encoding="ascii")
    removed_fault = _review(
        _replace_gerber(gerbers, front_copper, removed_gerber), d356, kicad_version
    )
    _require_finding(removed_fault, "OPEN_NET_COMPONENTS")
    return NativeThermalZoneEvidence(control, removed_fault, removed_gerber)
