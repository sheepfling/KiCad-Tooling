"""Guard native fabrication receipt ownership and JSON contracts."""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from kicad_tooling.ci_hosted_fabrication_receipt_models import (
    NativeFabricationCopperArcReceipt,
    NativeFabricationCopperObroundPadReceipt,
    NativeFabricationCopperReceipt,
    NativeFabricationCopperRectPadReceipt,
    NativeFabricationCopperRoundRectPadReceipt,
    NativeFabricationDrillReceipt,
)
from kicad_tooling.hwrepo.release_fabrication_copper_models import FabricationCopperReview
from kicad_tooling.hwrepo.release_fabrication_models import FabricationDrillReview

pytestmark = [pytest.mark.architecture, pytest.mark.release_lint]

_ROOT = Path(__file__).parents[1]
_MODEL_PATH = _ROOT / "kicad_tooling/ci_hosted_fabrication_receipt_models.py"
_COPPER_PATH = _ROOT / "kicad_tooling/ci_hosted_fabrication_copper_review.py"
_COPPER_SUPPORT_PATH = _ROOT / "kicad_tooling/ci_hosted_fabrication_copper_support.py"
_COPPER_ZONE_HOLES_PATH = _ROOT / "kicad_tooling/ci_hosted_fabrication_copper_zone_holes.py"
_COPPER_THERMAL_PATH = _ROOT / "kicad_tooling/ci_hosted_fabrication_copper_thermal.py"
_DRILL_PATH = _ROOT / "kicad_tooling/ci_hosted_fabrication_drill_review.py"
_COPPER_ARC_PATH = _ROOT / "kicad_tooling/ci_hosted_fabrication_copper_arcs.py"
_COPPER_PAD_FLASH_PATH = _ROOT / "kicad_tooling/ci_hosted_fabrication_copper_pad_flash.py"
_COPPER_RECT_PATH = _ROOT / "kicad_tooling/ci_hosted_fabrication_copper_rectangular.py"
_COPPER_OBROUND_PATH = _ROOT / "kicad_tooling/ci_hosted_fabrication_copper_obround.py"
_COPPER_ROUNDRECT_PATH = _ROOT / "kicad_tooling/ci_hosted_fabrication_copper_roundrect.py"
_COPPER_VIA_SPANS_PATH = _ROOT / "kicad_tooling/ci_hosted_fabrication_copper_via_spans.py"
_COPPER_MULTI_CONTOUR_PATH = _ROOT / "kicad_tooling/ci_hosted_fabrication_copper_multi_contour.py"
_COPPER_VIA_SPANS_TEST_PATH = _ROOT / "tests/test_release_fabrication_copper_via_spans_native.py"
_COPPER_MULTI_CONTOUR_TEST_PATH = (
    _ROOT / "tests/test_release_fabrication_copper_multiple_contours.py"
)


def _imports(path: Path) -> set[str]:
    return {
        node.module
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.ImportFrom)
        and node.module is not None
        and node.module != "__future__"
    }


def test_receipt_model_has_a_closed_domain_dependency_boundary() -> None:
    assert len(_MODEL_PATH.read_text(encoding="utf-8").splitlines()) < 500
    assert _imports(_MODEL_PATH) == {
        "collections.abc",
        "typing",
        "pydantic",
        "hwrepo.model_primitives",
        "hwrepo.release_fabrication_copper_models",
        "hwrepo.release_fabrication_models",
    }
    assert (
        NativeFabricationCopperArcReceipt.model_fields["arc_removed_fault"].annotation
        is FabricationCopperReview
    )


@pytest.mark.parametrize(
    ("path", "owner_name"),
    (
        (_COPPER_PATH, "NativeFabricationCopperReceipt"),
        (_COPPER_ARC_PATH, "NativeFabricationCopperArcReceipt"),
        (_COPPER_RECT_PATH, "NativeFabricationCopperRectPadReceipt"),
        (_COPPER_OBROUND_PATH, "NativeFabricationCopperObroundPadReceipt"),
        (_COPPER_ROUNDRECT_PATH, "NativeFabricationCopperRoundRectPadReceipt"),
        (_DRILL_PATH, "NativeFabricationDrillReceipt"),
    ),
)
def test_native_lanes_construct_the_owned_receipt_model(path: Path, owner_name: str) -> None:
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported_receipt_names = {
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
        and node.module == "ci_hosted_fabrication_receipt_models"
        for alias in node.names
    }
    constructed_receipt_names = {
        node.func.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }

    assert owner_name in imported_receipt_names
    assert owner_name in constructed_receipt_names
    assert "dict[str, Any]" not in source
    assert "from typing import Any" not in source


