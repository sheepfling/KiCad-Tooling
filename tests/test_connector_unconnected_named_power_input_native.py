"""Exact-version native source fixture for custom-function power-input opens."""

from __future__ import annotations

import hashlib
import os
import shutil
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.validate import read_netlist
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

RULE_ID = "connector.unconnected_named_power_input"
FIXTURE_ROOT = (
    Path(__file__).parent / "fixtures/design_lint/connector-unconnected-named-power-input-native"
)
FIXTURES = {"fault": "fault.kicad_sch", "control": "control.kicad_sch"}
EXPECTED_SOURCE_HASHES = {
    "fault": "3de183b920219bd04c59871b3c28b02be5375ed9e124bba6bc135e7a4d4a562a",
    "control": "e8af50813f72d4352121824072bb248bc3405916f149bf8abc51c8756a0c1b43",
}

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_named_power_input_fixture_sources_match_reviewed_hashes() -> None:
    assert {
        case: hashlib.sha256((FIXTURE_ROOT / filename).read_bytes()).hexdigest()
        for case, filename in FIXTURES.items()
    } == EXPECTED_SOURCE_HASHES


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.native_kicad
@pytest.mark.slow
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="digest-pinned native connector fixtures run in package acceptance",
)
@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_custom_named_power_input_fault_and_assigned_control_repeatably(
    tmp_path: Path,
    version: str,
) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    work = tmp_path / version.replace(".", "-")
    source_dir = work / "source"
    output_dir = work / "output"
    source_dir.mkdir(parents=True)
    output_dir.mkdir()

    version_result = execute_kicad_cli(
        image,
        ("kicad-cli", "version"),
        work,
        home_directory=f"named-power-input-version-{version}",
    )
    assert version_result.returncode == 0
    assert version_result.stdout.strip() == version

    reports = {}
    observations = {}
    for case, filename in FIXTURES.items():
        original = FIXTURE_ROOT / filename
        assert hashlib.sha256(original.read_bytes()).hexdigest() == EXPECTED_SOURCE_HASHES[case]
        source = source_dir / filename
        shutil.copyfile(original, source)
        source.chmod(0o444)
        exports = []
        for run in ("first", "repeat"):
            output = output_dir / f"{case}-{run}.netlist.xml"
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
                    str(source),
                ),
                work,
                home_directory=f"named-power-input-{version}-{case}-{run}",
            )
            assert command.returncode == 0, command.model_dump_json(indent=2)
            exports.append((read_netlist(output), digest(output)))
        first, repeat = exports
        assert first[0] == repeat[0]
        observed = first[0]
        observations[case] = observed
        assert observed.components["J1"].value == "Synthetic named power-input port"
        assert observed.component_pin_numbers["J1"] == ("1", "2")
        assert observed.pin_functions["J1.1"] == "USB_VBUS"
        assert observed.pin_electrical_types["J1.1"] == "power_in"
        assert "J2" in observed.dnp_components

        project_id = f"synthetic-named-power-input-{case}-{version}"
        coach = ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id=project_id,
            observed=observed,
            netlist_sha256=first[1],
        )
        reports[case] = evaluate(project_id, coach, DesignLintPolicy())

    fault = reports["fault"]
    finding = next(item for item in fault.findings if item.rule_id == RULE_ID)
    assert fault.status == "REVIEW"
    assert finding.evidence == {
        "J1.1": (),
        "native_pin_function": ("USB_VBUS",),
        "pin_electrical_type": ("power_in",),
        "symbol": ("Lint:NamedPowerInputPort",),
    }
    assert not any(item.rule_id == RULE_ID for item in reports["control"].findings)
    assert observations["control"].nets["+5V"] == ("J1.1", "J2.1")
