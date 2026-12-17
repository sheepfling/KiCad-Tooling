"""Native KiCad exports preserve bounded parallel resistor topology."""

import hashlib
import os
import shutil
from fractions import Fraction
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from kicad_tooling.hwrepo.resistor_parallel_chains import (
    parallel_chain_result,
    parallel_resistor_chains,
)
from kicad_tooling.hwrepo.resistor_tolerance_models import ResistorTolerance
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
    "control": "272d0c37b556f95897b3174f7cbdb70c79cabe57dd93f70fa4bd2870eb16ca94",
    "fault": "070d02ed59149910fc8462537c661133e87e586c10220aad9207b7608af6d10d",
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
        references = {ref for branch in equivalent.branches for ref in branch}
        tolerances = tuple(
            ResistorTolerance(
                reference=ref,
                fraction=0.1,
                basis="Synthetic",
                expected_part_id=f"SYN-{ref}",
                expected_footprint="Synthetic:0603",
            )
            for ref in sorted(references)
        )
        status, _ = parallel_chain_result(
            equivalent, 0.75, observed=observed, nets=("A", "B"), tolerances=tolerances
        )
        assert status == ("FAIL" if case == "fault" else "PASS")

        stress_limits = tuple(
            item.model_copy(
                update={
                    "allowable_current_a": 10,
                    "current_basis": "Synthetic DC current",
                    "allowable_voltage_v": 2,
                    "voltage_basis": "Synthetic working voltage",
                    "allowable_power_w": 100,
                    "power_basis": "Synthetic derated power",
                }
            )
            for item in tolerances
        )
        stress_status, _ = parallel_chain_result(
            equivalent,
            0,
            observed=observed,
            nets=("A", "B"),
            tolerances=stress_limits,
            maximum_terminal_voltage_v=1,
        )
        assert stress_status == "PASS"
        restricted = tuple(
            item.model_copy(update={"allowable_voltage_v": 0.01}) for item in stress_limits
        )
        review_status, detail = parallel_chain_result(
            equivalent,
            0,
            observed=observed,
            nets=("A", "B"),
            tolerances=restricted,
            maximum_terminal_voltage_v=1,
        )
        assert review_status == "NOT_RUN"
        assert "voltage bounds" in detail

        restricted_current = tuple(
            item.model_copy(update={"allowable_current_a": 0.01}) for item in stress_limits
        )
        current_status, current_detail = parallel_chain_result(
            equivalent,
            0,
            observed=observed,
            nets=("A", "B"),
            tolerances=restricted_current,
            maximum_terminal_voltage_v=1,
        )
        assert current_status == "NOT_RUN"
        assert "current bounds" in current_detail
