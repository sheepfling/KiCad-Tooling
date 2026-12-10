"""Exact-version native evidence for passive supply contacts open on all peers."""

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
from kicad_tooling.hwrepo.design_lint_rule_types import DesignLintRuleId
from kicad_tooling.hwrepo.electrical import selected_config
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.native_fixture_support import assert_native_fixture_mounts
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]

RULE_ID: DesignLintRuleId = "connector.footprint_passive_supply_all_open"
FAULT_CASE = "footprint-alias-passive-supply-all-open-fault"
CONTROL_CASE = "footprint-alias-passive-supply-all-open-control"
FIXTURE_CASES = (FAULT_CASE, CONTROL_CASE)
FIXTURE_ROOT = Path(__file__).resolve().parent / (
    "fixtures/design_lint/connector-footprint-passive-supply-all-open-native"
)
FIXTURE_SOURCES = MappingProxyType(
    {
        FAULT_CASE: FIXTURE_ROOT / "fault.kicad_sch",
        CONTROL_CASE: FIXTURE_ROOT / "control.kicad_sch",
    }
)
EXPECTED_SOURCE_HASHES = MappingProxyType(
    {
        FAULT_CASE: "83f5f72210a9f16bc986182a8d70a3dccf1081a49fcbed48e93d3cf2edebb171",
        CONTROL_CASE: "79c90884c2aa9cca526dd8b13c20e906d2800f94d61d9c19b7996d1d43f318ed",
    }
)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_passive_supply_all_open_fixture_sources_match_reviewed_hashes() -> None:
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
def test_native_passive_supply_all_open_fault_and_control_repeat(
    tmp_path: Path,
    project: str,
    version: str,
) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    root, _ = synthetic_design_lint_project(
        tmp_path,
        policy=DesignLintPolicy(),
        project_id=project,
        kicad_version=version,
        image=image,
    )
    config = selected_config(root, project)
    assert (config.kicad_version, config.image) == (version, image)

    log = HostedLog(root, f"native-passive-supply-all-open-{project}")
    context = prepare_connector_return_fixture_context(
        root,
        project=project,
        image=config.image,
        log=log,
        case_names=FIXTURE_CASES,
        stage_prefix="passive-supply-all-open-fixture",
        rule_overrides_by_case={case: (RULE_ID,) for case in FIXTURE_CASES},
        fixture_sources_by_case=FIXTURE_SOURCES,
        expected_source_hashes_by_case=EXPECTED_SOURCE_HASHES,
    )
    events = tuple(json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines())
    native_events = tuple(
        item
        for item in events
        if item.get("stage") == "passive-supply-all-open-fixture/native-export"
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
    assert alias.passive_supply_all_open_peer_pin_group_count == 1
    assert alias.passive_supply_all_open_finding_count == 1
    assert alias.unanchored_passive_supply_all_open_peer_pin_group_count == 0
    assert fault_observed.pin_functions["J1.1"] == "VCC"
    assert fault_observed.pin_electrical_types["J1.1"] == "passive"
    assert "VCC" not in fault_observed.nets
    assert set(fault_observed.nets["COMMON_ANCHOR"]) == {"J1.2", "J2.2"}

    control = context.reports[CONTROL_CASE, "first"]
    control_observed = context.observed_contracts[CONTROL_CASE, "first"]
    control_coverage = control.connector_peer_pin_coverage
    assert control.status == "PASS"
    assert not control.findings
    assert control_coverage is not None
    assert control_coverage.footprint_alias_coverage.passive_supply_all_open_finding_count == 0
    assert set(control_observed.nets["VCC"]) == {"J1.1", "J2.1"}
    assert set(control_observed.nets["COMMON_ANCHOR"]) == {"J1.2", "J2.2"}

    for case in FIXTURE_CASES:
        assert (
            context.normalized_netlist_hashes[case, "first"]
            == context.normalized_netlist_hashes[case, "repeat"]
        )
    assert digest(FIXTURE_SOURCES[FAULT_CASE]) == EXPECTED_SOURCE_HASHES[FAULT_CASE]
