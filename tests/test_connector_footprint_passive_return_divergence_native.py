"""Exact-version native evidence for passive return peer divergence."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from types import MappingProxyType

import pytest

from kicad_tooling.ci_hosted_connector_return_context import (
    prepare_connector_return_fixture_context,
)
from kicad_tooling.ci_hosted_support import HostedLog
from kicad_tooling.hwrepo.electrical import selected_config
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.design_lint_fixtures.connector_passive_return_divergence import (
    RULE_ID,
)
from tests.native_fixture_support import assert_native_fixture_mounts
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
]

FAULT_CASE = "passive-return-peer-divergence-fault"
CONTROL_CASE = "passive-return-peer-divergence-control"
UNANCHORED_FAULT_CASE = "passive-return-peer-divergence-unanchored-fault"
FIXTURE_CASES = (FAULT_CASE, CONTROL_CASE, UNANCHORED_FAULT_CASE)
FIXTURE_ROOT = Path(__file__).resolve().parent / (
    "fixtures/design_lint/connector-footprint-passive-return-divergence-native"
)
FIXTURE_SOURCES = MappingProxyType(
    {
        FAULT_CASE: FIXTURE_ROOT / "fault.kicad_sch",
        CONTROL_CASE: FIXTURE_ROOT / "control.kicad_sch",
        UNANCHORED_FAULT_CASE: FIXTURE_ROOT / "unanchored-fault.kicad_sch",
    }
)
EXPECTED_SOURCE_HASHES = MappingProxyType(
    {
        FAULT_CASE: "613c6c8d245f240dc87953050720c07c22fee89590f99f2f7c3b016f191154b3",
        CONTROL_CASE: "623323f0a0aa1136908474dc424ef985839ec103ecb280832d4cb6a8fa394ed5",
        UNANCHORED_FAULT_CASE: "b00cfa5aeed7fe8872219c5438985fbbc2efc5d9e73d5578011e54ee14677147",
    }
)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_passive_return_fixture_sources_match_reviewed_hashes() -> None:
    actual = {
        case: hashlib.sha256(FIXTURE_SOURCES[case].read_bytes()).hexdigest()
        for case in FIXTURE_CASES
    }

    assert actual == EXPECTED_SOURCE_HASHES


@pytest.mark.native_kicad
@pytest.mark.slow
@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="digest-pinned native connector fixtures run in package acceptance",
)
@pytest.mark.parametrize(
    ("project", "version"),
    (("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5")),
)
def test_native_passive_return_peer_divergence_cases_are_repeatable(
    tmp_path: Path,
    project: str,
    version: str,
) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    root, _ = synthetic_design_lint_project(
        tmp_path,
        DesignLintPolicy(),
        project_id=project,
        kicad_version=version,
        image=image,
    )
    config = selected_config(root, project)
    assert (config.kicad_version, config.image) == (version, image)

    log = HostedLog(root, f"native-passive-return-peer-divergence-{project}")
    context = prepare_connector_return_fixture_context(
        root,
        project=project,
        image=config.image,
        log=log,
        case_names=FIXTURE_CASES,
        stage_prefix="passive-return-peer-divergence-fixture",
        rule_overrides_by_case={FAULT_CASE: (RULE_ID,)},
        fixture_sources_by_case=FIXTURE_SOURCES,
        expected_source_hashes_by_case=EXPECTED_SOURCE_HASHES,
    )
    events = tuple(json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines())
    native_events = tuple(
        item
        for item in events
        if item.get("stage") == "passive-return-peer-divergence-fixture/native-export"
    )
    assert tuple(item["status"] for item in native_events) == ("START", "PASS")
    assert native_events[-1]["kicad_version"] == version
    assert context.source_hashes == dict(EXPECTED_SOURCE_HASHES)
    assert_native_fixture_mounts(root, native_events[-1]["command_receipt"])

    fault = context.reports[FAULT_CASE, "first"]
    fault_observed = context.observed_contracts[FAULT_CASE, "first"]
    fault_coverage = fault.connector_peer_pin_coverage
    assert fault.status == "REVIEW"
    assert {item.rule_id for item in fault.findings} == {
        RULE_ID,
        "connector.repeated_pin_function",
    }
    assert fault_coverage is not None
    alias = fault_coverage.footprint_alias_coverage
    assert alias.passive_return_different_assignment_pin_group_count == 1
    assert alias.passive_return_divergence_finding_count == 1
    assert fault_observed.pin_functions["J1.2"] == "GND"
    assert fault_observed.pin_electrical_types["J1.2"] == "passive"
    assert set(fault_observed.nets["AUX_DETECT_A"]) == {"J1.2"}
    assert set(fault_observed.nets["AUX_DETECT_B"]) == {"J2.2"}
    assert set(fault_observed.nets["COMMON_ANCHOR"]) == {"J1.1", "J2.1"}

    control = context.reports[CONTROL_CASE, "first"]
    control_coverage = control.connector_peer_pin_coverage
    assert control.status == "PASS"
    assert not control.findings
    assert control_coverage is not None
    assert control_coverage.footprint_alias_coverage.passive_return_divergence_finding_count == 0
    assert set(context.observed_contracts[CONTROL_CASE, "first"].nets["AUX_DETECT"]) == {
        "J1.2",
        "J2.2",
    }

    unanchored = context.reports[UNANCHORED_FAULT_CASE, "first"]
    unanchored_observed = context.observed_contracts[UNANCHORED_FAULT_CASE, "first"]
    unanchored_coverage = unanchored.connector_peer_pin_coverage
    assert unanchored.status == "REVIEW"
    assert {item.rule_id for item in unanchored.findings} == {
        "connector.repeated_pin_function",
        "connector.footprint_peer_unanchored_scope_coverage_missing",
    }
    assert RULE_ID not in {item.rule_id for item in unanchored.findings}
    assert unanchored_coverage is not None
    unanchored_alias = unanchored_coverage.footprint_alias_coverage
    assert unanchored_alias.passive_return_different_assignment_pin_group_count == 1
    assert unanchored_alias.unanchored_passive_return_divergence_pin_group_count == 1
    assert unanchored_alias.passive_return_divergence_finding_count == 0
    assert unanchored_observed.pin_functions["J1.2"] == "GND"
    assert unanchored_observed.pin_electrical_types["J1.2"] == "passive"
    assert set(unanchored_observed.nets["ANCHOR_A"]) == {"J1.1"}
    assert set(unanchored_observed.nets["ANCHOR_B"]) == {"J2.1"}
    assert set(unanchored_observed.nets["AUX_DETECT_A"]) == {"J1.2"}
    assert set(unanchored_observed.nets["AUX_DETECT_B"]) == {"J2.2"}

    for case in FIXTURE_CASES:
        assert (
            context.normalized_netlist_hashes[case, "first"]
            == context.normalized_netlist_hashes[case, "repeat"]
        )
