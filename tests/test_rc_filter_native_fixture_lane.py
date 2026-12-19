"""Pinned native evidence for the mapped RC-filter check."""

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
from kicad_tooling.hwrepo.rc_capacitor_voltage import RcCapacitorVoltageLimit
from kicad_tooling.hwrepo.rc_fault_resistor_stress import RcFaultResistorLimits
from kicad_tooling.hwrepo.rc_fault_source_current import RcFaultSourceCurrentLimits
from kicad_tooling.hwrepo.rc_filter_faults import RcFaultLimits
from kicad_tooling.hwrepo.rc_filter_models import RcFilterTerminations
from kicad_tooling.hwrepo.rc_passband import RcPassbandRequirement
from kicad_tooling.hwrepo.rc_receiver_load import RcReceiverLoad
from kicad_tooling.hwrepo.rc_resistor_power import RcResistorPowerLimit
from kicad_tooling.hwrepo.rc_settling import RcSettlingBudget
from kicad_tooling.hwrepo.rc_stopband import RcStopbandRequirement
from tests.native_fixture_support import assert_native_fixture_mounts
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)
from tests.test_rc_filters import rc_filter_map

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint]

RULE_ID = "filter.rc_corner_mismatch"
FIXTURES = MappingProxyType(
    {
        "control": "rc-filter-native/control.kicad_sch",
        "receiver-load-control": "rc-filter-native/receiver-load-control.kicad_sch",
        "receiver-load-fault": "rc-filter-native/receiver-load-fault.kicad_sch",
        "external-capacitor-fault": "rc-filter-native/external-capacitor-fault.kicad_sch",
        "custom-known-resistor-fault": "rc-filter-native/custom-known-resistor-fault.kicad_sch",
        "custom-resistor-fault": "rc-filter-native/custom-resistor-fault.kicad_sch",
        "custom-reference-fault": "rc-filter-native/custom-reference-fault.kicad_sch",
        "value-fault": "rc-filter-native/value-fault.kicad_sch",
        "split-fault": "rc-filter-native/split-fault.kicad_sch",
        "unknown-capacitor-fault": "rc-filter-native/unknown-capacitor-fault.kicad_sch",
    }
)
EXPECTED_SOURCE_HASHES = MappingProxyType(
    {
        "custom-reference-fault": "8aa994b9b35ab15003be368f324a38255939e9e91fdf5184f4920e2a6c4e5b96",
        "custom-resistor-fault": "811796e0694a6300042f16238c744ac779b47327434fdae03ee7fbc7ffef9d81",
        "custom-known-resistor-fault": "7a5c760d5794df22a7812638be611769ebdb1d705b5044bc638d617b31360b04",
        "external-capacitor-fault": "8b3632eef3515a232c6c3c6c110a0716cf9e414e9cefd6a8d1c587761e5bd869",
        "receiver-load-control": "661f304bdfd3c72e577ed44e7e2c82252edeed4e66f382c2020516ae7b8929a8",
        "receiver-load-fault": "a90261a333d8a33c97acebc9bc4fb34fb9f62928578d7adbf1f224f81a6a6550",
        "control": "33a94383628894231c5582b2a3d488f567b6fb4e4a64ebbe071c3a0981ce28d6",
        "value-fault": "6f33a63c714db4badb4a45003c692653236e2c23ff8a38ac1ba8ba06b61857b0",
        "split-fault": "3457aae4cefa31a77bff8979e27a44351ee2f1c8e15191a701207c857f9ec03a",
        "unknown-capacitor-fault": "6ce4296c147a9e4bdb088a98906b569f38a560267066611d3cb298114b8be535",
    }
)
EXPECTED_SUBJECTS = MappingProxyType(
    {
        "control": None,
        "receiver-load-control": None,
        "receiver-load-fault": "sensor-input: mapped first-order RC low-pass filter",
        "external-capacitor-fault": "sensor-input: mapped first-order RC low-pass filter",
        "custom-known-resistor-fault": "sensor-input: mapped first-order RC low-pass filter",
        "custom-resistor-fault": "sensor-input: mapped first-order RC low-pass filter",
        "custom-reference-fault": "sensor-input: mapped first-order RC low-pass filter",
        "value-fault": "sensor-input: mapped first-order RC low-pass filter",
        "split-fault": "sensor-input: mapped first-order RC low-pass filter",
        "unknown-capacitor-fault": "sensor-input: mapped first-order RC low-pass filter",
    }
)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.native_kicad
@pytest.mark.slow
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_RC_FILTER_FIXTURES") != "1",
    reason="native RC-filter fixtures run in the digest-pinned acceptance lane",
)
@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
def test_native_rc_filter_faults_and_control_are_source_bound(
    tmp_path: Path,
    version: str,
) -> None:
    fixture_root = Path(__file__).parent / "fixtures/design_lint"
    for case, relative in FIXTURES.items():
        assert (
            hashlib.sha256((fixture_root / relative).read_bytes()).hexdigest()
            == (EXPECTED_SOURCE_HASHES[case])
        )

    mapping = rc_filter_map()
    (item,) = mapping.filters
    mapping = mapping.model_copy(
        update={
            "filters": (
                item.model_copy(
                    update={
                        "fault_source_current_limits": RcFaultSourceCurrentLimits(
                            minimum_a=0, maximum_a=0.01, basis="Synthetic source fault limit"
                        ),
                        "fault_resistor_limits": RcFaultResistorLimits(
                            maximum_voltage_v=5,
                            maximum_power_w=0.1,
                            maximum_utilization_fraction=1,
                            basis="Synthetic fault stress",
                        ),
                        "fault_limits": RcFaultLimits(
                            input_minimum_v=0,
                            input_maximum_v=3.3,
                            minimum_output_v=0,
                            maximum_output_v=3.3,
                            basis="Synthetic fault window",
                        ),
                        "resistor_tolerance_percent": 1.0,
                        "capacitor_tolerance_percent": 1.0,
                        "tolerance_basis": "Synthetic RC limits",
                        "terminations": RcFilterTerminations(
                            source_minimum_ohms=0,
                            source_maximum_ohms=0,
                            load_minimum_ohms=1e9,
                            load_maximum_ohms=1e9,
                            basis="Synthetic terminations",
                        ),
                        "passband": RcPassbandRequirement(
                            frequency_hz=100,
                            minimum_gain=0.95,
                            basis="Synthetic passband limit",
                        ),
                        "stopband": RcStopbandRequirement(
                            frequency_hz=10000,
                            maximum_gain=0.3,
                            basis="Synthetic stopband limit",
                        ),
                        "settling_budget": RcSettlingBudget(
                            required_time_constants=5,
                            maximum_settling_ns=1000000,
                            basis="Synthetic settling budget",
                        ),
                        "capacitor_voltage_limit": RcCapacitorVoltageLimit(
                            maximum_input_voltage_v=3.3,
                            allowable_v=6.3,
                            maximum_utilization_fraction=0.8,
                            basis="Synthetic capacitor derating",
                        ),
                        "power_limit": RcResistorPowerLimit(
                            maximum_input_voltage_v=3.3,
                            allowable_w=0.1,
                            maximum_utilization_fraction=0.8,
                            basis="Synthetic RC derating",
                        ),
                        "minimum_dc_gain": 0.99,
                        "maximum_dc_gain": 1.0,
                        "dc_gain_basis": "Synthetic gain window",
                    }
                ),
            )
        }
    )
    policy = DesignLintPolicy(rc_filter_map=mapping)
    receiver_map = mapping.model_copy(
        update={
            "filters": (
                mapping.filters[0].model_copy(
                    update={
                        "receiver_load": RcReceiverLoad(
                            reference="U1",
                            pin="U1.1",
                            expected_symbol="Synthetic:Receiver",
                            expected_footprint="Synthetic:SOIC",
                            expected_pin_function="IN",
                            basis="Synthetic receiver impedance",
                        ),
                    }
                ),
            ),
        }
    )
    receiver_policy = DesignLintPolicy(rc_filter_map=receiver_map)
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    root, _ = synthetic_design_lint_project(
        tmp_path,
        policy,
        project_id="controller",
        kicad_version=version,
        image=image,
    )
    log = HostedLog(root, f"native-rc-filter-{version}")
    reports = component_lint_fixture_lane(
        root,
        project="controller",
        image=image,
        log=log,
        fixture_prefix="rc-filter-fixture",
        project_id_prefix="synthetic-rc-filter",
        rule_id=RULE_ID,
        fixtures=FIXTURES,
        expected_subjects=EXPECTED_SUBJECTS,
        policy=policy,
        case_policies={
            "receiver-load-control": receiver_policy,
            "receiver-load-fault": receiver_policy,
        },
    )

    events = tuple(json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines())
    results = {
        event["stage"]: event for event in events if "rc-filter-fixture/" in event.get("stage", "")
    }
    assert set(results) == {
        "rc-filter-fixture/native-export",
        "rc-filter-fixture/control",
        "rc-filter-fixture/receiver-load-control",
        "rc-filter-fixture/receiver-load-fault",
        "rc-filter-fixture/external-capacitor-fault",
        "rc-filter-fixture/custom-known-resistor-fault",
        "rc-filter-fixture/custom-resistor-fault",
        "rc-filter-fixture/custom-reference-fault",
        "rc-filter-fixture/value-fault",
        "rc-filter-fixture/split-fault",
        "rc-filter-fixture/unknown-capacitor-fault",
    }
    native = results["rc-filter-fixture/native-export"]
    assert native["status"] == "PASS"
    assert native["kicad_version"] == version
    assert native["image"] == image
    assert native["source_hashes"] == ",".join(
        f"{case}:{EXPECTED_SOURCE_HASHES[case]}" for case in FIXTURES
    )
    assert_native_fixture_mounts(root, native["command_receipt"])

    receiver_control = reports["receiver-load-control"].rc_filter_coverage.entries[0]
    receiver_fault = reports["receiver-load-fault"].rc_filter_coverage.entries[0]
    assert receiver_control.status == "COMPLETE"
    assert receiver_fault.status == "INCOMPLETE"
    assert any("U1.1 must connect" in issue for issue in receiver_fault.issues)

    control = reports["control"].rc_filter_coverage
    assert control.status == "COMPLETE"
    assert control.netlist_sha256 == reports["control"].netlist_sha256
    entry = control.entries[0]
    assert entry.pin_nets == {
        "R1.1": ("FILTER_IN",),
        "R1.2": ("FILTER_OUT",),
        "C1.1": ("FILTER_OUT",),
        "C1.2": ("GND",),
    }
    assert entry.fault_source_current_maximum_a is not None
    assert entry.fault_resistor_voltage_maximum_v == 3.3
    assert len(entry.fault_results) == 4
    assert entry.calculated_passband_gain_minimum is not None
    assert entry.calculated_stopband_gain_maximum is not None
    assert entry.calculated_settling_maximum_ns is not None
    assert entry.calculated_capacitor_dc_voltage_maximum_v is not None
    assert entry.calculated_resistor_power_maximum_w is not None
    assert entry.resistance_ohms == 1000
    assert entry.capacitance_pf == 100000
    assert entry.calculated_corner_minimum_hz is not None
    assert entry.calculated_corner_maximum_hz is not None
    assert entry.loaded_corner_minimum_hz is not None
    assert entry.loaded_dc_gain_minimum is not None
    value_fault = reports["value-fault"].rc_filter_coverage.entries[0]
    assert value_fault.status == "OUT_OF_RANGE"
    assert value_fault.capacitance_pf == 220000
    split_fault = reports["split-fault"].rc_filter_coverage.entries[0]
    assert split_fault.status == "INCOMPLETE"
    assert split_fault.pin_nets["C1.1"] == ("OTHER",)
    external = reports["external-capacitor-fault"].rc_filter_coverage.entries[0]
    assert external.status == "INCOMPLETE"
    assert external.unlisted_parallel_components == ("C2",)
    unknown = reports["unknown-capacitor-fault"].rc_filter_coverage.entries[0]
    assert unknown.status == "INCOMPLETE"
    assert unknown.unlisted_parallel_components == ("C2",)

    custom = reports["custom-reference-fault"].rc_filter_coverage.entries[0]
    assert custom.status == "INCOMPLETE"
    assert custom.unlisted_parallel_components == ("X2",)

    custom = reports["custom-resistor-fault"].rc_filter_coverage.entries[0]
    assert custom.status == "INCOMPLETE"
    assert custom.unlisted_parallel_components == ("X2",)

    known = reports["custom-known-resistor-fault"].rc_filter_coverage.entries[0]
    assert known.status == "INCOMPLETE"
    assert known.unlisted_parallel_components == ("X2",)

    for case in FIXTURES:
        result = results[f"rc-filter-fixture/{case}"]
        assert result["status"] == "PASS"
        assert result["kicad_version"] == version
        assert result["image"] == image
        assert result["source_sha256"] == EXPECTED_SOURCE_HASHES[case]
        assert result["erc_errors"] == "none"
        assert result["repeatable"] == "true"
        assert result["normalized_netlist_sha256"] == result["repeat_normalized_netlist_sha256"]
        assert result["normalized_erc_sha256"] == result["repeat_normalized_erc_sha256"]
