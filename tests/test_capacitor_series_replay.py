"""Series capacitor replay regressions."""

import pytest

from tests.electrical_evidence_support import (
    ElectricalEvidenceWorkspace,
    reject_omitted_electrical_checks,
)
from tests.electrical_evidence_support import (
    electrical_evidence_workspace as _electrical_evidence_workspace_fixture,  # noqa: F401
)
from tests.electrical_parity_support import contract_netlist_xml
from tests.test_capacitor_dc_balancing import (
    balanced_power_stack,
    balanced_stack,
    balanced_voltage_stack,
    leakage_power_stack,
    leakage_screen_stack,
    leakage_voltage_stack,
    short_resistor_stack,
)
from tests.test_capacitor_series_sharing import (
    discharge_stack,
    initial_voltage_stack,
    series_netlist,
    series_spec,
    single_short_stack,
)

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.slow,
]


def test_series_capacitor_sharing_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=series_spec(19.2),
        netlist_xml=contract_netlist_xml(series_netlist()),
        output_name="series-capacitor-replay",
    )
    workspace.verify()
    ids = (
        "capacitor-series/stack/topology",
        "capacitor-series/stack/upper/voltage",
        "capacitor-series/stack/lower/voltage",
    )
    checks = {check.id: check for check in report.checks}
    assert all(checks[check_id].status == "PASS" for check_id in ids)
    reject_omitted_electrical_checks(workspace, ids)


def test_capacitor_dc_balancing_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    spec, observed = balanced_stack(19.2)
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec,
        netlist_xml=contract_netlist_xml(observed),
        output_name="dc-balancing-replay",
    )
    workspace.verify()
    ids = (
        "capacitor-series/stack/topology",
        "capacitor-series/stack/upper/dc-voltage",
        "capacitor-series/stack/lower/dc-voltage",
    )
    checks = {check.id: check for check in report.checks}
    assert all(checks[check_id].status == "PASS" for check_id in ids)
    reject_omitted_electrical_checks(workspace, ids)


def test_capacitor_balance_power_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    spec, observed = balanced_power_stack(1.44)
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec,
        netlist_xml=contract_netlist_xml(observed),
        output_name="balance-power-replay",
    )
    workspace.verify()
    ids = ("capacitor-series/stack/upper/balance-power",)
    checks = {check.id: check for check in report.checks}
    assert all(checks[check_id].status == "PASS" for check_id in ids)
    reject_omitted_electrical_checks(workspace, ids)


def test_capacitor_balance_voltage_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    spec, observed = balanced_voltage_stack(20)
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec,
        netlist_xml=contract_netlist_xml(observed),
        output_name="balance-voltage-replay",
    )
    workspace.verify()
    ids = ("capacitor-series/stack/upper/balance-voltage",)
    checks = {check.id: check for check in report.checks}
    assert all(checks[check_id].status == "PASS" for check_id in ids)
    reject_omitted_electrical_checks(workspace, ids)


def test_capacitor_leakage_screen_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    spec, observed = leakage_screen_stack(0.0004)
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec,
        netlist_xml=contract_netlist_xml(observed),
        output_name="leakage-screen-replay",
    )
    workspace.verify()
    ids = ("capacitor-series/stack/leakage-screen",)
    checks = {check.id: check for check in report.checks}
    assert all(checks[check_id].status == "PASS" for check_id in ids)
    reject_omitted_electrical_checks(workspace, ids)


def test_capacitor_leakage_power_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    spec, observed = leakage_power_stack(2.586)
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec,
        netlist_xml=contract_netlist_xml(observed),
        output_name="leakage-power-replay",
    )
    workspace.verify()
    ids = ("capacitor-series/stack/upper/leakage-adjusted-power",)
    checks = {check.id: check for check in report.checks}
    assert all(checks[check_id].status == "PASS" for check_id in ids)
    reject_omitted_electrical_checks(workspace, ids)


def test_capacitor_leakage_resistor_voltage_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    spec, observed = leakage_voltage_stack(16.08)
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec,
        netlist_xml=contract_netlist_xml(observed),
        output_name="leakage-resistor-voltage-replay",
    )
    workspace.verify()
    ids = ("capacitor-series/stack/upper/leakage-adjusted-resistor-voltage",)
    checks = {check.id: check for check in report.checks}
    assert all(checks[check_id].status == "PASS" for check_id in ids)
    reject_omitted_electrical_checks(workspace, ids)


def test_capacitor_single_short_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    spec, observed = single_short_stack(24)
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec,
        netlist_xml=contract_netlist_xml(observed),
        output_name="single-short-replay",
    )
    workspace.verify()
    ids = tuple(
        f"capacitor-series/stack/{member}/single-short-voltage" for member in ("upper", "lower")
    )
    checks = {check.id: check for check in report.checks}
    assert all(checks[check_id].status == "PASS" for check_id in ids)
    reject_omitted_electrical_checks(workspace, ids)


def test_single_short_resistor_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    spec, observed = short_resistor_stack(24)
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec,
        netlist_xml=contract_netlist_xml(observed),
        output_name="short-resistor-replay",
    )
    workspace.verify()
    ids = (
        "capacitor-series/stack/upper/single-short-resistor-voltage",
        "capacitor-series/stack/upper/single-short-resistor-power",
    )
    checks = {check.id: check for check in report.checks}
    assert all(checks[check_id].status == "PASS" for check_id in ids)
    reject_omitted_electrical_checks(workspace, ids)


def test_capacitor_initial_voltage_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    spec, observed = initial_voltage_stack(21)
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec,
        netlist_xml=contract_netlist_xml(observed),
        output_name="initial-voltage-replay",
    )
    workspace.verify()
    ids = ("capacitor-series/stack/upper/initial-voltage-bound",)
    checks = {check.id: check for check in report.checks}
    assert all(checks[check_id].status == "PASS" for check_id in ids)
    reject_omitted_electrical_checks(workspace, ids)


def test_capacitor_discharge_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    spec, observed = discharge_stack(4)
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec,
        netlist_xml=contract_netlist_xml(observed),
        output_name="discharge-replay",
    )
    workspace.verify()
    ids = ("capacitor-series/stack/upper/discharge-reverse-voltage",)
    checks = {check.id: check for check in report.checks}
    assert all(checks[check_id].status == "PASS" for check_id in ids)
    reject_omitted_electrical_checks(workspace, ids)
