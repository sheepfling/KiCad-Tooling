"""Replay reviewed rail watt limits in retained electrical evidence."""

import pytest

from tests.electrical_evidence_support import (
    ElectricalEvidenceWorkspace,
    reject_omitted_electrical_checks,
)
from tests.electrical_evidence_support import (
    electrical_evidence_workspace as _electrical_evidence_workspace_fixture,  # noqa: F401
)
from tests.electrical_parity_support import contract_netlist_xml
from tests.test_component_voltage_ratings import netlist
from tests.test_electrical_rail_watt_parity import (
    charge_power,
    duty_power,
    energy_power,
    repeated_power,
    rms_power,
    watt_power,
    window_power,
)

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.slow,
]


def test_rail_watt_replay(electrical_evidence_workspace: ElectricalEvidenceWorkspace):
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="power",
        requirement=watt_power(workspace.contract, 25),
        netlist_xml=contract_netlist_xml(netlist()),
        output_name="rail-watt-replay",
    )
    workspace.verify()
    ids = (
        "power/supply/continuous-watt-limit",
        "power/supply/peak-watt-limit",
        "power/supply/watt-overload-duration",
    )
    assert all(next(c for c in report.checks if c.id == id_).status == "PASS" for id_ in ids)
    reject_omitted_electrical_checks(workspace, ids)


def test_rail_startup_energy_replay(electrical_evidence_workspace: ElectricalEvidenceWorkspace):
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="power",
        requirement=energy_power(workspace.contract, 1),
        netlist_xml=contract_netlist_xml(netlist()),
        output_name="rail-energy-replay",
    )
    workspace.verify()
    ids = ("power/supply/startup-excess-energy",)
    assert next(c for c in report.checks if c.id == ids[0]).status == "PASS"
    reject_omitted_electrical_checks(workspace, ids)


def test_rail_repeated_start_replay(electrical_evidence_workspace: ElectricalEvidenceWorkspace):
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="power",
        requirement=repeated_power(workspace.contract, 100),
        netlist_xml=contract_netlist_xml(netlist()),
        output_name="rail-repeated-replay",
    )
    workspace.verify()
    ids = ("power/supply/repeated-start-average-power",)
    assert next(c for c in report.checks if c.id == ids[0]).status == "PASS"
    reject_omitted_electrical_checks(workspace, ids)


def test_rail_repeated_energy_replay(electrical_evidence_workspace: ElectricalEvidenceWorkspace):
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="power",
        requirement=window_power(workspace.contract, 100),
        netlist_xml=contract_netlist_xml(netlist()),
        output_name="rail-window-replay",
    )
    workspace.verify()
    ids = ("power/supply/repeated-start-excess-energy",)
    assert next(c for c in report.checks if c.id == ids[0]).status == "PASS"
    reject_omitted_electrical_checks(workspace, ids)


def test_rail_repeated_rms_replay(electrical_evidence_workspace: ElectricalEvidenceWorkspace):
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="power",
        requirement=rms_power(workspace.contract, 100),
        netlist_xml=contract_netlist_xml(netlist()),
        output_name="rail-rms-replay",
    )
    workspace.verify()
    ids = ("power/supply/repeated-start-rms-current",)
    assert next(c for c in report.checks if c.id == ids[0]).status == "PASS"
    reject_omitted_electrical_checks(workspace, ids)


def test_rail_startup_charge_replay(electrical_evidence_workspace: ElectricalEvidenceWorkspace):
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="power",
        requirement=charge_power(workspace.contract, 100),
        netlist_xml=contract_netlist_xml(netlist()),
        output_name="rail-charge-replay",
    )
    workspace.verify()
    ids = ("power/supply/startup-excess-charge",)
    assert next(c for c in report.checks if c.id == ids[0]).status == "PASS"
    reject_omitted_electrical_checks(workspace, ids)


def test_rail_overload_duty_replay(electrical_evidence_workspace: ElectricalEvidenceWorkspace):
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="power",
        requirement=duty_power(workspace.contract, 1),
        netlist_xml=contract_netlist_xml(netlist()),
        output_name="rail-duty-replay",
    )
    workspace.verify()
    ids = ("power/supply/repeated-start-overload-duty",)
    assert next(c for c in report.checks if c.id == ids[0]).status == "PASS"
    reject_omitted_electrical_checks(workspace, ids)
