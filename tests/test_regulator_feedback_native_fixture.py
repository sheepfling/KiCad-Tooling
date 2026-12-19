"""Exact-version native evidence for mapped regulator-feedback lint."""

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
from kicad_tooling.hwrepo.regulator_divider_current import RegulatorDividerCurrentLimits
from kicad_tooling.hwrepo.regulator_divider_power import RegulatorDividerPowerLimits
from kicad_tooling.hwrepo.regulator_divider_voltage import RegulatorDividerVoltageLimits
from kicad_tooling.hwrepo.regulator_feedback_models import FeedbackInputCurrentBounds
from kicad_tooling.hwrepo.regulator_headroom import RegulatorHeadroomRequirement
from kicad_tooling.hwrepo.regulator_minimum_load import RegulatorMinimumLoadRequirement
from kicad_tooling.hwrepo.regulator_reverse_bias import RegulatorReverseBiasRequirement
from kicad_tooling.hwrepo.regulator_thermal import RegulatorThermalRequirement
from tests.native_fixture_support import assert_native_fixture_mounts
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)
from tests.test_regulator_feedback import regulator_feedback_map

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]

RULE_ID = "power.regulator_feedback_mismatch"
FIXTURES = MappingProxyType(
    {
        "control": "regulator-feedback-native/control.kicad_sch",
        "value-fault": "regulator-feedback-native/value-fault.kicad_sch",
        "split-feedback-fault": "regulator-feedback-native/split-feedback-fault.kicad_sch",
        "headroom-fault": "regulator-feedback-native/control.kicad_sch",
        "thermal-fault": "regulator-feedback-native/control.kicad_sch",
        "load-fault": "regulator-feedback-native/control.kicad_sch",
        "reverse-bias-fault": "regulator-feedback-native/control.kicad_sch",
    }
)
EXPECTED_SOURCE_HASHES = MappingProxyType(
    {
        "control": "aa5c3ceef8fa31963f8eaa2b5d959091447c2d72a69d1f6605e522d3286dc28d",
        "value-fault": "c01a9f3bae34d84c9f568b92133359ac98d4c1ffdb9629bbaa70b585b607d9c4",
        "split-feedback-fault": "884603ea08c129a8ebd41160df1ffaac0f72daa1080788da16d1cbd3482ba0d5",
        "headroom-fault": "aa5c3ceef8fa31963f8eaa2b5d959091447c2d72a69d1f6605e522d3286dc28d",
        "thermal-fault": "aa5c3ceef8fa31963f8eaa2b5d959091447c2d72a69d1f6605e522d3286dc28d",
        "load-fault": "aa5c3ceef8fa31963f8eaa2b5d959091447c2d72a69d1f6605e522d3286dc28d",
        "reverse-bias-fault": "aa5c3ceef8fa31963f8eaa2b5d959091447c2d72a69d1f6605e522d3286dc28d",
    }
)
EXPECTED_SUBJECTS = MappingProxyType(
    {
        "control": None,
        "value-fault": "U1: mapped feedback divider",
        "split-feedback-fault": "U1: mapped feedback divider",
        "headroom-fault": "U1: mapped feedback divider",
        "thermal-fault": "U1: mapped feedback divider",
        "load-fault": "U1: mapped feedback divider",
        "reverse-bias-fault": "U1: mapped feedback divider",
    }
)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_native_regulator_feedback_fixture_sources_are_pinned() -> None:
    fixture_root = Path(__file__).parent / "fixtures/design_lint"
    assert set(FIXTURES) == set(EXPECTED_SOURCE_HASHES)
    for case, relative in FIXTURES.items():
        assert (
            hashlib.sha256((fixture_root / relative).read_bytes()).hexdigest()
            == (EXPECTED_SOURCE_HASHES[case])
        )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.native_kicad
