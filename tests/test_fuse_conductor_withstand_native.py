"""Bind conductor withstand checks to pinned native fuse identity evidence."""

import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.fuse_clearing_models import (
    FuseClearingCurveInterval,
    FuseConductorWithstand,
)
from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES
from tests.test_fuse_clearing import clearing
from tests.test_fuse_clearing_time_curve import time_curve
from tests.test_fuse_interrupting import fuse_rating, fuse_spec

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]
FIXTURE = (
    Path(__file__).parent
    / "fixtures/design_lint/component-voltage-ratings/fuse-rating-control.kicad_sch"
)


@pytest.mark.native_kicad
@pytest.mark.slow
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="Requires pinned native KiCad images",
)
@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_fuse_conductor_bound(tmp_path: Path, version: str):
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    source = tmp_path / FIXTURE.name
    source.write_bytes(FIXTURE.read_bytes())
    output = tmp_path / "fuse.xml"
    command = execute_kicad_cli(image, ("kicad-cli", "version"), tmp_path, home_directory="version")
    assert command.returncode == 0 and command.stdout.strip() == version
    command = execute_kicad_cli(
        image,
        (
            "kicad-cli",
            "sch",
            "export",
            "netlist",
            "--format",
            "kicadxml",
            "-o",
            str(output),
            str(source),
        ),
        tmp_path,
        home_directory="export",
    )
    assert command.returncode == 0, command.model_dump_json(indent=2)
    observed = read_netlist(output)
    rating = fuse_rating().model_copy(update={"clearing": clearing()})
    spec = fuse_spec(rating)
    entry = spec.requirements[0].model_copy(
        update={
            "expected_footprint": "Synthetic:Fuse_1206",
            "expected_part_id": "FUSE-SYNTHETIC",
            "nets": ("INPUT", "OUTPUT"),
        }
    )
    for area, expected in ((1.0, "PASS"), (0.4, "FAIL")):
        conductor = FuseConductorWithstand(
            minimum_cross_section_mm2=area,
            minimum_k_a_sqrt_s_per_mm2=5,
            basis="Synthetic reviewed conductor",
        )
        coordination = clearing().model_copy(update={"conductor_withstand": conductor})
        updated = entry.model_copy(
            update={"fuse_interrupting": rating.model_copy(update={"clearing": coordination})}
        )
        checks = component_power_rating_checks(
            spec.model_copy(update={"requirements": (updated,)}), observed
        )
        assert (
            next(c for c in checks if c.id.endswith("/fuse-conductor-withstand")).status == expected
        )
    for boundary, expected in ((300, "PASS"), (301, "FAIL")):
        intervals = (
            FuseClearingCurveInterval(
                minimum_current_a=100,
                maximum_current_a=300,
                maximum_total_clearing_a2s=20,
                basis="Synthetic lower interval",
            ),
            FuseClearingCurveInterval(
                minimum_current_a=boundary,
                maximum_current_a=500,
                maximum_total_clearing_a2s=20,
                basis="Synthetic upper interval",
            ),
        )
        coordination = clearing().model_copy(update={"curve_intervals": intervals})
        updated = entry.model_copy(
            update={"fuse_interrupting": rating.model_copy(update={"clearing": coordination})}
        )
        checks = component_power_rating_checks(
            spec.model_copy(update={"requirements": (updated,)}), observed
        )
        assert (
            next(c for c in checks if c.id.endswith("/fuse-clearing-curve-coverage")).status
            == expected
        )
        updated = entry.model_copy(
            update={
                "fuse_interrupting": rating.model_copy(
                    update={"clearing_time": time_curve(((100, 300, 0.1), (boundary, 500, 0.09)))}
                )
            }
        )
        checks = component_power_rating_checks(
            spec.model_copy(update={"requirements": (updated,)}), observed
        )
        assert (
            next(c for c in checks if c.id.endswith("/fuse-clearing-time-curve-coverage")).status
            == expected
        )
