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


def test_constant_power_series_hold_up_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    from tests.test_constant_power_series_hold_up import series_envelope

    spec = voltage_requirement()
    entry = spec.requirements[0].model_copy(
        update={"constant_power_hold_up": series_envelope(0.006, 0.1)}
    )
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec.model_copy(update={"requirements": (entry,)}),
        netlist_xml=contract_netlist_xml(voltage_netlist()),
        output_name="constant-power-series-replay",
    )
    workspace.verify()
    check_id = "component-voltage-rating/input-capacitor/constant-power-series-hold-up"
    assert next(check for check in report.checks if check.id == check_id).status == "PASS"
    reject_omitted_electrical_checks(workspace, (check_id,))


def test_stored_energy_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    from tests.test_capacitor_stored_energy import stored_energy_limit

    spec = voltage_requirement()
    entry = spec.requirements[0].model_copy(update={"stored_energy_limit": stored_energy_limit()})
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec.model_copy(update={"requirements": (entry,)}),
        netlist_xml=contract_netlist_xml(voltage_netlist()),
        output_name="stored-energy-replay",
    )
    workspace.verify()
    check_id = "component-voltage-rating/input-capacitor/stored-energy"
    assert next(check for check in report.checks if check.id == check_id).status == "PASS"
    reject_omitted_electrical_checks(workspace, (check_id,))


def test_discharge_time_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    from tests.test_capacitor_discharge_time import discharge_envelope

    spec = voltage_requirement()
    entry = spec.requirements[0].model_copy(update={"discharge_time": discharge_envelope()})
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec.model_copy(update={"requirements": (entry,)}),
        netlist_xml=contract_netlist_xml(voltage_netlist()),
        output_name="discharge-time-replay",
    )
    workspace.verify()
    check_id = "component-voltage-rating/input-capacitor/discharge-time"
    assert next(check for check in report.checks if check.id == check_id).status == "PASS"
    reject_omitted_electrical_checks(workspace, (check_id,))


def test_discharge_path_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    from tests.test_capacitor_discharge_path import discharge_path_netlist, discharge_resistor
    from tests.test_capacitor_discharge_time import discharge_envelope

    spec = voltage_requirement()
    envelope = discharge_envelope().model_copy(update={"resistor": discharge_resistor()})
    entry = spec.requirements[0].model_copy(update={"discharge_time": envelope})
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec.model_copy(update={"requirements": (entry,)}),
        netlist_xml=contract_netlist_xml(discharge_path_netlist()),
        output_name="discharge-path-replay",
    )
    workspace.verify()
    check_id = "component-voltage-rating/input-capacitor/discharge-path"
    assert next(check for check in report.checks if check.id == check_id).status == "PASS"
    reject_omitted_electrical_checks(workspace, (check_id,))


def test_discharge_stress_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    from tests.test_capacitor_discharge_path import discharge_path_netlist, discharge_resistor
    from tests.test_capacitor_discharge_stress import discharge_stress
    from tests.test_capacitor_discharge_time import discharge_envelope

    spec = voltage_requirement()
    envelope = discharge_envelope().model_copy(
        update={
            "resistor": discharge_resistor(),
            "stress": discharge_stress(),
        }
    )
    entry = spec.requirements[0].model_copy(update={"discharge_time": envelope})
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec.model_copy(update={"requirements": (entry,)}),
        netlist_xml=contract_netlist_xml(discharge_path_netlist()),
        output_name="discharge-stress-replay",
    )
    workspace.verify()
    ids = tuple(
        "component-voltage-rating/input-capacitor/" + suffix
        for suffix in ("discharge-peak-power", "discharge-energy")
    )
    assert all(next(c for c in report.checks if c.id == key).status == "PASS" for key in ids)
    reject_omitted_electrical_checks(workspace, ids)


def test_discharge_current_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    from tests.test_capacitor_discharge_current import current_stress
    from tests.test_capacitor_discharge_path import discharge_path_netlist, discharge_resistor
    from tests.test_capacitor_discharge_time import discharge_envelope

    spec = voltage_requirement()
    envelope = discharge_envelope().model_copy(
        update={
            "resistor": discharge_resistor(),
            "stress": current_stress(),
        }
    )
    entry = spec.requirements[0].model_copy(update={"discharge_time": envelope})
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec.model_copy(update={"requirements": (entry,)}),
        netlist_xml=contract_netlist_xml(discharge_path_netlist()),
        output_name="discharge-current-replay",
    )
    workspace.verify()
    check_id = "component-voltage-rating/input-capacitor/discharge-peak-current"
    assert next(check for check in report.checks if check.id == check_id).status == "PASS"
    reject_omitted_electrical_checks(workspace, (check_id,))


