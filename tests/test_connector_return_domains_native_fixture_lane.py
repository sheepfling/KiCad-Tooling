"""Exact-version native export for unlike connector return domains."""

from __future__ import annotations

import hashlib
import os
import shutil
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_policy_models import (
    DesignLintPolicy,
    DesignLintRuleOverride,
)
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.validate import read_netlist
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

RULE_ID = "connector.return_domains_across_interfaces"
FIXTURE_ROOT = Path(__file__).parent / "fixtures/design_lint/connector-return-domains-native"
FIXTURES = {
    "fault": "cross-interface-fault.kicad_sch",
    "control": "cross-interface-control.kicad_sch",
}
EXPECTED_SOURCE_HASHES = {
    "fault": "3eb67ef6754b73b23d6ddaddbce13b4a3c174f5d2ae7cc37a143628dbe68c089",
    "control": "af19851f835d1586c3912520e491f2010a76007e3beb3eda261063c43b53a779",
}

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.return_path_lint,
]


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_cross_interface_return_fixture_sources_are_digest_pinned() -> None:
    assert {
        case: hashlib.sha256((FIXTURE_ROOT / filename).read_bytes()).hexdigest()
        for case, filename in FIXTURES.items()
    } == EXPECTED_SOURCE_HASHES


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.design_lint_rule(rule_id="connector.repeated_pin_function")
@pytest.mark.native_kicad
@pytest.mark.slow
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="digest-pinned native connector fixtures run in package acceptance",
)
@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_cross_interface_return_fault_and_common_control_are_repeatable(
    tmp_path: Path,
    version: str,
) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    work = tmp_path / version.replace(".", "-")
    source_dir = work / "source"
    output_dir = work / "output"
    source_dir.mkdir(parents=True)
    output_dir.mkdir()

    version_command = execute_kicad_cli(
        image,
        ("kicad-cli", "version"),
        work,
        home_directory=f"cross-interface-returns-version-{version}",
    )
    assert version_command.returncode == 0
    assert version_command.stdout.strip() == version

    reports: dict[str, DesignLintReport] = {}
    observed_by_case: dict[str, NetlistContract] = {}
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
                home_directory=f"cross-interface-returns-{version}-{case}-{run}",
            )
            assert command.returncode == 0, command.model_dump_json(indent=2)
            exports.append((read_netlist(output), digest(output)))
        first, repeat = exports
        assert first[0] == repeat[0]
        observed = first[0]
        observed_by_case[case] = observed

        expected_metadata = {
            "J1": ("Synthetic USB interface", "Synthetic:USB"),
            "J2": ("Synthetic UART interface", "Synthetic:UART"),
            "J3": ("Synthetic RS-485 interface", "Synthetic:RS485"),
            "J4": ("Synthetic unpopulated interface", "Synthetic:Unused"),
        }
        for reference, (value, footprint) in expected_metadata.items():
            assert observed.components[reference].value == value
            assert observed.components[reference].footprint == footprint
            assert observed.component_pin_numbers[reference] == tuple(
                str(pin) for pin in range(1, 10)
            )
            for pin in ("7", "9"):
                assert observed.pin_functions[f"{reference}.{pin}"] == "GND"
                assert observed.pin_electrical_types[f"{reference}.{pin}"] == "passive"
            assert observed.pin_functions[f"{reference}.1"] == "VBUS"
            assert observed.pin_electrical_types[f"{reference}.1"] == "power_in"
        assert "J4" in observed.dnp_components

        project_id = f"synthetic-cross-interface-return-domains-{case}-{version}"
        coach = ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id=project_id,
            observed=observed,
            netlist_sha256=first[1],
        )
        policy = DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="review",
                    reason="Synthetic native fixture checks cross-interface return review.",
                ),
            )
        )
        reports[case] = evaluate(project_id, coach, policy)

    fault_findings = tuple(item for item in reports["fault"].findings if item.rule_id == RULE_ID)
    assert len(fault_findings) == 1
    assert fault_findings[0].evidence == {
        "RS485_RETURN": ("J3.7", "J3.9"),
        "UART_0V": ("J2.7", "J2.9"),
        "USB_GND": ("J1.7", "J1.9"),
    }
    supply_findings = tuple(
        item
        for item in reports["fault"].findings
        if item.rule_id == "connector.repeated_pin_function"
        and {"J1.1", "J2.1", "J3.1"} <= set(item.evidence)
    )
    assert len(supply_findings) == 1
    assert supply_findings[0].evidence["J1.1"] == ("USB_VBUS_IN",)
    assert supply_findings[0].evidence["J2.1"] == ("SERIAL_VBUS_IN",)
    assert supply_findings[0].evidence["J3.1"] == ("RS485_VBUS_IN",)
    assert not any(item.rule_id == RULE_ID for item in reports["control"].findings)
    control_vbus_findings = tuple(
        item
        for item in reports["control"].findings
        if item.rule_id == "connector.repeated_pin_function"
        and {"J1.1", "J2.1", "J3.1"} <= set(item.evidence)
    )
    assert not control_vbus_findings, [
        (item.subject, dict(item.evidence)) for item in reports["control"].findings
    ]
    assert not any(
        item.rule_id == "connector.repeated_pin_function" for item in reports["control"].findings
    )
    assert observed_by_case["control"].nets["COMMON_RETURN"] == tuple(
        f"J{reference}.{pin}" for reference in range(1, 5) for pin in (7, 9)
    )
