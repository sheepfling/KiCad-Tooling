"""Exact-version native evidence for exact VREF power-input review candidates."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.power_pin_paths import power_inputs_without_supported_source_paths
from kicad_tooling.validate import read_netlist
from tests.design_lint_fixtures.power_input_paths import RULE_ID, lint_report
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_POWER_PATH_FIXTURES") != "1",
        reason="native power-path fixtures run in the digest-pinned package acceptance lane",
    ),
]

FIXTURES = Path(__file__).parent / "fixtures/design_lint/power-reference-input-native"
EXPECTED_SOURCE_HASHES = {
    "fault.kicad_sch": "20a04fc6c541ed1ffdb91ae2521734adc1bc6a11d7525070506fdef2277d470b",
    "control.kicad_sch": "77796fc1b67d85c9a301b3cb06cc659f8e69bd5e4ca737340b054efa8adef594",
}


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("kicad_version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_exact_vref_power_input_fault_and_source_control_export_repeatably(
    tmp_path: Path,
    kicad_version: str,
) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[kicad_version]
    work = tmp_path.resolve()
    inputs = work / "fixtures"
    outputs = work / "build/native"
    inputs.mkdir()
    outputs.mkdir(parents=True)
    for name, expected_hash in EXPECTED_SOURCE_HASHES.items():
        source = FIXTURES / name
        assert hashlib.sha256(source.read_bytes()).hexdigest() == expected_hash
        (inputs / name).write_bytes(source.read_bytes())

    version = execute_kicad_cli(
        image,
        ("kicad-cli", "version"),
        work,
        home_directory=f"vref-input-{kicad_version}-version",
    )
    assert version.returncode == 0, version.model_dump_json(indent=2)
    assert version.stdout.strip() == kicad_version

    reports: dict[tuple[str, str], DesignLintReport] = {}
    netlists = {}
    for case in ("fault", "control"):
        for run in ("first", "repeat"):
            output = outputs / f"{case}.{run}.netlist.xml"
            command = execute_kicad_cli(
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
                    str(inputs / f"{case}.kicad_sch"),
                ),
                work,
                home_directory=f"vref-input-{kicad_version}-{case}-{run}",
            )
            assert command.returncode == 0, command.model_dump_json(indent=2)
            observed = read_netlist(output)
            netlists[(case, run)] = observed
            reports[(case, run)] = lint_report(observed)

    for case in ("fault", "control"):
        assert netlists[(case, "first")] == netlists[(case, "repeat")]

    fault = netlists[("fault", "first")]
    control = netlists[("control", "first")]
    assert fault.nets["VREF"] == ("U1.2",)
    assert fault.pin_electrical_types["U1.2"] == "power_in"
    assert {"U1.2", "P1.1"}.issubset(control.nets["VREF"])
    assert control.pin_electrical_types["U1.2"] == "power_in"
    assert control.pin_electrical_types["P1.1"] == "power_out"

    for run in ("first", "repeat"):
        fault_report = reports[("fault", run)]
        control_report = reports[("control", run)]
        assert fault_report.status == "REVIEW"
        assert len([item for item in fault_report.findings if item.rule_id == RULE_ID]) == 1
        assert control_report.status == "PASS", control_report.issues
        assert RULE_ID not in {item.rule_id for item in control_report.findings}
    assert len(power_inputs_without_supported_source_paths(fault)) == 1
    assert not power_inputs_without_supported_source_paths(control)
