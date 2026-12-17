"""Native KiCad exports preserve bounded parallel resistor topology."""

import hashlib
import os
import shutil
from fractions import Fraction
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from kicad_tooling.hwrepo.resistor_parallel_chains import parallel_resistor_chains
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_RESISTOR_PARALLEL_FIXTURES") != "1",
        reason="native resistor fixtures require the pinned Docker lane",
    ),
]

FIXTURES = {
    "control": "b27f03fcc65ceaa236acfdb27df28aa1f91be6c211897a0ae84a8e8b5102a278",
    "fault": "0dfea461cb5a793cfb02d797eb3325c773e7e5ac17fa3961dae4ae97b74ab7b0",
}


@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
def test_native_parallel_branches(tmp_path: Path, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    version_result = execute_kicad_cli(
        image, ("kicad-cli", "version"), tmp_path, home_directory="parallel"
    )
    assert version_result.returncode == 0
    assert (version_result.stdout or "").strip() == version
    fixture_dir = Path(__file__).parent / "fixtures/design_lint/resistor-parallel-native"
    for case, digest in FIXTURES.items():
        source = fixture_dir / f"{case}.kicad_sch"
        assert hashlib.sha256(source.read_bytes()).hexdigest() == digest
        schematic = tmp_path / source.name
        shutil.copyfile(source, schematic)
        output = tmp_path / f"{case}.xml"
        result = execute_kicad_cli(
            image,
            (
                "kicad-cli",
                "sch",
                "export",
                "netlist",
                "--format",
                "kicadxml",
                "--output",
                str(output),
                str(schematic),
            ),
            tmp_path,
            home_directory="parallel",
        )
        assert result.returncode == 0, result.stderr
        observed = read_netlist(output)
        equivalent = parallel_resistor_chains(observed, ("A", "B"), 2, frozenset())
        assert equivalent.resistance == (Fraction(4, 5) if case == "fault" else Fraction(8, 5))
