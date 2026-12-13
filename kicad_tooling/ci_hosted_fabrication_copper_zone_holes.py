"""Native cut-in-hole controls and output-only copper mutations."""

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
    review_artifact_hashes as _review_artifact_hashes,
)
from .ci_hosted_fabrication_copper_support import (
    review_copper_outputs as _review,
)
from .hwrepo.model_primitives import ArtifactDigestInventory
from .hwrepo.release_fabrication_copper_models import FabricationCopperReview


@dataclass(frozen=True, slots=True)
class NativeCopperZoneHoleEvidence:
    """Retained controls and faults for one and multiple zone holes."""

    single_control: FabricationCopperReview
    curved_single_control: FabricationCopperReview
    multiple_control: FabricationCopperReview
    single_fault: FabricationCopperReview
    multiple_fault: FabricationCopperReview
    multiple_signal_cutout_removed_fault: FabricationCopperReview
    multiple_signal_b_cutout_removed_fault: FabricationCopperReview
    single_artifact_hashes: ArtifactDigestInventory
    multiple_artifact_hashes: ArtifactDigestInventory
    single_d356: Path
    multiple_d356: Path
    single_mutated_gerber: Path
    curved_single_gerber: Path
    multiple_mutated_gerber: Path
    multiple_signal_cutout_removed_gerber: Path
    multiple_signal_b_cutout_removed_gerber: Path


def review_zone_hole_exports(
    first_output: Path, fault_directory: Path, kicad_version: str
) -> NativeCopperZoneHoleEvidence:
    """Validate native hole controls and fill each cutout in copied Gerbers."""
    single_directory = first_output / "zone-hole"
    multiple_directory = first_output / "multiple-zone-holes"
    single_d356 = single_directory / "board.d356"
    multiple_d356 = multiple_directory / "board.d356"
    single_gerbers = tuple(sorted(single_directory.glob("*.gbr")))
    multiple_gerbers = tuple(sorted(multiple_directory.glob("*.gbr")))
    single_hashes = _review_artifact_hashes(single_directory)
    multiple_hashes = _review_artifact_hashes(multiple_directory)

    single_control = _review(single_gerbers, single_d356, kicad_version)
    _require_control(single_control, terminal_count=3)
    curved_single_path = _curve_single_hole(single_gerbers, fault_directory)
    curved_single_control = _review(
        _replace_gerber(single_gerbers, _front_copper(single_gerbers), curved_single_path),
        single_d356,
        kicad_version,
    )
    _require_control(curved_single_control, terminal_count=3)
    multiple_control = _review(multiple_gerbers, multiple_d356, kicad_version)
    _require_control(multiple_control, terminal_count=4)

    single_fault_path = _fill_zone_region(single_gerbers, fault_directory, "single-hole")
    single_fault = _review(
        _replace_gerber(single_gerbers, _front_copper(single_gerbers), single_fault_path),
        single_d356,
        kicad_version,
    )
    _require_finding(single_fault, "CROSS_NET_COPPER_CONTACT")

    multiple_fault_path = _fill_zone_region(multiple_gerbers, fault_directory, "multiple-holes")
    multiple_fault = _review(
        _replace_gerber(multiple_gerbers, _front_copper(multiple_gerbers), multiple_fault_path),
        multiple_d356,
        kicad_version,
    )
    _require_finding(multiple_fault, "CROSS_NET_COPPER_CONTACT")
    cross_net_pairs = {
        finding.nets
        for finding in multiple_fault.findings
        if finding.code == "CROSS_NET_COPPER_CONTACT"
    }
    if not {("RETURN", "SIGNAL"), ("RETURN", "SIGNAL_B")}.issubset(cross_net_pairs):
        raise ValueError(
            "Filled multiple-zone-holes fault did not localize both terminals: "
            f"{multiple_fault.findings}"
        )

    signal_cutout_path = _replace_with_one_clearance(
        multiple_gerbers,
        fault_directory,
        "signal-cutout-removed",
        left_x_nm=11_500_000,
    )
    signal_cutout_fault = _review(
        _replace_gerber(multiple_gerbers, _front_copper(multiple_gerbers), signal_cutout_path),
        multiple_d356,
        kicad_version,
    )
    _require_only_cross_net_contact(signal_cutout_fault, ("RETURN", "SIGNAL"))

    signal_b_cutout_path = _replace_with_one_clearance(
        multiple_gerbers,
        fault_directory,
        "signal-b-cutout-removed",
        left_x_nm=9_000_000,
    )
    signal_b_cutout_fault = _review(
        _replace_gerber(multiple_gerbers, _front_copper(multiple_gerbers), signal_b_cutout_path),
        multiple_d356,
        kicad_version,
    )
    _require_only_cross_net_contact(signal_b_cutout_fault, ("RETURN", "SIGNAL_B"))

    return NativeCopperZoneHoleEvidence(
        single_control=single_control,
        curved_single_control=curved_single_control,
        multiple_control=multiple_control,
        single_fault=single_fault,
        multiple_fault=multiple_fault,
        multiple_signal_cutout_removed_fault=signal_cutout_fault,
        multiple_signal_b_cutout_removed_fault=signal_b_cutout_fault,
        single_artifact_hashes=single_hashes,
        multiple_artifact_hashes=multiple_hashes,
        single_d356=single_d356,
        multiple_d356=multiple_d356,
        single_mutated_gerber=single_fault_path,
        curved_single_gerber=curved_single_path,
        multiple_mutated_gerber=multiple_fault_path,
        multiple_signal_cutout_removed_gerber=signal_cutout_path,
        multiple_signal_b_cutout_removed_gerber=signal_b_cutout_path,
    )