def test_discharge_voltage_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    from tests.test_capacitor_discharge_path import discharge_path_netlist, discharge_resistor
    from tests.test_capacitor_discharge_time import discharge_envelope
    from tests.test_capacitor_discharge_voltage import voltage_stress

    spec = voltage_requirement()
    envelope = discharge_envelope().model_copy(
        update={
            "resistor": discharge_resistor(),
            "stress": voltage_stress(),
        }
    )
    entry = spec.requirements[0].model_copy(update={"discharge_time": envelope})
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec.model_copy(update={"requirements": (entry,)}),
        netlist_xml=contract_netlist_xml(discharge_path_netlist()),
        output_name="discharge-voltage-replay",
    )
    workspace.verify()
    check_id = "component-voltage-rating/input-capacitor/discharge-peak-voltage"
    assert next(check for check in report.checks if check.id == check_id).status == "PASS"
    reject_omitted_electrical_checks(workspace, (check_id,))


def test_discharge_average_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    from tests.test_capacitor_discharge_average import average_stress
    from tests.test_capacitor_discharge_path import discharge_path_netlist, discharge_resistor
    from tests.test_capacitor_discharge_time import discharge_envelope

    spec = voltage_requirement()
    envelope = discharge_envelope().model_copy(
        update={
            "resistor": discharge_resistor(),
            "stress": average_stress(),
        }
    )
    entry = spec.requirements[0].model_copy(update={"discharge_time": envelope})
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec.model_copy(update={"requirements": (entry,)}),
        netlist_xml=contract_netlist_xml(discharge_path_netlist()),
        output_name="discharge-average-replay",
    )
    workspace.verify()
    check_id = "component-voltage-rating/input-capacitor/discharge-average-power"
    assert next(check for check in report.checks if check.id == check_id).status == "PASS"
    reject_omitted_electrical_checks(workspace, (check_id,))


def test_discharge_value_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    from tests.test_capacitor_discharge_path import discharge_path_netlist
    from tests.test_capacitor_discharge_time import discharge_envelope
    from tests.test_capacitor_discharge_value import bounded_resistor

    spec = voltage_requirement()
    envelope = discharge_envelope().model_copy(update={"resistor": bounded_resistor()})
    entry = spec.requirements[0].model_copy(update={"discharge_time": envelope})
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec.model_copy(update={"requirements": (entry,)}),
        netlist_xml=contract_netlist_xml(discharge_path_netlist()),
        output_name="discharge-value-replay",
    )
    workspace.verify()
    check_id = "component-voltage-rating/input-capacitor/discharge-path"
    assert next(check for check in report.checks if check.id == check_id).status == "PASS"
    reject_omitted_electrical_checks(workspace, (check_id,))


def test_discharge_tolerance_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    from tests.test_capacitor_discharge_path import discharge_path_netlist
    from tests.test_capacitor_discharge_stress import discharge_stress
    from tests.test_capacitor_discharge_time import discharge_envelope
    from tests.test_capacitor_discharge_tolerance import tolerance_resistor

    spec = voltage_requirement()
    envelope = discharge_envelope().model_copy(
        update={
            "resistor": tolerance_resistor(0),
            "stress": discharge_stress(),
        }
    )
    entry = spec.requirements[0].model_copy(update={"discharge_time": envelope})
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec.model_copy(update={"requirements": (entry,)}),
        netlist_xml=contract_netlist_xml(discharge_path_netlist()),
        output_name="discharge-tolerance-replay",
    )
    workspace.verify()
    check_id = "component-voltage-rating/input-capacitor/discharge-path"
    assert next(check for check in report.checks if check.id == check_id).status == "PASS"
    reject_omitted_electrical_checks(workspace, (check_id,))


def test_rc_charge_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    from tests.test_capacitor_rc_charge import charge_envelope

    spec = voltage_requirement()
    entry = spec.requirements[0].model_copy(update={"rc_charge": charge_envelope()})
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec.model_copy(update={"requirements": (entry,)}),
        netlist_xml=contract_netlist_xml(voltage_netlist()),
        output_name="rc-charge-replay",
    )
    workspace.verify()
    ids = tuple(
        "component-voltage-rating/input-capacitor/" + name
        for name in ("rc-charge-inrush", "rc-charge-time")
    )
    assert all(next(c for c in report.checks if c.id == key).status == "PASS" for key in ids)
    reject_omitted_electrical_checks(workspace, ids)
