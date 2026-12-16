"""Retained electrical evidence must replay every authored component limit."""

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.electrical_report_models import ElectricalAnalysisReport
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
from tests.test_component_charging_envelope import charging
from tests.test_component_constant_power_hold_up import constant_power
from tests.test_component_hold_up import hold_up
from tests.test_component_power_ratings import netlist
from tests.test_component_pulse_average import average_spec
from tests.test_component_resistive_stress import resistive_spec
from tests.test_component_ripple_current import ripple_spec
from tests.test_component_ripple_loss import loss_spec
from tests.test_component_thermal_budget import thermal_spec
from tests.test_component_voltage_derating import derated_spec
from tests.test_component_voltage_ratings import netlist as voltage_netlist
from tests.test_component_voltage_ratings import requirement as voltage_requirement
from tests.test_component_voltage_transients import transient
from tests.test_connector_contact_group_ratings import group
from tests.test_connector_contact_ratings import (
    contact,
)
from tests.test_connector_contact_ratings import (
    netlist as connector_netlist,
)
from tests.test_connector_contact_ratings import (
    requirement as connector_requirement,
)

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.slow,
]


@pytest.mark.parametrize(
    "spec,suffixes",
    (
        (thermal_spec(60), ("thermal-budget",)),
        (resistive_spec(0.1), ("resistive-stress",)),
        (average_spec(0.8), ("pulse-duration", "pulse-power", "pulse-energy", "pulse-average")),
    ),
    ids=("thermal", "resistive", "repetitive-pulse"),
)
def test_component_limits_are_replayed_from_bound_evidence(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace, spec, suffixes
) -> None:
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_power_ratings",
        requirement=spec,
        netlist_xml=contract_netlist_xml(netlist()),
        output_name="component-rating-replay",
    )
    workspace.verify()
    ids = tuple(f"component-power-rating/sense-resistor/{suffix}" for suffix in suffixes)
    checks = {check.id: check for check in report.checks}
    assert all(checks[check_id].status == "PASS" for check_id in ids)
    reject_omitted_electrical_checks(workspace, ids)


@pytest.mark.parametrize(
    "spec,suffixes",
    (
        (derated_spec(10), ("derated-utilization",)),
        (ripple_spec(1), ("ripple-current",)),
        (loss_spec(0.125), ("ripple-current", "ripple-loss")),
    ),
    ids=("derating", "ripple", "ripple-loss"),
)
def test_voltage_limits_are_replayed_from_bound_evidence(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace, spec, suffixes
) -> None:
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec,
        netlist_xml=contract_netlist_xml(voltage_netlist()),
        output_name="voltage-rating-replay",
    )
    workspace.verify()
    ids = tuple(f"component-voltage-rating/input-capacitor/{suffix}" for suffix in suffixes)
    checks = {check.id: check for check in report.checks}
    assert all(checks[check_id].status == "PASS" for check_id in ids)
    reject_omitted_electrical_checks(workspace, ids)


def test_connector_group_limit_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    spec = connector_requirement(
        contacts=(
            contact(id="a", maximum_expected_current_a=0.8),
            contact(
                id="b",
                pin_number="2",
                expected_function="GND",
                expected_net="GND",
                maximum_expected_current_a=0.8,
            ),
        )
    )
    entry = spec.requirements[0].model_copy(update={"current_groups": (group(),)})
    spec = spec.model_copy(update={"requirements": (entry,)})
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="connector_contact_ratings",
        requirement=spec,
        netlist_xml=contract_netlist_xml(connector_netlist()),
        output_name="connector-group-replay",
    )
    workspace.verify()
    check_id = "connector-contact-rating/host-connector/group-bank/utilization"
    assert next(c for c in report.checks if c.id == check_id).status == "PASS"
    reject_omitted_electrical_checks(workspace, (check_id,))


def test_relabelled_thermal_observation_is_rejected(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    workspace = electrical_evidence_workspace
    workspace.run_native_requirement(
        contract_field="component_power_ratings",
        requirement=thermal_spec(60),
        netlist_xml=contract_netlist_xml(netlist()),
        output_name="thermal-observation-replay",
    )
    workspace.verify()
    report = read_model(workspace.path, ElectricalAnalysisReport)
    changed = tuple(
        check.model_copy(update={"observed": 59}) if check.id.endswith("/thermal-budget") else check
        for check in report.checks
    )
    write_model(workspace.path, report.model_copy(update={"checks": changed}))
    with pytest.raises(ValueError, match="checks fail or omit"):
        workspace.verify()


def test_voltage_transient_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    spec = voltage_requirement()
    entry = spec.requirements[0].model_copy(update={"voltage_transient": transient()})
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec.model_copy(update={"requirements": (entry,)}),
        netlist_xml=contract_netlist_xml(voltage_netlist()),
        output_name="voltage-transient-replay",
    )
    workspace.verify()
    check_id = "component-voltage-rating/input-capacitor/transient-voltage"
    assert next(check for check in report.checks if check.id == check_id).status == "PASS"
    reject_omitted_electrical_checks(workspace, (check_id,))


def test_charging_current_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    spec = voltage_requirement()
    entry = spec.requirements[0].model_copy(update={"charging_envelope": charging(0.3)})
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec.model_copy(update={"requirements": (entry,)}),
        netlist_xml=contract_netlist_xml(voltage_netlist()),
        output_name="charging-current-replay",
    )
    workspace.verify()
    check_id = "component-voltage-rating/input-capacitor/charging-current"
    assert next(check for check in report.checks if check.id == check_id).status == "PASS"
    reject_omitted_electrical_checks(workspace, (check_id,))


def test_hold_up_duration_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    spec = voltage_requirement()
    entry = spec.requirements[0].model_copy(update={"hold_up_envelope": hold_up(0.02)})
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec.model_copy(update={"requirements": (entry,)}),
        netlist_xml=contract_netlist_xml(voltage_netlist()),
        output_name="hold-up-replay",
    )
    workspace.verify()
    check_id = "component-voltage-rating/input-capacitor/hold-up-duration"
    assert next(check for check in report.checks if check.id == check_id).status == "PASS"
    reject_omitted_electrical_checks(workspace, (check_id,))


def test_constant_power_hold_up_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    spec = voltage_requirement()
    entry = spec.requirements[0].model_copy(
        update={"constant_power_hold_up": constant_power(0.0072)}
    )
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec.model_copy(update={"requirements": (entry,)}),
        netlist_xml=contract_netlist_xml(voltage_netlist()),
        output_name="constant-power-hold-up-replay",
    )
    workspace.verify()
    check_id = "component-voltage-rating/input-capacitor/constant-power-hold-up"
    assert next(check for check in report.checks if check.id == check_id).status == "PASS"
    reject_omitted_electrical_checks(workspace, (check_id,))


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
