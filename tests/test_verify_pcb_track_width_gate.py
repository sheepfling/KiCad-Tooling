"""Exercise finished track-width bounds through project verification gates."""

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
from kicad_tooling.hwrepo.models import DesignLintIgnore, ProjectTestContract
from kicad_tooling.hwrepo.project_models import ProjectKind
from tests.test_connector_contact_ratings import netlist
from tests.test_pcb_track_width import coverage, mapping, requirement, snapshot, track
from tests.verify_component_peer_gate_support import (
    ProjectGate,
    create_component_peer_lint_project,
    run_component_peer_lint_gate,
    set_component_peer_rule_policy,
)

RULE = "pcb.minimum_track_width"
pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("decision", ("review", "block", "off", "ignore", "control"))
def test_finished_width_reaches_project_gates(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, gate: ProjectGate, decision: str
) -> None:
    project = create_component_peer_lint_project(tmp_path / "repository")
    path = project / "examples/projects/controller/tests/contract.json"
    contract = read_model(path, ProjectTestContract)
    spec = mapping(
        requirement(minimum_um=249).model_copy(
            update={
                "maximum_width_um": 251,
                "maximum_width_gain_nm": 1000 if decision == "control" else 1001,
                "width_gain_basis": "Synthetic fabrication growth",
                "copper_layers": ("F.Cu",),
            }
        )
    )
    policy = (contract.design_lint or DesignLintPolicy()).model_copy(
        update={"pcb_track_width_map": spec}
    )
    write_model(path, contract.model_copy(update={"design_lint": policy}))

    def scan(root, config, coach, policy, native_summary):
        del native_summary
        board_path = Path(config.project).with_suffix(".kicad_pcb")
        observed = snapshot(track("001", "VDD", 250_000)).model_copy(
            update={
                "board_sha256": digest(root / board_path),
                "kicad_version": config.kicad_version,
                "image": config.image,
            }
        )
        report = coverage(spec, observed).model_copy(
            update={"board_path": board_path.as_posix(), "netlist_sha256": coach.netlist_sha256}
        )
        return replace(
            unconfigured_pcb_geometry_reports(project_kind=ProjectKind.PCB, inventory_mode="off"),
            track_width=report,
        )

    monkeypatch.setattr(design_lint_project_inspection, "scan_pcb_geometry", scan)
    observed = netlist()

    def run(selected_gate: ProjectGate, name: str):
        return run_component_peer_lint_gate(
            project,
            rule_id=RULE,
            gate=selected_gate,
            observed=observed,
            output_name=name,
            require_peer_pin_coverage=False,
            preserve_contract_metadata=True,
        )

    if decision == "ignore":
        baseline = run("verify", "width-baseline")
        (finding,) = (item for item in baseline.findings if item.rule_id == RULE)
        set_component_peer_rule_policy(
            project,
            rule_id=RULE,
            mode=None,
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE, fingerprint=finding.fingerprint, reason="Synthetic exception"
                ),
            ),
            reason="Synthetic review",
        )
    elif decision in {"block", "off"}:
        set_component_peer_rule_policy(
            project, rule_id=RULE, mode=decision, reason="Synthetic review"
        )
    report = run(gate, f"width-{gate}-{decision}")
    findings = [item for item in report.findings if item.rule_id == RULE]
    if decision in {"control", "off"}:
        assert not findings
        assert report.pcb_track_width.status == ("DISABLED" if decision == "off" else "COMPLETE")
    else:
        (finding,) = findings
        assert finding.disposition == ("IGNORED" if decision == "ignore" else "OPEN")
        assert finding.mode == ("block" if decision == "block" else "review")
        assert finding.evidence["above_maximum_track_uuids"] == (
            "00000000-0000-0000-0000-000000000001",
        )
        if decision == "block":
            assert report.status == "FAIL"
