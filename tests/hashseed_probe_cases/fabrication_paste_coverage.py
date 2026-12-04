"""Source-bound paste-aperture fault/control reports for hash-seed probes."""

from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

from kicad_tooling.hwrepo.fabrication_connectivity import analyze_fabrication_connectivity
from kicad_tooling.hwrepo.fabrication_connectivity_models import (
    FabricationConnectivitySettings,
    FabricationPasteApertureMinimum,
)
from tests.fabrication_aperture_support import remove_aperture, write_aperture_layer
from tests.fabrication_connectivity_support import write_synthetic_fabrication
from tests.json_types import JsonObject

_SETTINGS = FabricationConnectivitySettings(
    check_raster_phase_stability=False,
    check_solder_paste_aperture_coverage=True,
)
_AREA_SETTINGS = FabricationConnectivitySettings(
    check_raster_phase_stability=False,
    check_solder_paste_aperture_coverage=True,
    paste_aperture_minimums=(
        FabricationPasteApertureMinimum(
            reference="J1",
            pad="1",
            layer="F.Paste",
            minimum_area_ratio=0.5,
        ),
    ),
)


def _report(directory: Path, *, fault: bool, area_minimum: bool = False) -> JsonObject:
    directory.mkdir(parents=True)
    board, artifacts = write_synthetic_fabrication(directory)
    source = board.read_text(encoding="utf-8")
    pad_layers = '"F.Cu" "F.Mask"'
    assert source.count(pad_layers) == 2
    board.write_text(source.replace(pad_layers, '"F.Cu" "F.Mask" "F.Paste"'), encoding="utf-8")
    paste = write_aperture_layer(
        artifacts,
        "top",
        "paste",
        ((5_000_000, -5_000_000), (7_000_000, -5_000_000)),
        diameter_mm=0.25 if area_minimum and fault else 1.0,
    )
    if fault and not area_minimum:
        remove_aperture(paste, 7_000_000, -5_000_000)
    settings = _AREA_SETTINGS if area_minimum else _SETTINGS
    report = analyze_fabrication_connectivity(board, artifacts, settings)
    return report.model_dump(mode="json")


def report_cases() -> JsonObject:
    """Return source-identical PASS and REVIEW artifacts differing by one aperture."""
    with TemporaryDirectory(prefix="fabrication-paste-coverage-hashseed-") as temporary:
        root = Path(temporary)
        return {
            "fabrication_paste_coverage_control": _report(root / "control", fault=False),
            "fabrication_paste_coverage_fault": _report(root / "fault", fault=True),
            "fabrication_paste_area_minimum_control": _report(
                root / "area-minimum-control", fault=False, area_minimum=True
            ),
            "fabrication_paste_area_minimum_fault": _report(
                root / "area-minimum-fault", fault=True, area_minimum=True
            ),
        }
