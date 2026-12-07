"""Keep via-pad lint ownership focused and connected to native capture."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog

ROOT = Path(__file__).parents[1]
RULE_ID = "pcb.via_pad_overlap_review"
pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.architecture]


def test_rule_catalog_points_to_the_theme_owned_native_geometry_predicate() -> None:
    rule = next(item for item in rule_catalog().rules if item.rule_id == RULE_ID)

    assert rule.theme == "pcb"
    assert rule.default_mode == "off"
    assert rule.implementation_owner == (
        "kicad_tooling/hwrepo/pcb_via_pad.py#pcb_via_pad_overlap_candidates"
    )
    assert rule.implementation_owner in rule.implementation_refs
    assert (
        "kicad_tooling/hwrepo/native_pcb_probe_via_pad.py.in#native_via_pad_overlap_observations"
    ) in rule.implementation_refs


def test_native_probe_schema_and_package_assets_include_the_overlap_inventory() -> None:
    assets = (ROOT / "kicad_tooling/package_assets.py").read_text(encoding="utf-8")
    capture = (ROOT / "kicad_tooling/hwrepo/pcb_return_path_capture.py").read_text(encoding="utf-8")
    models = (ROOT / "kicad_tooling/hwrepo/native_pcb_probe_models.py.in").read_text(
        encoding="utf-8"
    )
    scan = (ROOT / "kicad_tooling/hwrepo/native_pcb_probe_scan.py.in").read_text(encoding="utf-8")

    assert '"kicad_tooling/hwrepo/native_pcb_probe_via_pad.py.in"' in assets
    assert '"native_pcb_probe_via_pad.py.in"' in capture
    assert 'schema_version: Literal["24"]' in models
    assert '"schema_version": "24"' in scan
    assert '"via_pad_overlaps": via_pad_overlaps' in scan


def test_rule_owner_and_new_regression_modules_stay_below_review_limit() -> None:
    paths = (
        "kicad_tooling/hwrepo/pcb_via_pad.py",
        "kicad_tooling/hwrepo/pcb_via_pad_models.py",
        "kicad_tooling/hwrepo/native_pcb_probe_via_pad.py.in",
        "tests/test_pcb_via_pad_overlap.py",
        "tests/test_pcb_via_pad_overlap_native_fixture_lane.py",
        "tests/test_design_lint_mcp_parity_pcb_via_pad_overlap.py",
    )

    for relative in paths:
        assert len((ROOT / relative).read_text(encoding="utf-8").splitlines()) < 500


def test_fixture_is_tooling_owned_and_limits_the_claim_to_geometry_review() -> None:
    readme = (ROOT / "tests/fixtures/design_lint/pcb-via-pad-overlap/README.md").read_text(
        encoding="utf-8"
    )
    catalog = json.loads(
        (ROOT / "kicad_tooling/hwrepo/design-lint-rules.json").read_text(encoding="utf-8")
    )
    raw = next(item for item in catalog["rules"] if item["rule_id"] == RULE_ID)

    assert "synthetic" in readme.casefold()
    assert "not an assertion that the board is defective" in readme
    assert raw["default_mode"] == "off"
    assert "filling, capping, tenting" in raw["limitations"][0]
