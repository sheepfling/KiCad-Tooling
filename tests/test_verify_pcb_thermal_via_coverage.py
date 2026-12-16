"""Exercise authored thermal-via coverage through project verification gates."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from kicad_tooling.hwrepo import design_lint_project_inspection
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_pcb_geometry_scan_defaults import (
    unconfigured_pcb_geometry_reports,
)
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import (
    ComponentContract,
    DesignLintIgnore,
    DesignLintReport,
    NetlistContract,
    ProjectTestContract,
)
from kicad_tooling.hwrepo.pcb_thermal_via_coverage import pcb_thermal_via_coverage
from kicad_tooling.hwrepo.project_models import ProjectKind
from tests.pcb_thermal_via_support import snapshot, source_evidence, thermal_map
from tests.verify_component_peer_gate_support import (
    ProjectGate,
    create_component_peer_lint_project,
    run_component_peer_lint_gate,
    set_component_peer_rule_policy,
)

RULE = "pcb.thermal_via_coverage"

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


def _prepare(project: Path) -> None:
    path = project / "examples/projects/controller/tests/contract.json"
    contract = read_model(path, ProjectTestContract)
    policy = contract.design_lint or DesignLintPolicy()
    write_model(
        path,
        contract.model_copy(
            update={"design_lint": policy.model_copy(update={"pcb_thermal_via_map": thermal_map()})}
        ),
    )


def _scan_with_vias(monkeypatch: pytest.MonkeyPatch, count: int) -> None:
    def scan(root, config, coach, policy, native_summary):
        del native_summary
        board_path = Path(config.project).with_suffix(".kicad_pcb")
        observed = snapshot(connected_offsets_nm=tuple((i * 100000, 0) for i in range(count)))
        observed = observed.model_copy(
            update={
                "board_sha256": digest(root / board_path),
                "kicad_version": config.kicad_version,
                "image": config.image,
            }
        )
        evidence = replace(source_evidence(observed), board_path=board_path.as_posix())
        override = next((item for item in policy.rules if item.rule_id == RULE), None)
        report = pcb_thermal_via_coverage(
            policy.pcb_thermal_via_map,
            evidence=evidence,
            netlist_sha256=coach.netlist_sha256,
            netlist=coach.observed,
            mode="review" if override is None else override.mode,
        )
        return replace(
            unconfigured_pcb_geometry_reports(project_kind=ProjectKind.PCB, inventory_mode="off"),
            thermal_via=report,
        )

    monkeypatch.setattr(design_lint_project_inspection, "scan_pcb_geometry", scan)


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("decision", ("review", "block", "off", "ignore", "control"))
def test_thermal_via_policy_reaches_project_gates(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, gate: ProjectGate, decision: str
) -> None:
    project = create_component_peer_lint_project(tmp_path / "repository")
    _prepare(project)
    observed = NetlistContract(
        components={
            "U1": ComponentContract(value="Synthetic IC", footprint="Synthetic:ThermalPad")
        },
        nets={"PGND": ("U1.1",)},
        component_pin_numbers={"U1": ("1",)},
        component_symbols={"U1": "Synthetic:IC"},
    )
    _scan_with_vias(monkeypatch, 2 if decision == "control" else 1)
    if decision == "ignore":
        baseline = run_component_peer_lint_gate(
            project,
            rule_id=RULE,
            gate="verify",
            observed=observed,
            output_name="thermal-baseline",
            require_peer_pin_coverage=False,
            preserve_contract_metadata=True,
        )
        (finding,) = (item for item in baseline.findings if item.rule_id == RULE)
        set_component_peer_rule_policy(
            project,
            rule_id=RULE,
            mode=None,
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE,
                    fingerprint=finding.fingerprint,
                    reason="Synthetic reviewed exception",
                ),
            ),
            reason="Synthetic thermal review",
        )
    elif decision in {"block", "off"}:
        set_component_peer_rule_policy(
            project, rule_id=RULE, mode=decision, reason="Synthetic thermal policy"
        )
    report: DesignLintReport = run_component_peer_lint_gate(
        project,
        rule_id=RULE,
        gate=gate,
        observed=observed,
        output_name=f"thermal-{decision}-{gate}",
        require_peer_pin_coverage=False,
        preserve_contract_metadata=True,
    )
    findings = tuple(item for item in report.findings if item.rule_id == RULE)
    if decision == "control":
        assert report.pcb_thermal_via_coverage.status == "COMPLETE"
        assert not findings
    else:
        if decision == "off":
            assert not findings
            assert report.pcb_thermal_via_coverage.status == "DISABLED"
            return
        (finding,) = findings
        assert finding.disposition == {"ignore": "IGNORED"}.get(decision, "OPEN")
        if decision == "block":
            assert finding.mode == "block"
            assert report.status == "FAIL"
        assert report.pcb_thermal_via_coverage.status == (
            "DISABLED" if decision == "off" else "INCOMPLETE"
        )