def _curve_single_hole(gerbers: tuple[Path, ...], fault_directory: Path) -> Path:
    """Arc one clearance boundary in the copied native Gerber output."""
    front_copper = _front_copper(gerbers)
    original = front_copper.read_text(encoding="ascii")
    straight = (
        "X10446542Y-5544114D01*\nX10544114Y-5446542D01*\n"
        "X10620775Y-5331811D01*\nX10673580Y-5204328D01*\n"
    )
    curved = "G75*\nG03*\nX10673580Y-5204328I-331811J620775D01*\nG01*\n"
    mutated = original.replace(straight, curved, 1)
    if mutated == original:
        raise ValueError("Native zone-hole output lacks its reviewed circular clearance chords")
    path = fault_directory / f"curved-hole-{front_copper.name}"
    path.write_text(mutated, encoding="ascii")
    return path


def _require_only_cross_net_contact(
    report: FabricationCopperReview, expected_nets: tuple[str, str]
) -> None:
    contacts = {
        finding.nets for finding in report.findings if finding.code == "CROSS_NET_COPPER_CONTACT"
    }
    if (
        report.status != "REVIEW"
        or contacts != {expected_nets}
        or {finding.code for finding in report.findings} != {"CROSS_NET_COPPER_CONTACT"}
    ):
        raise ValueError(
            "Single-cutout removal did not isolate its expected cross-net contact: "
            f"{report.findings}"
        )


def _require_control(report: FabricationCopperReview, *, terminal_count: int) -> None:
    if (
        report.status != "MATCHED"
        or report.terminal_count != terminal_count
        or report.primitive_count != terminal_count
        or report.region_count != 1
    ):
        raise ValueError(f"Native zone-hole control did not match: {report.findings}")


def _fill_zone_region(gerbers: tuple[Path, ...], fault_directory: Path, prefix: str) -> Path:
    front_copper = _front_copper(gerbers)
    original = front_copper.read_text(encoding="ascii")
    start = original.index("G36*\n")
    end = original.index("G37*\n", start) + len("G37*\n")
    filled_region = (
        "G36*\nX0Y0D02*\nG01*\nX20000000Y0D01*\n"
        "X20000000Y-10000000D01*\nX0Y-10000000D01*\nX0Y0D01*\nG37*\n"
    )
    mutated = fault_directory / f"{prefix}-filled-{front_copper.name}"
    mutated.write_text(original[:start] + filled_region + original[end:], encoding="ascii")
    return mutated


def _replace_with_one_clearance(
    gerbers: tuple[Path, ...],
    fault_directory: Path,
    prefix: str,
    *,
    left_x_nm: int,
) -> Path:
    """Replace one multi-hole zone with a rectangle retaining one pad clearance."""
    front_copper = _front_copper(gerbers)
    original = front_copper.read_text(encoding="ascii")
    start = original.index("G36*\n")
    end = original.index("G37*\n", start) + len("G37*\n")
    right_x_nm = left_x_nm + 2_000_000
    region = (
        "G36*\nX0Y0D02*\nG01*\nX20000000Y0D01*\n"
        "X20000000Y-10000000D01*\nX0Y-10000000D01*\nX0Y-4000000D01*\n"
        f"X{left_x_nm}Y-4000000D01*\nX{left_x_nm}Y-6000000D01*\n"
        f"X{right_x_nm}Y-6000000D01*\nX{right_x_nm}Y-4000000D01*\n"
        f"X{left_x_nm}Y-4000000D01*\nX0Y-4000000D01*\nX0Y0D01*\nG37*\n"
    )
    mutated = fault_directory / f"{prefix}-{front_copper.name}"
    mutated.write_text(original[:start] + region + original[end:], encoding="ascii")
    return mutated


def _front_copper(gerbers: tuple[Path, ...]) -> Path:
    path = next((item for item in gerbers if "F_Cu" in item.name), None)
    if path is None:
        raise ValueError("Native zone-hole output did not contain F.Cu")
    return path
