"""Source-bound mask-opening fault/control reports for hash-seed probes."""

from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

from kicad_tooling.hwrepo.fabrication_connectivity import analyze_fabrication_connectivity
from kicad_tooling.hwrepo.fabrication_connectivity_models import FabricationConnectivitySettings
from tests.fabrication_aperture_support import remove_aperture, write_aperture_layer
from tests.fabrication_connectivity_support import write_synthetic_fabrication
from tests.json_types import JsonObject

_SETTINGS = FabricationConnectivitySettings(
    check_raster_phase_stability=False,
    check_solder_mask_aperture_coverage=True,
)


def _report(directory: Path, *, fault: bool) -> JsonObject:
    directory.mkdir(parents=True)
    board, artifacts = write_synthetic_fabrication(directory)
    mask = write_aperture_layer(
        artifacts,
        "top",
        "mask",
        ((5_000_000, -5_000_000), (7_000_000, -5_000_000)),
    )
    if fault:
        remove_aperture(mask, 7_000_000, -5_000_000)
    report = analyze_fabrication_connectivity(board, artifacts, _SETTINGS)
    return report.model_dump(mode="json")


def report_cases() -> JsonObject:
    """Return source-identical PASS and REVIEW artifacts differing by one opening."""
    with TemporaryDirectory(prefix="fabrication-mask-coverage-hashseed-") as temporary:
        root = Path(temporary)
        return {
            "fabrication_mask_coverage_control": _report(root / "control", fault=False),
            "fabrication_mask_coverage_fault": _report(root / "fault", fault=True),
        }
