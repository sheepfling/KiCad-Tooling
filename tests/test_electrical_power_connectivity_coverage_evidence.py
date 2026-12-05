"""Retained evidence replays connector supply coverage from current inputs."""

from __future__ import annotations

import subprocess

import pytest

from kicad_tooling.hwrepo.contracts import write_model
from kicad_tooling.hwrepo.electrical_runner import analyze
from kicad_tooling.hwrepo.evidence import source_state
from kicad_tooling.hwrepo.models import ElectricalAnalysisContract
from kicad_tooling.hwrepo.releasing import reference
from tests.connector_mapped_interface_support import install_synthetic_connector_interface_map
from tests.electrical_evidence_support import ElectricalEvidenceWorkspace
from tests.electrical_evidence_support import (
    electrical_evidence_workspace as _electrical_evidence_workspace_fixture,  # noqa: F401
)
from tests.electrical_power_connectivity_support import (
    power_connectivity_netlist,
    power_connectivity_requirement,
)
from tests.electrical_simulation_support import ISLAND, PROJECT
from tests.pcb_return_path_coverage_support import install_synthetic_netlist_summary

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.template_checkout,
    pytest.mark.slow,
]


def test_retained_electrical_and_native_evidence_replay_connector_supply_coverage(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    workspace = electrical_evidence_workspace
    manifest_path = workspace.root / ISLAND / "project.json"
    contract_path = workspace.root / ISLAND / "tests/electrical.json"
    updated_contract = workspace.contract.model_copy(
        update={"power_connectivity": power_connectivity_requirement()}
    )
    write_model(contract_path, updated_contract)
    interface_catalog_path = install_synthetic_connector_interface_map(
        workspace.root,
        manifest_path,
        {"J40": ("1",), "J41": ("1",)},
        interface_id="synthetic-power-source-coverage",
        basis="Synthetic reviewed power-input connector map",
        role="supply",
    )
    subprocess.run(
        (
            "git",
            "-C",
            str(workspace.root),
            "add",
            contract_path.relative_to(workspace.root).as_posix(),
            manifest_path.relative_to(workspace.root).as_posix(),
            interface_catalog_path,
        ),
        check=True,
        capture_output=True,
    )
    subprocess.run(
        (
            "git",
            "-C",
            str(workspace.root),
            "-c",
            "user.name=Synthetic fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "commit",
            "-qm",
            "Synthetic connector supply coverage requirements",
        ),
        check=True,
        capture_output=True,
    )

    native_summary = workspace.fixture.native / "summary.json"
    install_synthetic_netlist_summary(power_connectivity_netlist(), native_summary)
    workspace.source = source_state(workspace.root)
    workspace.native = reference(workspace.root, native_summary)
    workspace.output = workspace.root / "build/electrical/power-connectivity-coverage"
    analyzed = analyze(
        workspace.root,
        PROJECT,
        workspace.output,
        native_summary=native_summary,
        ngspice=str(workspace.simulator),
    )
    assert analyzed.status == "PASS", analyzed.checks
    assert analyzed.source == workspace.source
    assert source_state(workspace.root) == workspace.source
    workspace.path = workspace.output / "electrical.json"

    retained = workspace.verify()
    checks = {item.id: item for item in retained.checks}
    assert checks["power-connectivity/connector-coverage"].status == "PASS"

    current_contract = ElectricalAnalysisContract.model_validate_json(
        contract_path.read_text(encoding="utf-8")
    )
    assert current_contract.power_connectivity is not None
