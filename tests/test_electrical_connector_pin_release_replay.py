"""Retained electrical evidence replays authored connector pin topology."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract
from kicad_tooling.hwrepo.electrical_report_models import ElectricalAnalysisReport
from kicad_tooling.hwrepo.electrical_runner import analyze
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.native_project_validation_models import ValidationSummary
from kicad_tooling.hwrepo.pin_connectivity_models import PinConnectivityAnalysis
from kicad_tooling.hwrepo.releasing import reference
from tests.electrical_contract_consistency_support import (
    pin_connectivity_requirement,
    pin_relationship_rule,
)
from tests.electrical_evidence_support import ElectricalEvidenceWorkspace
from tests.electrical_evidence_support import (
    electrical_evidence_workspace as _electrical_evidence_workspace_fixture,  # noqa: F401  # pyright: ignore[reportUnusedImport]
)
from tests.electrical_simulation_support import ISLAND, PROJECT
from tests.verify_design_lint_support import synthetic_connector_native

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
    pytest.mark.evidence_lint,
    pytest.mark.slow,
]

RETURN_PINS = tuple(f"J{reference}.{pin}" for reference in range(1, 5) for pin in ("7", "9"))
NATIVE_SUMMARY = Path("build/native/controller/summary.json")


def _db9_netlist(workspace: ElectricalEvidenceWorkspace, scenario: str) -> str:
    output = workspace.root / f"build/synthetic-native-{scenario}"
    synthetic_connector_native(
        workspace.root,
        output,
        "synthetic-kicad-cli",
        (PROJECT,),
        scenario=scenario,
    )
    return (output / PROJECT / "netlist.xml").read_text(encoding="utf-8")


def _common_return_requirement() -> PinConnectivityAnalysis:
    return pin_connectivity_requirement(
        pin_relationship_rule(
            "all-ports-common-return",
            "common_net",
            RETURN_PINS,
            net="0V PWM",
        )
    )


def _replace_native_netlist(workspace: ElectricalEvidenceWorkspace, netlist_xml: str) -> Path:
    summary_path = workspace.root / NATIVE_SUMMARY
    netlist_path = summary_path.parent / "netlist.xml"
    netlist_path.write_text(netlist_xml, encoding="utf-8")
    summary = read_model(summary_path, ValidationSummary)
    write_model(
        summary_path,
        summary.model_copy(
            update={
                "artifacts_sha256": {
                    **summary.artifacts_sha256,
                    "netlist.xml": digest(netlist_path),
                }
            }
        ),
    )
    workspace.native = reference(workspace.root, summary_path)
    return summary_path


def test_db9_contract_passes_replay_only_for_the_authored_common_return(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    workspace = electrical_evidence_workspace
    common_netlist = _db9_netlist(workspace, "four-port-db9-pwm-control")
    report = workspace.run_native_requirement(
        contract_field="pin_connectivity",
        requirement=_common_return_requirement(),
        netlist_xml=common_netlist,
        output_name="db9-common-return",
    )
    assert report.status == "PASS"
    workspace.verify()

    summary_path = _replace_native_netlist(
        workspace,
        _db9_netlist(workspace, "four-port-db9-pwm-fault"),
    )
    output = workspace.root / "build/electrical/db9-split-return"
    failed = analyze(
        workspace.root,
        PROJECT,
        output,
        native_summary=summary_path,
        ngspice=str(workspace.simulator),
    )
    workspace.output = output
    workspace.path = output / "electrical.json"
    checks = {check.id: check for check in failed.checks}
    check = checks["pin-connectivity/all-ports-common-return"]
    assert failed.status == "FAIL"
    assert check.status == "FAIL"
    assert "J1.7" in check.detail and "J4.9" in check.detail
    with pytest.raises(ValueError, match="did not pass"):
        workspace.verify()

    forged = read_model(workspace.path, ElectricalAnalysisReport)
    write_model(workspace.path, forged.model_copy(update={"status": "PASS"}))
    with pytest.raises(ValueError, match="Retained electrical checks fail or omit"):
        workspace.verify()


def test_db9_contract_replay_rejects_changed_authored_pin_requirement(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="pin_connectivity",
        requirement=_common_return_requirement(),
        netlist_xml=_db9_netlist(workspace, "four-port-db9-pwm-control"),
        output_name="db9-requirement-drift",
    )
    assert report.status == "PASS"
    workspace.verify()

    contract_path = workspace.root / ISLAND / "tests/electrical.json"
    contract = read_model(contract_path, ElectricalAnalysisContract)
    changed_requirement = pin_connectivity_requirement(
        pin_relationship_rule(
            "all-ports-common-return",
            "common_net",
            RETURN_PINS,
            net="COMMON_RETURN",
        )
    )
    write_model(
        contract_path,
        contract.model_copy(update={"pin_connectivity": changed_requirement}),
    )

    with pytest.raises(ValueError, match="inputs differ from reviewed source/model bindings"):
        workspace.verify()
