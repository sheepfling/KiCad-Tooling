"""Exact-version native coverage for four connector peers with two return pins."""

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

RULE_ID = "connector.footprint_named_return_assignment_divergence"
FIXTURE_ROOT = (
    Path(__file__).parent / "fixtures/design_lint/connector-footprint-named-return-four-peer-native"
)
FIXTURES = {
    "fault": "four-peer-multi-pin-fault.kicad_sch",
    "control": "four-peer-multi-pin-control.kicad_sch",
}
EXPECTED_SOURCE_HASHES = {
    "fault": "c70c51d9fc09cac9bb582f74c10d8f7fef51dc1b24031913085d914d8c61a734",
    "control": "9f0f577fc87bc51908548d0cc338ae9dd88ff63d97c769b2df893683d8c9ed87",
}

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.interface_lint]


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_four_peer_return_fixture_sources_are_digest_pinned() -> None:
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
def test_native_four_peer_two_return_pin_fault_control_are_repeatable(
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
        home_directory=f"named-return-four-peer-version-{version}",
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
                home_directory=f"named-return-four-peer-{version}-{case}-{run}",
            )
            assert command.returncode == 0, command.model_dump_json(indent=2)
            exports.append((read_netlist(output), digest(output)))
        first, repeat = exports
        assert first[0] == repeat[0]
        observed = first[0]
        observed_by_case[case] = observed
        for reference in ("J1", "J2", "J3", "J4"):
            assert observed.components[reference].value == "Synthetic DB9 connector"
            assert observed.components[reference].footprint == "Synthetic:DB9"
            assert observed.component_pin_numbers[reference] == tuple(
                str(pin) for pin in range(1, 10)
            )
            assert observed.pin_functions[f"{reference}.7"] == "GND"
            assert observed.pin_functions[f"{reference}.9"] == "GND"
            assert observed.pin_electrical_types[f"{reference}.7"] == "passive"
            assert observed.pin_electrical_types[f"{reference}.9"] == "passive"

        project_id = f"synthetic-named-return-four-peer-{case}-{version}"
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
                    reason="Synthetic native fixture exercises the opt-in heuristic",
                ),
            )
        )
        reports[case] = evaluate(project_id, coach, policy)

    fault = reports["fault"]
    findings = tuple(item for item in fault.findings if item.rule_id == RULE_ID)
    assert len(findings) == 2
    assert {item.evidence["pin_number"] for item in findings} == {("7",), ("9",)}
    for finding in findings:
        pin_number = finding.evidence["pin_number"][0]
        assert finding.evidence["assignments"] == tuple(
            f"J{port}.{pin_number}=0V PWM {port}" for port in range(1, 5)
        )
        assert finding.evidence["symbols"] == ("Lint:DB9A", "Lint:DB9B")
    control = reports["control"]
    assert not any(item.rule_id == RULE_ID for item in control.findings)
    assert {
        name: pins for name, pins in observed_by_case["control"].nets.items() if name == "0V PWM"
    } == {"0V PWM": tuple(f"J{port}.{pin}" for port in range(1, 5) for pin in (7, 9))}
