"""Project-authored minimum areas for solder-mask openings."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.fabrication_artwork_models import GerberFeature, GerberLayer
from kicad_tooling.hwrepo.fabrication_connectivity import analyze_fabrication_connectivity
from kicad_tooling.hwrepo.fabrication_connectivity_apertures import (
    evaluate_fabrication_apertures,
)
from kicad_tooling.hwrepo.fabrication_connectivity_models import (
    FabricationConnectivityIgnore,
    FabricationConnectivitySettings,
    FabricationMaskApertureMinimum,
)
from kicad_tooling.hwrepo.fabrication_contact_source import (
    SourceComponentPad,
    source_component_pads,
)
from kicad_tooling.hwrepo.fabrication_mask_area_minimums import (
    assess_mask_aperture_minimums,
)
from kicad_tooling.hwrepo.project_models import ReleaseExportSettings
from tests.fabrication_aperture_support import write_aperture_layer
from tests.fabrication_connectivity_support import write_synthetic_fabrication

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.evidence_lint,
    pytest.mark.fabrication_lint,
    pytest.mark.pcb_lint,
]

_BOARD = Path(__file__).parent / (
    "fixtures/fabrication-connectivity/multilayer/four-layer-smd-paste-aperture.kicad_pcb"
)


def _pads() -> tuple[SourceComponentPad, ...]:
    return source_component_pads(_BOARD.read_text(encoding="utf-8"))


def _minimum(
    reference: str = "J2",
    pad: str = "1",
    layer: Literal["F.Mask", "B.Mask"] = "F.Mask",
    ratio: float = 0.5,
) -> FabricationMaskApertureMinimum:
    return FabricationMaskApertureMinimum(
        reference=reference,
        pad=pad,
        layer=layer,
        minimum_area_ratio=ratio,
    )


def _settings(
    *,
    mode: Literal["review", "block"] = "review",
    minimum: FabricationMaskApertureMinimum | None = None,
    ignores: tuple[FabricationConnectivityIgnore, ...] = (),
) -> FabricationConnectivitySettings:
    return FabricationConnectivitySettings(
        mode=mode,
        check_raster_phase_stability=False,
        check_solder_mask_aperture_coverage=True,
        mask_aperture_minimums=(minimum or _minimum(reference="J1", ratio=0.2),),
        ignores=ignores,
    )


def test_project_minimum_finds_small_centered_opening_and_obeys_policy(tmp_path: Path) -> None:
    board, fabrication = write_synthetic_fabrication(tmp_path)
    write_aperture_layer(
        fabrication,
        "top",
        "mask",
        ((5_000_000, -5_000_000), (7_000_000, -5_000_000)),
        diameter_mm=0.3,
    )

    review = analyze_fabrication_connectivity(board, fabrication, _settings())
    assert review.status == "REVIEW"
    assert review.solder_mask_aperture_coverage == "complete"
    assert review.mask_aperture_minimum_coverage == "complete"
    assert review.mask_aperture_minimums_declared == 1
    assert review.mask_aperture_minimums_checked == 1
    assert review.mask_aperture_minimums_unreviewed == 0
    assert len(review.findings) == 1
    finding = review.findings[0]
    assert finding.code == "SOURCE_MASK_APERTURE_BELOW_MINIMUM_AREA"
    assert finding.contacts == ("J1-1",)
    assert finding.mask_area_evidence is not None
    assert finding.mask_area_evidence.observed_area_ratio == pytest.approx(0.09)
    assert finding.mask_area_evidence.minimum_area_ratio == 0.2

    blocked = analyze_fabrication_connectivity(board, fabrication, _settings(mode="block"))
    ignored = analyze_fabrication_connectivity(
        board,
        fabrication,
        _settings(
            mode="block",
            ignores=(
                FabricationConnectivityIgnore(
                    fingerprint=finding.fingerprint,
                    reason="synthetic reviewed mask-area exception",
                ),
            ),
        ),
    )
    assert blocked.status == "FAIL"
    assert ignored.status == "PASS"
    assert ignored.ignored_findings == (finding,)


def test_exact_project_threshold_passes_and_zero_area_is_not_a_duplicate_missing_finding(
    tmp_path: Path,
) -> None:
    target = next(item for item in _pads() if item.reference == "J2")
    centered = GerberLayer(
        "mask.gbr",
        "F.Mask",
        (GerberFeature("flash", ((9.0, -10.0),), aperture=("C", (0.3,))),),
    )
    exact = assess_mask_aperture_minimums((centered,), (target,), (_minimum(ratio=0.0625),))[0]
    assert exact.unreviewed_reason is None
    assert exact.observed_area_ratio == pytest.approx(0.0625)

    exact_path = write_aperture_layer(
        tmp_path, "top", "mask", ((9_000_000, -10_000_000),), diameter_mm=0.3
    )
    exact_result = evaluate_fabrication_apertures(
        (exact_path,),
        (target,),
        check_mask=True,
        check_paste=False,
        mask_minimums=(_minimum(ratio=0.0625),),
    )
    assert exact_result.mask_minimum_coverage == "complete"
    assert exact_result.mask_minimums_checked == 1
    assert exact_result.findings == ()

    missing_directory = tmp_path / "missing"
    missing_directory.mkdir()
    path = write_aperture_layer(missing_directory, "top", "mask", (), diameter_mm=0.3)
    result = evaluate_fabrication_apertures(
        (path,),
        (target,),
        check_mask=True,
        check_paste=False,
        mask_minimums=(_minimum(),),
    )
    assert result.mask_minimum_coverage == "complete"
    assert result.mask_minimums_checked == 1
    assert [item.code for item in result.findings] == ["SOURCE_MASK_APERTURE_BELOW_MINIMUM_AREA"]
    assert result.findings[0].mask_area_evidence is not None
    assert result.findings[0].mask_area_evidence.aperture_area_mm2 == 0


def test_ambiguous_or_unsupported_mask_geometry_stays_unreviewed(tmp_path: Path) -> None:
    target = next(item for item in _pads() if item.reference == "J2")
    centered = GerberFeature("flash", ((9.0, -10.0),), aperture=("C", (0.3,)))
    layer = GerberLayer("mask.gbr", "F.Mask", (centered,))

    assert assess_mask_aperture_minimums((layer,), (), (_minimum(),))[0].unreviewed_reason == (
        "source_pad_missing_or_ambiguous"
    )
    assert (
        assess_mask_aperture_minimums(
            (layer,), (replace(target, has_custom_padstack=True),), (_minimum(),)
        )[0].unreviewed_reason
        == "custom_padstack"
    )
    assert (
        assess_mask_aperture_minimums(
            (layer,), (replace(target, pad_shape="trapezoid"),), (_minimum(),)
        )[0].unreviewed_reason
        == "unsupported_source_pad_shape"
    )
    assert (
        assess_mask_aperture_minimums(
            (layer,), (replace(target, solder_mask_margin_nm=-100_000),), (_minimum(),)
        )[0].unreviewed_reason
        == "negative_mask_margin"
    )
    assert (
        assess_mask_aperture_minimums((layer,), (target,), (_minimum(layer="B.Mask"),))[
            0
        ].unreviewed_reason
        == "source_mask_layer_mismatch"
    )
    assert (
        assess_mask_aperture_minimums(
            (GerberLayer("mask.gbr", "F.Mask", (centered, centered)),),
            (target,),
            (_minimum(),),
        )[0].unreviewed_reason
        == "multiple_centered_openings"
    )
    offset = GerberLayer(
        "mask.gbr",
        "F.Mask",
        (GerberFeature("flash", ((9.2, -10.0),), aperture=("C", (0.1,))),),
    )
    assert (
        assess_mask_aperture_minimums((offset,), (target,), (_minimum(),))[0].unreviewed_reason
        == "offset_or_segmented_openings"
    )
    offset_path = write_aperture_layer(
        tmp_path,
        "top",
        "mask",
        ((9_200_000, -10_000_000),),
        diameter_mm=0.1,
    )
    evaluation = evaluate_fabrication_apertures(
        (offset_path,),
        (target,),
        check_mask=True,
        check_paste=False,
        mask_minimums=(_minimum(),),
    )
    assert evaluation.mask_minimum_coverage == "partial"
    assert evaluation.mask_minimums_checked == 0
    assert evaluation.mask_minimums_unreviewed == 1
    assert [finding.code for finding in evaluation.findings] == ["SOURCE_MASK_APERTURE_MISSING"]


def test_mask_minimums_require_coverage_unique_pad_layer_and_both_exports() -> None:
    with pytest.raises(ValueError, match="require solder-mask aperture coverage"):
        FabricationConnectivitySettings(mask_aperture_minimums=(_minimum(),))
    with pytest.raises(ValueError, match="unique source pads and layers"):
        FabricationConnectivitySettings(
            check_solder_mask_aperture_coverage=True,
            mask_aperture_minimums=(_minimum(), _minimum(reference="j2")),
        )
    with pytest.raises(ValueError):
        _minimum(ratio=0)

    common = {"coordinate_origin": "absolute", "supplier_formats": ("ipcd356",)}
    with pytest.raises(ValueError, match="requires F.Mask and B.Mask"):
        ReleaseExportSettings(
            gerber_layers=("F.Cu", "B.Cu"),
            fabrication_connectivity={
                "check_solder_mask_aperture_coverage": True,
                "mask_aperture_minimums": (_minimum().model_dump(),),
            },
            **common,
        )
    settings = ReleaseExportSettings(
        gerber_layers=("F.Cu", "B.Cu", "F.Mask", "B.Mask"),
        fabrication_connectivity={
            "check_solder_mask_aperture_coverage": True,
            "mask_aperture_minimums": (_minimum().model_dump(),),
        },
        **common,
    )
    assert settings.fabrication_connectivity is not None
    assert settings.fabrication_connectivity.mask_aperture_minimums == (_minimum(),)
