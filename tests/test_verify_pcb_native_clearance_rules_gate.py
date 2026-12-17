"""Exercise authored native clearance rule coverage through project gates."""

import json
from collections.abc import Callable
from typing import Any
from unittest.mock import patch

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import (
    CheckEvidence,
    CommandEvidence,
    DesignLintIgnore,
    DesignLintPolicy,
    ProjectManifest,
    ProjectTestContract,
    ValidationSummary,
)
from kicad_tooling.hwrepo.pcb_creepage_rule_models import PcbCreepageRuleMap
from kicad_tooling.hwrepo.pcb_physical_clearance_rule_models import PcbPhysicalClearanceRuleMap
from kicad_tooling.hwrepo.pcb_physical_hole_rule_models import PcbPhysicalHoleClearanceRuleMap
from tests import verify_component_peer_gate_support as gates
from tests import verify_component_power_pin_gate_support as native_gates
from tests.test_connector_contact_ratings import netlist

pytestmark = [pytest.mark.template_checkout, pytest.mark.design_lint, pytest.mark.pcb_lint]

CASES = (
    (
        "pcb.creepage_rule_underconfigured",
        "pcb_creepage_rule_map",
        PcbCreepageRuleMap(
            basis="Synthetic review", rule_name="REVIEWED", minimum_creepage_nm=300000
        ),
        "creepage",
    ),
    (
        "pcb.physical_clearance_rule_underconfigured",
        "pcb_physical_clearance_rule_map",
        PcbPhysicalClearanceRuleMap(
            basis="Synthetic review", rule_name="REVIEWED", minimum_clearance_nm=300000
        ),
        "physical_clearance",
    ),
    (
        "pcb.physical_hole_clearance_rule_underconfigured",
        "pcb_physical_hole_clearance_rule_map",
        PcbPhysicalHoleClearanceRuleMap(
            basis="Synthetic review", rule_name="REVIEWED", minimum_clearance_nm=300000
        ),
        "physical_hole_clearance",
    ),
)


def _add_drc_receipt(
    original: Callable[..., Any], root, output, cli, projects, observed, preserve_contract_metadata
):
    result = original(root, output, cli, projects, observed, preserve_contract_metadata)
    directory = output / "controller"
    summary_path = directory / "summary.json"
    summary = read_model(summary_path, ValidationSummary)
    netlist_command = directory / "netlist.command.json"
    write_model(
        netlist_command,
        CommandEvidence(
            argv=("synthetic-kicad-cli",),
            started_utc="synthetic",
            returncode=0,
        ),
    )
    summary = summary.model_copy(
        update={
            "timestamp_utc": "synthetic",
            "artifacts_sha256": {
                **summary.artifacts_sha256,
                "netlist.command.json": digest(netlist_command),
            },
        }
    )
    board = root / "examples/projects/controller/kicad/controller.kicad_pcb"
    report = directory / "drc.json"
    command = directory / "drc.command.json"
    report.write_text(
        json.dumps(
            {
                "$schema": "https://schemas.kicad.org/drc.v1.json",
                "kicad_version": summary.checks["toolchain"].observed_version,
                "source": str(board),
                "included_severities": ["error", "warning", "exclusion"],
                "ignored_checks": [
                    {"key": key}
                    for key in read_model(
                        root / "examples/projects/controller/tests/contract.json",
                        ProjectTestContract,
                    ).validation.expected_ignored_checks.drc
                ],
                "violations": [],
                "unconnected_items": [],
                "schematic_parity": [],
            }
        )
    )
    write_model(
        command,
        CommandEvidence(
            argv=(
                "kicad-cli",
                "pcb",
                "drc",
                "--format",
                "json",
                "--severity-all",
                "--exit-code-violations",
                "--schematic-parity",
                "--refill-zones",
                "--output",
                str(report),
                str(board),
            ),
            started_utc="synthetic",
            returncode=0,
        ),
    )
    write_model(
        summary_path,
        summary.model_copy(
            update={
                "checks": {
                    **summary.checks,
                    "drc": CheckEvidence(status="PASS", returncode=0, findings=0),
                },
                "artifacts_sha256": {
                    **summary.artifacts_sha256,
                    "drc.json": digest(report),
                    "drc.command.json": digest(command),
                },
            }
        ),
    )
    return result


@pytest.mark.parametrize(
    ("rule_id", "field", "requirement", "constraint"),
    tuple(
        pytest.param(*case, marks=pytest.mark.design_lint_rule(rule_id=case[0])) for case in CASES
    ),
    ids=("creepage", "physical", "physical-hole"),
)
@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("decision", ("review", "block", "off", "ignore", "control"))
def test_native_rule_coverage_through_project_gates(
    tmp_path, monkeypatch, rule_id, field, requirement, constraint, gate, decision
):
    project = gates.create_component_peer_lint_project(tmp_path / "repository")
    contract_path = project / "examples/projects/controller/tests/contract.json"
    contract = read_model(contract_path, ProjectTestContract)
    policy = (contract.design_lint or DesignLintPolicy()).model_copy(update={field: requirement})
    write_model(contract_path, contract.model_copy(update={"design_lint": policy}))
    board = project / "examples/projects/controller/kicad/controller.kicad_pcb"
    board.with_suffix(".kicad_dru").write_text(
        f'(version 1) (rule "REVIEWED" (severity error) (constraint {constraint} (min '
        + ("0.3mm" if decision == "control" else "0.2mm")
        + ")))"
    )
    manifest_path = project / "examples/projects/controller/project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "required_inputs": (*manifest.required_inputs, "kicad/controller.kicad_dru"),
            }
        ),
    )

    original = native_gates._write_synthetic_native_evidence
    run_number = 0

    def run():
        nonlocal run_number
        run_number += 1
        return gates.run_component_peer_lint_gate(
            project,
            rule_id=rule_id,
            gate=gate,
            observed=netlist(),
            output_name=f"{constraint}-{gate}-{decision}-{run_number}",
            require_peer_pin_coverage=False,
            preserve_contract_metadata=True,
        )

    with patch.object(
        native_gates,
        "_write_synthetic_native_evidence",
        side_effect=lambda *args: _add_drc_receipt(original, *args),
    ):
        if decision in {"block", "off"}:
            gates.set_component_peer_rule_policy(
                project, rule_id=rule_id, mode=decision, reason="Synthetic review"
            )
        if decision == "ignore":
            baseline = run()
            (finding,) = (item for item in baseline.findings if item.rule_id == rule_id)
            gates.set_component_peer_rule_policy(
                project,
                rule_id=rule_id,
                mode=None,
                reason="Synthetic review",
                ignores=(
                    DesignLintIgnore(
                        rule_id=rule_id,
                        fingerprint=finding.fingerprint,
                        reason="Synthetic exception",
                    ),
                ),
            )
        report = run()
        if decision == "ignore":
            (current,) = (item for item in report.findings if item.rule_id == rule_id)
            assert current.fingerprint == finding.fingerprint, {
                k: (finding.evidence.get(k), current.evidence.get(k))
                for k in finding.evidence
                if finding.evidence.get(k) != current.evidence.get(k)
            }
    findings = tuple(item for item in report.findings if item.rule_id == rule_id)
    if decision in {"off", "control"}:
        assert not findings, report.issues
    else:
        (finding,) = findings
        assert finding.mode == ("block" if decision == "block" else "review")
        assert finding.disposition == ("IGNORED" if decision == "ignore" else "OPEN")
        assert finding.evidence["rule_name"] == ("REVIEWED",)