def test_native_copper_lane_helpers_have_bounded_theme_owners() -> None:
    assert all(
        len(path.read_text(encoding="utf-8").splitlines()) < 500
        for path in (
            _COPPER_PATH,
            _COPPER_SUPPORT_PATH,
            _COPPER_PAD_FLASH_PATH,
            _COPPER_RECT_PATH,
            _COPPER_OBROUND_PATH,
            _COPPER_ROUNDRECT_PATH,
            _COPPER_VIA_SPANS_PATH,
            _COPPER_VIA_SPANS_TEST_PATH,
            _COPPER_MULTI_CONTOUR_PATH,
            _COPPER_MULTI_CONTOUR_TEST_PATH,
            _COPPER_ZONE_HOLES_PATH,
            _COPPER_THERMAL_PATH,
        )
    )
    assert _imports(_COPPER_SUPPORT_PATH) == {
        "dataclasses",
        "pathlib",
        "ci_hosted_kicad10_images",
        "ci_hosted_support",
        "hwrepo.contract_coach",
        "hwrepo.evidence",
        "ci_hosted_fabrication_support",
        "hwrepo.release_fabrication_copper_models",
        "hwrepo.release_fabrication_copper_review",
    }
    assert _imports(_COPPER_MULTI_CONTOUR_PATH) == {
        "pathlib",
        "ci_hosted_fabrication_copper_support",
        "ci_hosted_support",
        "hwrepo.evidence",
        "hwrepo.release_fabrication_copper_models",
    }
    assert _imports(_COPPER_PAD_FLASH_PATH) == {
        "dataclasses",
        "pathlib",
        "ci_hosted_fabrication_copper_support",
        "ci_hosted_kicad10_images",
        "ci_hosted_support",
        "hwrepo.evidence",
        "hwrepo.release_fabrication_copper_models",
    }
    assert _imports(_COPPER_RECT_PATH) == {
        "pathlib",
        "ci_hosted_fabrication_copper_pad_flash",
        "ci_hosted_fabrication_receipt_models",
        "ci_hosted_support",
        "hwrepo.evidence",
    }
    assert _imports(_COPPER_OBROUND_PATH) == _imports(_COPPER_RECT_PATH)
    assert _imports(_COPPER_ROUNDRECT_PATH) == _imports(_COPPER_RECT_PATH)
    assert (
        NativeFabricationCopperRectPadReceipt.model_fields["missing_pad_fault"].annotation
        is FabricationCopperReview
    )
    assert (
        NativeFabricationCopperObroundPadReceipt.model_fields["missing_pad_fault"].annotation
        is FabricationCopperReview
    )
    assert (
        NativeFabricationCopperRoundRectPadReceipt.model_fields["missing_pad_fault"].annotation
        is FabricationCopperReview
    )
    assert _imports(_COPPER_ZONE_HOLES_PATH) == {
        "dataclasses",
        "pathlib",
        "ci_hosted_fabrication_copper_support",
        "hwrepo.release_fabrication_copper_models",
    }
    assert _imports(_COPPER_THERMAL_PATH) == {
        "dataclasses",
        "pathlib",
        "ci_hosted_fabrication_copper_support",
        "hwrepo.release_fabrication_copper_models",
    }
    assert "ci_hosted_fabrication_copper_zone_holes" in _imports(_COPPER_PATH)
    assert "ci_hosted_fabrication_copper_thermal" in _imports(_COPPER_PATH)


def test_native_copper_via_span_lane_uses_the_focused_typed_review_service() -> None:
    assert _imports(_COPPER_VIA_SPANS_PATH) == {
        "dataclasses",
        "pathlib",
        "ci_hosted_fabrication_support",
        "ci_hosted_kicad10_images",
        "ci_hosted_support",
        "hwrepo.evidence",
        "hwrepo.release_fabrication_copper_models",
        "hwrepo.release_fabrication_copper_review",
    }
    source = _COPPER_VIA_SPANS_PATH.read_text(encoding="utf-8")
    assert "dict[str, Any]" not in source
    assert "from typing import Any" not in source


def test_native_receipt_json_fixtures_round_trip_with_typed_reviews() -> None:
    fixture_root = _ROOT / "tests/fixtures/fabrication-native-review-receipts"
    copper = NativeFabricationCopperReceipt.model_validate_json(
        (fixture_root / "copper.json").read_bytes()
    )
    drill = NativeFabricationDrillReceipt.model_validate_json(
        (fixture_root / "drill.json").read_bytes()
    )

    assert isinstance(copper.control, FabricationCopperReview)
    assert copper.schema_version == "7"
    assert set(copper.mutated_gerber_sha256) == {
        "missing_pad",
        "open",
        "bridge",
        "partial_via_span",
        "zone_open",
        "zone_short",
        "curved_zone_contour",
        "curved_zone_hole_contour",
        "thermal_zone_region_removed",
        "zone_hole_filled",
        "multiple_zone_holes_filled",
        "multiple_signal_cutout_removed",
        "multiple_signal_b_cutout_removed",
    }
    assert NativeFabricationCopperReceipt.model_validate_json(copper.model_dump_json()) == copper
    assert isinstance(drill.control, FabricationDrillReview)
    assert NativeFabricationDrillReceipt.model_validate_json(drill.model_dump_json()) == drill

    invalid_copper = copper.model_dump(mode="json")
    mutations = invalid_copper["mutated_gerber_sha256"]
    assert isinstance(mutations, dict)
    mutations.pop("multiple_signal_b_cutout_removed")
    with pytest.raises(ValidationError, match="identify every reviewed Gerber mutation"):
        NativeFabricationCopperReceipt.model_validate_json(json.dumps(invalid_copper))
