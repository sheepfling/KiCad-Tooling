"""Verify series-fuse mapping and clearing consistency on native exports."""

import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES
from tests.test_fuse_clearing import clearing
from tests.test_fuse_interrupting import fuse_rating, fuse_spec
from tests.test_fuse_selectivity import selectivity

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
]

FIXTURE = (
    Path(__file__).parent
    / "fixtures/design_lint/component-voltage-ratings/series-fuse-selectivity.kicad_sch"
)


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="Requires pinned native KiCad images",
)
@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_selectivity_clearing(tmp_path: Path, version: str):
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    source = tmp_path / FIXTURE.name
    source.write_bytes(FIXTURE.read_bytes())
    version_result = execute_kicad_cli(
        image, ("kicad-cli", "version"), tmp_path, home_directory="version"
    )
    assert version_result.returncode == 0 and version_result.stdout.strip() == version
    output = tmp_path / "series-fuse.xml"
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
            "nets": ("VIN", "OUTPUT"),
        }
    )
    for bound, expected in ((20, "PASS"), (19, "FAIL")):
        selected = selectivity().model_copy(
            update={"maximum_downstream_total_a2s": bound, "minimum_upstream_pre_arcing_a2s": 21}
        )
        updated = entry.model_copy(
            update={"fuse_interrupting": rating.model_copy(update={"selectivity": selected})}
        )
        checks = component_power_rating_checks(
            spec.model_copy(update={"requirements": (updated,)}), observed
        )
        result = next(c for c in checks if c.id.endswith("/fuse-selectivity-clearing-consistency"))
        assert result.status == expected, checks
