"""Source and receipt changes during electrical evidence verification are rejected."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import BaseModel

from kicad_tooling.hwrepo import (
    electrical_evidence_admission,
    electrical_evidence_closeout,
    electrical_simulation_replay,
)
from kicad_tooling.hwrepo.electrical import SimulationCase
from kicad_tooling.hwrepo.models import (
    ElectricalAnalysisReport,
    ElectricalCheck,
    GroundDomain,
    GroundingAnalysis,
    PowerAnalysis,
)
from kicad_tooling.hwrepo.project_configuration_sources import (
    capture_project_configuration_by_id,
)
from kicad_tooling.hwrepo.report_receipt_access import LoadedReportReceipt
from tests.contract_coach_support import NETLIST
from tests.electrical_evidence_support import ElectricalEvidenceWorkspace
from tests.electrical_evidence_support import (
    electrical_evidence_workspace as _electrical_evidence_workspace_fixture,  # noqa: F401  # pyright: ignore[reportUnusedImport]
)
from tests.electrical_simulation_support import ISLAND, PROJECT

pytestmark = [pytest.mark.evidence_lint, pytest.mark.slow, pytest.mark.template_checkout]


def test_report_capture_rejects_bytes_that_differ_from_the_release_reference(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    workspace = electrical_evidence_workspace
    original = electrical_evidence_admission.read_report_receipt

    def capture_changed_report(
        path: Path, model: type[BaseModel]
    ) -> LoadedReportReceipt[BaseModel]:
        saved = path.read_bytes()
        changed = json.loads(saved)
        changed["run_directory"] = f"{changed.get('run_directory', '')}-capture-race"
        path.write_text(json.dumps(changed), encoding="utf-8")
        try:
            return original(path, model)
        finally:
            path.write_bytes(saved)

    monkeypatch.setattr(
        electrical_evidence_admission, "read_report_receipt", capture_changed_report
    )
    with pytest.raises(ValueError, match="changed during receipt capture"):
        workspace.verify()


def test_report_changed_during_closeout_is_rejected_at_the_final_recheck(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    workspace = electrical_evidence_workspace
    original_inventory_check = electrical_evidence_closeout.verify_electrical_artifact_inventory

    def mutate_report_after_inventory(path: Path, report: ElectricalAnalysisReport) -> None:
        original_inventory_check(path, report)
        workspace.path.write_bytes(workspace.path.read_bytes() + b" ")

    monkeypatch.setattr(
        electrical_evidence_closeout,
        "verify_electrical_artifact_inventory",
        mutate_report_after_inventory,
    )
    with pytest.raises(ValueError, match="Evidence hash differs"):
        workspace.verify()


@pytest.mark.parametrize("identity", ["configuration", "native-netlist", "simulation-deck"])
def test_retained_source_changed_during_closeout_is_rejected_at_final_recheck(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
    monkeypatch: pytest.MonkeyPatch,
    identity: str,
) -> None:
    workspace = electrical_evidence_workspace
    if identity == "configuration":
        sources = capture_project_configuration_by_id(workspace.root, PROJECT)
        target = workspace.root / sources.toolchains_document.source.path
    elif identity == "native-netlist":
        workspace.run_native_requirement(
            contract_field="grounding",
            requirement=GroundingAnalysis(
                basis="Synthetic source-bound grounding review",
                domains=(GroundDomain(net="PILOT_C", pins=("R1.2", "R3.2")),),
            ),
            netlist_xml=NETLIST,
            output_name="native-identity-closeout",
        )
        target = workspace.fixture.native / "netlist.xml"
    else:
        power = workspace.contract.power
        assert isinstance(power, PowerAnalysis)
        target = workspace.root / power.startup[0].deck
    original_inventory_check = electrical_evidence_closeout.verify_electrical_artifact_inventory
    inventory_calls = 0

    def mutate_identity_after_inventory(path: Path, report: ElectricalAnalysisReport) -> None:
        nonlocal inventory_calls
        original_inventory_check(path, report)
        inventory_calls += 1
        if inventory_calls == 1:
            target.write_bytes(target.read_bytes() + b" ")

    monkeypatch.setattr(
        electrical_evidence_closeout,
        "verify_electrical_artifact_inventory",
        mutate_identity_after_inventory,
    )
    with pytest.raises(ValueError, match="(changed|stale)"):
        workspace.verify()
    assert inventory_calls == 1


@pytest.mark.parametrize("target", ["report", "waveform", "requirements"])
def test_evidence_changed_during_recheck_is_rejected(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
    monkeypatch: pytest.MonkeyPatch,
    target: str,
) -> None:
    workspace = electrical_evidence_workspace
    original = electrical_simulation_replay.waveform_checks_from_bytes
    changed = False

    def mutate_after_read(content: bytes, case: SimulationCase) -> tuple[ElectricalCheck, ...]:
        nonlocal changed
        checks = original(content, case)
        if not changed:
            changed = True
            selected = (
                workspace.path
                if target == "report"
                else workspace.output / "startup/waveforms.raw"
                if target == "waveform"
                else workspace.root / ISLAND / "tests/electrical.json"
            )
            selected.write_bytes(selected.read_bytes() + b" ")
        return checks

    monkeypatch.setattr(
        electrical_simulation_replay, "waveform_checks_from_bytes", mutate_after_read
    )
    with pytest.raises(
        ValueError, match="(Evidence hash differs|changed electrical artifact|inputs changed)"
    ):
        workspace.verify()
    assert changed
