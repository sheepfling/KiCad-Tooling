"""Check mapped voltage labels using pinned native KiCad exports."""

import hashlib
import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.connector_mapped_voltage_labels import mapped_voltage_label_mismatches
from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from tests.design_lint_fixtures.connector_mapped_signal_sharing import signal_sharing_coverage
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id="connector.mapped_supply_voltage_label_mismatch"),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_MAPPED_VOLTAGE_LABELS") != "1",
        reason="Requires pinned native KiCad images",
    ),
]


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_mapped_voltage_labels(tmp_path: Path, version: str) -> None:
    original = (
        Path(__file__).parent / "fixtures/design_lint/mapped-named-supply-split/split.kicad_sch"
    ).read_bytes()
    assert hashlib.sha256(original).hexdigest() == (
        "f8f6f2b685fa48ccf465cc3c7c0b0810ec4609a5b98f89ef7fcb6d6aa2f8ab55"
    )
    for index, label in enumerate(("+5V", "+3.3V")):
        source = tmp_path / f"mapped-{index}.kicad_sch"
        source.write_text(original.decode().replace('"SUPPLY_A"', f'"{label}"'))
        output = tmp_path / f"mapped-{index}.xml"
        result = execute_kicad_cli(
            PINNED_NATIVE_KICAD_IMAGES[version],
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
            home_directory=f"mapped-voltage-{index}",
        )
        assert result.returncode == 0, result.model_dump_json(indent=2)
        observed = read_netlist(output)
        assert observed.nets[label] == ("J1.1",)
        coverage = signal_sharing_coverage(
            observed, roles=("supply", "supply"), voltage_domains=("3V3", "3V3")
        )
        findings = mapped_voltage_label_mismatches(observed, coverage)
        assert len(findings) == int(index == 0)
        if findings:
            assert findings[0].contact.component_pin == "J1.1"
