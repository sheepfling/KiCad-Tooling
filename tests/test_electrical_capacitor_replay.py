"""Replay source-bound capacitor discharge and charge requirements."""

import pytest

from tests.electrical_evidence_support import (
    ElectricalEvidenceWorkspace,
    reject_omitted_electrical_checks,
)
from tests.electrical_evidence_support import (
    electrical_evidence_workspace as _electrical_evidence_workspace_fixture,  # noqa: F401
)
from tests.electrical_parity_support import contract_netlist_xml
from tests.test_component_voltage_ratings import netlist as voltage_netlist
from tests.test_component_voltage_ratings import requirement as voltage_requirement

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.slow,
]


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


def test_charge_path_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    from tests.test_capacitor_rc_charge import charge_envelope
    from tests.test_capacitor_rc_charge_path import charge_path_netlist, charge_resistor

    spec = voltage_requirement()
    envelope = charge_envelope().model_copy(update={"resistor": charge_resistor()})
    entry = spec.requirements[0].model_copy(update={"rc_charge": envelope})
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec.model_copy(update={"requirements": (entry,)}),
        netlist_xml=contract_netlist_xml(charge_path_netlist()),
        output_name="charge-path-replay",
    )
    workspace.verify()
    check_id = "component-voltage-rating/input-capacitor/rc-charge-path"
    assert next(check for check in report.checks if check.id == check_id).status == "PASS"
    reject_omitted_electrical_checks(workspace, (check_id,))


def test_charge_tolerance_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    from tests.test_capacitor_rc_charge import charge_envelope
    from tests.test_capacitor_rc_charge_tolerance import charge_resistor, tolerant_charge_netlist

    spec = voltage_requirement()
    resistor = charge_resistor().model_copy(
        update={
            "tolerance_fraction": 0.1,
            "tolerance_basis": "Synthetic tolerance",
        }
    )
    envelope = charge_envelope().model_copy(update={"resistor": resistor})
    entry = spec.requirements[0].model_copy(update={"rc_charge": envelope})
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec.model_copy(update={"requirements": (entry,)}),
        netlist_xml=contract_netlist_xml(tolerant_charge_netlist("150")),
        output_name="charge-tolerance-replay",
    )
    workspace.verify()
    check_id = "component-voltage-rating/input-capacitor/rc-charge-path"
    assert next(check for check in report.checks if check.id == check_id).status == "PASS"
    reject_omitted_electrical_checks(workspace, (check_id,))


def test_charge_stress_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    from tests.test_capacitor_rc_charge import charge_envelope
    from tests.test_capacitor_rc_charge_path import charge_path_netlist, charge_resistor
    from tests.test_capacitor_rc_charge_stress import charge_stress

    spec = voltage_requirement()
    charge = charge_envelope().model_copy(
        update={"resistor": charge_resistor(), "stress": charge_stress()}
    )
    entry = spec.requirements[0].model_copy(update={"rc_charge": charge})
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec.model_copy(update={"requirements": (entry,)}),
        netlist_xml=contract_netlist_xml(charge_path_netlist()),
        output_name="charge-stress-replay",
    )
    workspace.verify()
    ids = tuple(
        "component-voltage-rating/input-capacitor/" + name
        for name in ("rc-charge-peak-power", "rc-charge-energy")
    )
    assert all(next(c for c in report.checks if c.id == key).status == "PASS" for key in ids)
    reject_omitted_electrical_checks(workspace, ids)


def test_charge_source_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    from tests.test_capacitor_rc_charge import charge_envelope
    from tests.test_capacitor_rc_charge_path import charge_resistor
    from tests.test_capacitor_rc_charge_source import source_endpoint, source_netlist

    spec = voltage_requirement()
    charge = charge_envelope().model_copy(
        update={"resistor": charge_resistor(), "source_endpoint": source_endpoint()}
    )
    entry = spec.requirements[0].model_copy(update={"rc_charge": charge})
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec.model_copy(update={"requirements": (entry,)}),
        netlist_xml=contract_netlist_xml(source_netlist()),
        output_name="charge-source-replay",
    )
    workspace.verify()
    check_id = "component-voltage-rating/input-capacitor/rc-charge-path"
    assert next(c for c in report.checks if c.id == check_id).status == "PASS"
    reject_omitted_electrical_checks(workspace, (check_id,))


def test_repeated_charge_power_is_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    from tests.test_capacitor_rc_charge import charge_envelope
    from tests.test_capacitor_rc_charge_path import charge_path_netlist, charge_resistor
    from tests.test_capacitor_rc_charge_stress import charge_stress

    spec = voltage_requirement()
    stress = charge_stress().model_copy(
        update={
            "minimum_repetition_period_s": 2,
            "allowable_average_power_w": 0.036,
            "repetition_basis": "Synthetic period",
            "average_power_basis": "Synthetic allowance",
        }
    )
    charge = charge_envelope().model_copy(update={"resistor": charge_resistor(), "stress": stress})
    entry = spec.requirements[0].model_copy(update={"rc_charge": charge})
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec.model_copy(update={"requirements": (entry,)}),
        netlist_xml=contract_netlist_xml(charge_path_netlist()),
        output_name="charge-average-replay",
    )
    workspace.verify()
    check_id = "component-voltage-rating/input-capacitor/rc-charge-average-power"
    assert next(check for check in report.checks if check.id == check_id).status == "PASS"
    reject_omitted_electrical_checks(workspace, (check_id,))


def test_charge_peak_limits_are_replayed(
    electrical_evidence_workspace: ElectricalEvidenceWorkspace,
) -> None:
    from tests.test_capacitor_rc_charge import charge_envelope
    from tests.test_capacitor_rc_charge_path import charge_path_netlist, charge_resistor
    from tests.test_capacitor_rc_charge_stress import charge_stress

    spec = voltage_requirement()
    stress = charge_stress().model_copy(
        update={
            "allowable_peak_current_a": 0.12,
            "current_basis": "Synthetic current",
            "allowable_peak_voltage_v": 12,
            "voltage_basis": "Synthetic voltage",
        }
    )
    charge = charge_envelope().model_copy(update={"resistor": charge_resistor(), "stress": stress})
    entry = spec.requirements[0].model_copy(update={"rc_charge": charge})
    workspace = electrical_evidence_workspace
    report = workspace.run_native_requirement(
        contract_field="component_voltage_ratings",
        requirement=spec.model_copy(update={"requirements": (entry,)}),
        netlist_xml=contract_netlist_xml(charge_path_netlist()),
        output_name="charge-peaks-replay",
    )
    workspace.verify()
    ids = tuple(
        "component-voltage-rating/input-capacitor/" + name
        for name in ("rc-charge-peak-current", "rc-charge-peak-voltage")
    )
    assert all(
        next(item for item in report.checks if item.id == key).status == "PASS" for key in ids
    )
    reject_omitted_electrical_checks(workspace, ids)
