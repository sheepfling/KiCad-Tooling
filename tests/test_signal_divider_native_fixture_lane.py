"""Pinned native evidence for the mapped signal-divider check."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from types import MappingProxyType

import pytest

from kicad_tooling.ci_hosted_component_lint import component_lint_fixture_lane
from kicad_tooling.ci_hosted_support import HostedLog
from kicad_tooling.hwrepo.models import DesignLintPolicy
from kicad_tooling.hwrepo.signal_divider_clamp import SignalDividerUpperClamp
from kicad_tooling.hwrepo.signal_divider_faults import SignalDividerFaultLimits
from kicad_tooling.hwrepo.signal_divider_models import (
    SignalDividerAcquisitionBudget,
    SignalDividerDrivingResistance,
    SignalDividerInputCurrent,
    SignalDividerSourceResistance,
)
from kicad_tooling.hwrepo.signal_divider_power import SignalDividerPowerLimits
from kicad_tooling.hwrepo.signal_divider_source_load import SignalDividerSourceLoadLimits
from kicad_tooling.hwrepo.signal_divider_voltage import SignalDividerVoltageLimits
from tests.design_lint_fixtures.signal_divider import signal_divider_map
from tests.native_fixture_support import assert_native_fixture_mounts
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint]

RULE_ID = "interface.signal_divider_input_range_mismatch"
FIXTURES = MappingProxyType(
    {
        "control": "signal-divider-native/control.kicad_sch",
        "unknown-resistor-fault": "signal-divider-native/unknown-resistor-fault.kicad_sch",
        "value-fault": "signal-divider-native/value-fault.kicad_sch",
        "split-tap-fault": "signal-divider-native/split-tap-fault.kicad_sch",
        "tap-capacitor-fault": "signal-divider-native/tap-capacitor-fault.kicad_sch",
    }
)
EXPECTED_SOURCE_HASHES = MappingProxyType(
    {
        "unknown-resistor-fault": "f5c2726b89f9ca5a1d69c07e7710a944c4b6f9cf28689c362fe5eb23cccd4a88",
        "control": "d3d6187c851d42f8df539f2d31e285a6e134bb1207b1adf87d69e4efe7000202",
        "value-fault": "927bd13fd05e173f6e2d2e11550a1abe0eec25ec551cbc21669079c9b209e1ff",
        "split-tap-fault": "ef0e1dab588b49abaf79eaa4ca6614869c01ba2079c231e93fd0c7ea7e3d7f61",
        "tap-capacitor-fault": "9788fb89c1b55c1dc81bcd95e556a01a64f3fababd3523db36b2ce3473017dca",
    }
)
EXPECTED_SUBJECTS = MappingProxyType(
    {
        "control": None,
        "unknown-resistor-fault": "U1: mapped signal-input divider",
        "value-fault": "U1: mapped signal-input divider",
        "split-tap-fault": "U1: mapped signal-input divider",
        "tap-capacitor-fault": "U1: mapped signal-input divider",
    }
)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.native_kicad
@pytest.mark.slow
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_SIGNAL_DIVIDER_FIXTURES") != "1",
    reason="native signal-divider fixtures run in the digest-pinned acceptance lane",
)
@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
def test_native_signal_divider_faults_and_control_are_source_bound(
    tmp_path: Path,
    version: str,
) -> None:
    fixture_root = Path(__file__).parent / "fixtures/design_lint"
    for case, relative in FIXTURES.items():
        assert (
            hashlib.sha256((fixture_root / relative).read_bytes()).hexdigest()
            == (EXPECTED_SOURCE_HASHES[case])
        )

    mapping = signal_divider_map(tolerance_percents=(1.0, 1.0))
    (divider,) = mapping.dividers
    mapping = mapping.model_copy(
        update={
            "dividers": (
                divider.model_copy(
                    update={
                        "source_load_limits": SignalDividerSourceLoadLimits(
                            minimum_a=0, maximum_a=0.001, basis="Synthetic source rating"
                        ),
                        "fault_limits": SignalDividerFaultLimits(
                            minimum_input_v=-1,
                            maximum_input_v=25,
                            basis="Synthetic single-fault window",
                        ),
                        "upper_clamp": SignalDividerUpperClamp(
                            minimum_clamp_v=2.5,
                            maximum_injection_a=0.001,
                            basis="Synthetic DC clamp rating",
                        ),
                        "acquisition_budget": SignalDividerAcquisitionBudget(
                            maximum_sampling_capacitance_pf=10,
                            maximum_switch_resistance_ohms=1000,
                            required_time_constants=8,
                            available_acquisition_ns=3000,
                            maximum_input_step_v=3.3,
                            adc_resolution_bits=12,
                            adc_full_scale_v=3.3,
                            basis="Synthetic receiver timing",
                        ),
                        "driving_resistance": SignalDividerDrivingResistance(
                            maximum_ohms=30000, basis="Synthetic receiver driving limit"
                        ),
                        "source_resistance": SignalDividerSourceResistance(
                            minimum_ohms=0, maximum_ohms=1000, basis="Synthetic source impedance"
                        ),
                        "input_current": SignalDividerInputCurrent(
                            minimum_a=0, maximum_a=1e-8, basis="Synthetic receiver leakage"
                        ),
                    }
                ),
            )
        }
    )
    policy = DesignLintPolicy(signal_divider_map=mapping)
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    root, _ = synthetic_design_lint_project(
        tmp_path,
        policy,
        project_id="controller",
        kicad_version=version,
        image=image,
    )
    log = HostedLog(root, f"native-signal-divider-{version}")
    reports = component_lint_fixture_lane(
        root,
        project="controller",
        image=image,
        log=log,
        fixture_prefix="signal-divider-fixture",
        project_id_prefix="synthetic-signal-divider",
        rule_id=RULE_ID,
        fixtures=FIXTURES,
        expected_subjects=EXPECTED_SUBJECTS,
        policy=policy,
    )

    # Retain the authored signed receiver current in the power calculation.
    (power_divider,) = mapping.dividers
    power_policy = DesignLintPolicy(
        signal_divider_map=mapping.model_copy(
            update={
                "dividers": (
                    power_divider.model_copy(
                        update={
                            "voltage_limits": SignalDividerVoltageLimits(
                                upper_allowable_v=50,
                                lower_allowable_v=50,
                                maximum_utilization_fraction=0.8,
                                basis="Synthetic working voltage",
                            ),
                            "power_limits": SignalDividerPowerLimits(
                                upper_allowable_w=0.1,
                                lower_allowable_w=0.1,
                                maximum_utilization_fraction=0.8,
                                basis="Synthetic derating",
                            ),
                        }
                    ),
                ),
            }
        )
    )
    events = tuple(json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines())
    results = {
        event["stage"]: event
        for event in events
        if "signal-divider-fixture/" in event.get("stage", "")
    }
    assert set(results) == {
        "signal-divider-fixture/native-export",
        "signal-divider-fixture/control",
        "signal-divider-fixture/unknown-resistor-fault",
        "signal-divider-fixture/value-fault",
        "signal-divider-fixture/split-tap-fault",
        "signal-divider-fixture/tap-capacitor-fault",
    }
    native = results["signal-divider-fixture/native-export"]
    assert native["status"] == "PASS"
    assert native["kicad_version"] == version
    assert native["image"] == image
    assert native["source_hashes"] == ",".join(
        f"{case}:{EXPECTED_SOURCE_HASHES[case]}" for case in FIXTURES
    )
    assert_native_fixture_mounts(root, native["command_receipt"])

    control = reports["control"].signal_divider_coverage
    assert control.status == "COMPLETE"
    assert control.netlist_sha256 == reports["control"].netlist_sha256
    assert control.entries[0].pin_nets == {
        "U1.2": ("ADC_IN",),
        "R1.1": ("SENSOR_OUT",),
        "R1.2": ("ADC_IN",),
        "R2.1": ("ADC_IN",),
        "R2.2": ("GND",),
    }
    assert control.entries[0].nominal_resistance_ohms == {"R1": 220000.0, "R2": 33000.0}
    assert control.entries[0].maximum_tolerance_percent == {"R1": 1.0, "R2": 1.0}
    assert control.entries[0].calculated_driving_resistance_maximum_ohms is not None
    assert control.entries[0].calculated_acquisition_required_ns is not None
    assert control.entries[0].calculated_source_current_maximum_a is not None
    assert len(control.entries[0].fault_results) == 4
    assert control.entries[0].calculated_upper_clamp_current_a is not None
    assert control.entries[0].source_resistance is not None
    assert control.entries[0].input_current is not None
    assert control.entries[0].input_current.maximum_a == 1e-8
    assert control.entries[0].calculated_loaded_input_minimum_v is not None
    assert control.entries[0].target_input_minimum_v <= (
        control.entries[0].calculated_tolerance_input_minimum_v or 0
    )
    assert (control.entries[0].calculated_tolerance_input_maximum_v or 0) <= (
        control.entries[0].target_input_maximum_v
    )

    from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
    from kicad_tooling.hwrepo.design_lint import evaluate
    from kicad_tooling.hwrepo.native_report_parsing import read_netlist

    export = next(log.directory.glob("signal-divider-fixture-*/output/control.first.netlist.xml"))
    power_report = evaluate(
        "synthetic-native-power",
        ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic-native-power",
            observed=read_netlist(export),
            netlist_sha256=control.netlist_sha256,
        ),
        power_policy,
    )
    source_limits = power_divider.source_load_limits
    assert source_limits is not None
    source_policy = DesignLintPolicy(
        signal_divider_map=mapping.model_copy(
            update={
                "dividers": (
                    power_divider.model_copy(
                        update={
                            "source_load_limits": source_limits.model_copy(
                                update={"maximum_a": 1e-5}
                            )
                        }
                    ),
                )
            }
        )
    )
    source_report = evaluate(
        "synthetic-native-source-load",
        ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic-native-source-load",
            observed=read_netlist(export),
            netlist_sha256=control.netlist_sha256,
        ),
        source_policy,
    ).signal_divider_coverage.entries[0]
    assert source_report.status == "OUT_OF_RANGE"
    assert any("source current is outside" in issue for issue in source_report.issues)

    limits = power_divider.fault_limits
    assert limits is not None
    fault_policy = DesignLintPolicy(
        signal_divider_map=mapping.model_copy(
            update={
                "dividers": (
                    power_divider.model_copy(
                        update={"fault_limits": limits.model_copy(update={"maximum_input_v": 5})}
                    ),
                )
            }
        )
    )
    fault_report = evaluate(
        "synthetic-native-single-fault",
        ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic-native-single-fault",
            observed=read_netlist(export),
            netlist_sha256=control.netlist_sha256,
        ),
        fault_policy,
    ).signal_divider_coverage.entries[0]
    assert fault_report.status == "OUT_OF_RANGE"
    assert any("lower_open" in issue for issue in fault_report.issues)

    clamp = power_divider.upper_clamp
    assert clamp is not None
    clamp_fault_policy = DesignLintPolicy(
        signal_divider_map=mapping.model_copy(
            update={
                "dividers": (
                    power_divider.model_copy(
                        update={
                            "upper_clamp": clamp.model_copy(update={"maximum_injection_a": 1e-5})
                        }
                    ),
                )
            }
        )
    )
    clamp_fault = evaluate(
        "synthetic-native-clamp-fault",
        ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic-native-clamp-fault",
            observed=read_netlist(export),
            netlist_sha256=control.netlist_sha256,
        ),
        clamp_fault_policy,
    ).signal_divider_coverage.entries[0]
    assert clamp_fault.status == "OUT_OF_RANGE"
    assert any("positive-clamp injection exceeds" in issue for issue in clamp_fault.issues)

    power_entry = power_report.signal_divider_coverage.entries[0]
    assert power_entry.status == "COMPLETE"
    assert power_entry.calculated_upper_power_maximum_w is not None
    assert power_entry.calculated_lower_power_maximum_w is not None
    assert power_entry.calculated_upper_voltage_maximum_v is not None
    assert power_entry.calculated_lower_voltage_maximum_v is not None

    voltage_map = power_policy.signal_divider_map
    assert voltage_map is not None
    voltage_fault_policy = DesignLintPolicy(
        signal_divider_map=voltage_map.model_copy(
            update={
                "dividers": (
                    voltage_map.dividers[0].model_copy(
                        update={
                            "voltage_limits": SignalDividerVoltageLimits(
                                upper_allowable_v=1,
                                lower_allowable_v=50,
                                maximum_utilization_fraction=0.8,
                                basis="Synthetic upper voltage fault",
                            )
                        }
                    ),
                )
            }
        )
    )
    voltage_fault = evaluate(
        "synthetic-native-voltage-fault",
        ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic-native-voltage-fault",
            observed=read_netlist(export),
            netlist_sha256=control.netlist_sha256,
        ),
        voltage_fault_policy,
    )
    assert voltage_fault.signal_divider_coverage.entries[0].status == "OUT_OF_RANGE"
    assert any(
        "R1 working voltage exceeds" in issue
        for issue in voltage_fault.signal_divider_coverage.entries[0].issues
    )

    value_fault = reports["value-fault"].signal_divider_coverage.entries[0]
    assert value_fault.status == "OUT_OF_RANGE"
    assert value_fault.nominal_resistance_ohms == {"R1": 180000.0, "R2": 33000.0}
    assert (value_fault.calculated_input_maximum_v or 0) > value_fault.target_input_maximum_v

    split_fault = reports["split-tap-fault"].signal_divider_coverage.entries[0]
    assert split_fault.status == "INCOMPLETE"
    assert split_fault.pin_nets["R2.1"] == ("ADC_OTHER",)

    cap_fault = reports["tap-capacitor-fault"].signal_divider_coverage.entries[0]
    assert cap_fault.status == "INCOMPLETE"
    assert cap_fault.unmodeled_capacitors == ("C1",)
    assert cap_fault.calculated_acquisition_required_ns is None

    unknown = reports["unknown-resistor-fault"].signal_divider_coverage.entries[0]
    assert unknown.status == "INCOMPLETE"
    assert any("unsupported values" in issue and "R3" in issue for issue in unknown.issues)

    for case in FIXTURES:
        result = results[f"signal-divider-fixture/{case}"]
        assert result["status"] == "PASS"
        assert result["kicad_version"] == version
        assert result["image"] == image
        assert result["source_sha256"] == EXPECTED_SOURCE_HASHES[case]
        assert result["erc_errors"] == "none"
        assert result["repeatable"] == "true"
        assert result["normalized_netlist_sha256"] == result["repeat_normalized_netlist_sha256"]
        assert result["normalized_erc_sha256"] == result["repeat_normalized_erc_sha256"]