@pytest.mark.slow
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_REGULATOR_FEEDBACK_FIXTURES") != "1",
    reason="native regulator-feedback fixtures run in the digest-pinned acceptance lane",
)
@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
def test_native_regulator_feedback_faults_and_control_are_source_bound(
    tmp_path: Path,
    version: str,
) -> None:
    fixture_root = Path(__file__).parent / "fixtures/design_lint"
    for case, relative in FIXTURES.items():
        assert (
            hashlib.sha256((fixture_root / relative).read_bytes()).hexdigest()
            == (EXPECTED_SOURCE_HASHES[case])
        )

    mapping = regulator_feedback_map()
    (requirement,) = mapping.regulators
    mapping = mapping.model_copy(
        update={
            "regulators": (
                requirement.model_copy(
                    update={
                        "upper_resistor": requirement.upper_resistor.model_copy(
                            update={"tolerance_percent": 1.0, "tolerance_basis": "Synthetic upper"}
                        ),
                        "lower_resistor": requirement.lower_resistor.model_copy(
                            update={"tolerance_percent": 1.0, "tolerance_basis": "Synthetic lower"}
                        ),
                        "minimum_target_output_voltage_v": 4.9,
                        "maximum_target_output_voltage_v": 5.7,
                        "power_limits": RegulatorDividerPowerLimits(
                            upper_allowable_w=0.1,
                            lower_allowable_w=0.1,
                            maximum_utilization_fraction=0.8,
                            basis="Synthetic derating",
                        ),
                        "reverse_bias": RegulatorReverseBiasRequirement(
                            maximum_off_output_v=3.3,
                            minimum_off_input_v=0.3,
                            maximum_reverse_voltage_v=3,
                            basis="Synthetic off-state limits",
                        ),
                        "minimum_load": RegulatorMinimumLoadRequirement(
                            minimum_external_load_a=0,
                            maximum_external_load_a=0.1,
                            required_minimum_output_load_a=1e-6,
                            maximum_allowed_output_load_a=0.2,
                            maximum_load_basis="Synthetic output rating",
                            basis="Synthetic minimum load",
                        ),
                        "thermal": RegulatorThermalRequirement(
                            maximum_load_a=0.2,
                            maximum_quiescent_a=0.001,
                            maximum_ambient_c=40,
                            maximum_theta_ja_c_per_w=50,
                            maximum_junction_c=150,
                            basis="Synthetic thermal",
                        ),
                        "headroom": RegulatorHeadroomRequirement(
                            input_pin="U1.3",
                            expected_input_pin_function="VIN",
                            input_net="VIN",
                            minimum_input_v=7,
                            maximum_input_v=12,
                            maximum_operating_input_v=15,
                            operating_limit_basis="Synthetic operating rating",
                            maximum_dropout_v=0.5,
                            required_margin_v=0.2,
                            basis="Synthetic headroom",
                        ),
                        "current_limits": RegulatorDividerCurrentLimits(
                            upper_minimum_a=0,
                            upper_maximum_a=1e-3,
                            lower_minimum_a=1e-6,
                            lower_maximum_a=1e-3,
                            basis="Synthetic currents",
                        ),
                        "voltage_limits": RegulatorDividerVoltageLimits(
                            upper_allowable_v=10,
                            lower_allowable_v=10,
                            maximum_utilization_fraction=0.8,
                            basis="Synthetic voltage limits",
                        ),
                        "feedback_input_current": FeedbackInputCurrentBounds(
                            minimum_a=0, maximum_a=1e-6, basis="Synthetic FB current limits"
                        ),
                    }
                ),
            )
        }
    )
    policy = DesignLintPolicy(regulator_feedback_map=mapping)
    active = mapping.regulators[0]
    assert active.reverse_bias is not None
    assert (
        active.headroom is not None
        and active.thermal is not None
        and active.minimum_load is not None
    )
    case_requirements = {
        "reverse-bias-fault": active.model_copy(
            update={
                "reverse_bias": active.reverse_bias.model_copy(
                    update={"maximum_reverse_voltage_v": 2}
                )
            }
        ),
        "headroom-fault": active.model_copy(
            update={"headroom": active.headroom.model_copy(update={"minimum_input_v": 5.5})}
        ),
        "thermal-fault": active.model_copy(
            update={"thermal": active.thermal.model_copy(update={"maximum_junction_c": 45})}
        ),
        "load-fault": active.model_copy(
            update={
                "minimum_load": active.minimum_load.model_copy(
                    update={"maximum_allowed_output_load_a": 0.05}
                )
            }
        ),
    }
    case_policies = {
        name: DesignLintPolicy(
            regulator_feedback_map=mapping.model_copy(update={"regulators": (item,)})
        )
        for name, item in case_requirements.items()
    }
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    root, _ = synthetic_design_lint_project(
        tmp_path,
        policy,
        project_id="controller",
        kicad_version=version,
        image=image,
    )
    log = HostedLog(root, f"native-regulator-feedback-{version}")
    reports = component_lint_fixture_lane(
        root,
        project="controller",
        image=image,
        log=log,
        fixture_prefix="regulator-feedback-fixture",
        project_id_prefix="synthetic-regulator-feedback",
        rule_id=RULE_ID,
        fixtures=FIXTURES,
        expected_subjects=EXPECTED_SUBJECTS,
        policy=policy,
        case_policies=case_policies,
    )

    events = tuple(json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines())
    results = {
        event["stage"]: event
        for event in events
        if "regulator-feedback-fixture/" in event.get("stage", "")
    }
    assert set(results) == {
        "regulator-feedback-fixture/native-export",
        "regulator-feedback-fixture/control",
        "regulator-feedback-fixture/value-fault",
        "regulator-feedback-fixture/split-feedback-fault",
        "regulator-feedback-fixture/headroom-fault",
        "regulator-feedback-fixture/thermal-fault",
        "regulator-feedback-fixture/load-fault",
        "regulator-feedback-fixture/reverse-bias-fault",
    }
    native = results["regulator-feedback-fixture/native-export"]
    assert native["status"] == "PASS"
    assert native["kicad_version"] == version
    assert native["image"] == image
    assert native["source_hashes"] == ",".join(
        f"{case}:{EXPECTED_SOURCE_HASHES[case]}" for case in FIXTURES
    )
    assert_native_fixture_mounts(root, native["command_receipt"])

    control_coverage = reports["control"].regulator_feedback_coverage
    assert control_coverage.status == "COMPLETE"
    assert control_coverage.netlist_sha256 == reports["control"].netlist_sha256
    control_entry = control_coverage.entries[0]
    assert control_entry.status == "COMPLETE"
    assert control_entry.pin_nets == {
        "U1.1": ("REG_OUT",),
        "U1.2": ("FB",),
        "U1.3": ("VIN",),
        "R1.1": ("REG_OUT",),
        "R1.2": ("FB",),
        "R2.1": ("FB",),
        "R2.2": ("GND",),
    }
    assert control_entry.nominal_resistance_ohms == {"R1": 180000.0, "R2": 33000.0}
    assert control_entry.resistor_tolerance_percent == {"R1": 1.0, "R2": 1.0}
    assert control_entry.calculated_reverse_voltage_v == 3
    assert control_entry.calculated_output_load_a is not None
    assert control_entry.calculated_thermal_bounds is not None
    assert control_entry.calculated_headroom_margin_v is not None
    assert control_entry.calculated_branch_current_a is not None
    assert control_entry.calculated_upper_voltage_maximum_v is not None
    assert control_entry.calculated_lower_voltage_maximum_v is not None
    assert control_entry.calculated_upper_power_maximum_w is not None
    assert control_entry.calculated_lower_power_maximum_w is not None
    assert control_entry.power_limits is not None
    assert control_entry.power_limits.basis == "Synthetic derating"
    assert control_entry.feedback_input_current is not None
    assert control_entry.feedback_input_current.maximum_a == 1e-6
    assert control_entry.calculated_output_minimum_v is not None
    assert control_entry.calculated_output_maximum_v is not None
    assert control_entry.calculated_output_minimum_v < control_entry.calculated_output_maximum_v

    for case, expected_issue in (
        ("headroom-fault", "headroom"),
        ("thermal-fault", "junction temperature"),
        ("load-fault", "maximum output load"),
        ("reverse-bias-fault", "reverse voltage"),
    ):
        coverage = reports[case].regulator_feedback_coverage
        assert coverage.netlist_sha256 == reports[case].netlist_sha256
        assert coverage.entries[0].status == "OUT_OF_RANGE"
        assert any(expected_issue in issue for issue in coverage.entries[0].issues)

    value_coverage = reports["value-fault"].regulator_feedback_coverage
    assert value_coverage.status == "COMPLETE"
    value_entry = value_coverage.entries[0]
    assert value_entry.status == "OUT_OF_RANGE"
    assert value_entry.nominal_resistance_ohms == {"R1": 220000.0, "R2": 33000.0}
    assert (value_entry.calculated_output_minimum_v or 0) > value_entry.target_output_maximum_v

    split_coverage = reports["split-feedback-fault"].regulator_feedback_coverage
    assert split_coverage.status == "INCOMPLETE"
    split_entry = split_coverage.entries[0]
    assert split_entry.status == "INCOMPLETE"
    assert split_entry.pin_nets["R2.1"] == ("FB2",)

    for case in FIXTURES:
        result = results[f"regulator-feedback-fixture/{case}"]
        assert result["status"] == "PASS"
        assert result["kicad_version"] == version
        assert result["image"] == image
        assert result["source_sha256"] == EXPECTED_SOURCE_HASHES[case]
        assert result["erc_errors"] == "none"
        assert result["repeatable"] == "true"
        assert result["normalized_netlist_sha256"] == result["repeat_normalized_netlist_sha256"]
        assert result["normalized_erc_sha256"] == result["repeat_normalized_erc_sha256"]
