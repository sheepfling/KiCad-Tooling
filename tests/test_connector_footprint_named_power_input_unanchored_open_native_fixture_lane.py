"""Exact-version native acceptance for unanchored named power-input opens."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from types import MappingProxyType

import pytest

from kicad_tooling.ci_hosted_connector_return_fixture_sources import (
    CONNECTOR_RETURN_FIXTURE_SOURCE_HASHES,
    connector_return_fixture_sources,
)
from kicad_tooling.ci_hosted_support import HostedLog
from kicad_tooling.hwrepo.electrical import selected_config
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.native_fixture_support import assert_native_fixture_mounts
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)

RULE_ID = "connector.footprint_named_power_input_open_outlier_unanchored"
FAULT_CASE = "footprint-alias-named-power-input-unanchored-open-fault"
CONTROL_CASE = "footprint-alias-named-power-input-unanchored-open-control"
THREE_PEER_FAULT_CASE = "footprint-alias-named-power-input-unanchored-open-three-peer-fault"
THREE_PEER_CONTROL_CASE = "footprint-alias-named-power-input-unanchored-open-three-peer-control"
FIXTURE_CASES = (FAULT_CASE, CONTROL_CASE, THREE_PEER_FAULT_CASE, THREE_PEER_CONTROL_CASE)
EXPECTED_SOURCE_HASHES = MappingProxyType(
    {
        FAULT_CASE: "a09fbafe17b08e7a5154b2a1d246029ebbf896b1fc6b5167fb7a1c726421c787",
        CONTROL_CASE: "e75c24912d8871f94dc0daee8a291202ffbb398ef8c03b2a865168673be4c4f8",
        THREE_PEER_FAULT_CASE: "e5e300d63fafad716f622d7cc22be213a8a9548a952732418f9d04a65a2d0ec6",
        THREE_PEER_CONTROL_CASE: "39039a0474fab7d248e043dc1f5961164b5e8994d67a8ec073dfefcf2fe2ac7b",
    }
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unanchored_named_power_input_fixture_sources_match_reviewed_hashes() -> None:
    sources = connector_return_fixture_sources(
        Path(__file__).resolve().parent / "fixtures/design_lint"
    )
    assert {
        case: hashlib.sha256(sources[case].read_bytes()).hexdigest() for case in FIXTURE_CASES
    } == dict(EXPECTED_SOURCE_HASHES)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unanchored_named_power_input_sources_are_registered_for_native_capture() -> None:
    fixture_root = Path(__file__).resolve().parent / "fixtures/design_lint"
    sources = connector_return_fixture_sources(fixture_root)
    expected_directory = (
        fixture_root / "connector-footprint-named-power-input-unanchored-open-native"
    )
    assert sources[FAULT_CASE] == expected_directory / "fault.kicad_sch"
    assert sources[CONTROL_CASE] == expected_directory / "control.kicad_sch"
    assert sources[THREE_PEER_FAULT_CASE] == expected_directory / "three-peer-fault.kicad_sch"
    assert sources[THREE_PEER_CONTROL_CASE] == expected_directory / "three-peer-control.kicad_sch"
    assert {case: CONNECTOR_RETURN_FIXTURE_SOURCE_HASHES[case] for case in FIXTURE_CASES} == dict(
        EXPECTED_SOURCE_HASHES
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.native_kicad
@pytest.mark.slow
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="digest-pinned native connector fixtures run in package acceptance",
)
@pytest.mark.parametrize(
    ("project", "version"),
    (("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5")),
)
def test_native_unanchored_named_power_input_open_fault_control_repeatably(
    tmp_path: Path,
    project: str,
    version: str,
) -> None:
    from kicad_tooling.ci_hosted_connector_return_context import (
        prepare_connector_return_fixture_context,
    )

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
    log = HostedLog(root, f"native-named-power-input-unanchored-open-{project}")
    context = prepare_connector_return_fixture_context(
        root,
        project=project,
        image=config.image,
        log=log,
        case_names=FIXTURE_CASES,
        stage_prefix="named-power-input-unanchored-open-fixture",
        rule_overrides_by_case={FAULT_CASE: (RULE_ID,), THREE_PEER_FAULT_CASE: (RULE_ID,)},
    )
    events = tuple(json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines())
    native_events = tuple(
        item
        for item in events
        if item.get("stage") == "named-power-input-unanchored-open-fixture/native-export"
    )
    assert tuple(item["status"] for item in native_events) == ("START", "PASS")
    assert native_events[-1]["kicad_version"] == version
    assert context.source_hashes == EXPECTED_SOURCE_HASHES
    assert_native_fixture_mounts(root, native_events[-1]["command_receipt"])

    fault = context.reports[FAULT_CASE, "first"]
    observed = context.observed_contracts[FAULT_CASE, "first"]
    findings = tuple(item for item in fault.findings if item.rule_id == RULE_ID)
    assert fault.status == "REVIEW", tuple(
        (item.rule_id, item.disposition, item.subject) for item in fault.findings
    )
    assert len(findings) == 1
    assert findings[0].evidence["assignments"] == ("J1.1=BIAS_RAIL", "J2.1=<unassigned>")
    assert findings[0].evidence["common_anchor_pin_numbers"] == ()
    assert observed.pin_functions["J1.1"] == "BIAS_IN"
    assert observed.pin_electrical_types["J1.1"] == "power_in"
    coverage = fault.connector_peer_pin_coverage
    assert coverage is not None
    assert coverage.footprint_alias_coverage.common_anchor_group_count == 0
    assert coverage.footprint_alias_coverage.unanchored_named_power_input_open_finding_count == 1

    three_peer_fault = context.reports[THREE_PEER_FAULT_CASE, "first"]
    three_peer_findings = tuple(
        item for item in three_peer_fault.findings if item.rule_id == RULE_ID
    )
    assert three_peer_fault.status == "REVIEW"
    assert len(three_peer_findings) == 1
    assert three_peer_findings[0].evidence["assignments"] == (
        "J1.1=BIAS_RAIL",
        "J2.1=BIAS_RAIL",
        "J3.1=<unassigned>",
    )
    assert three_peer_findings[0].evidence["common_anchor_pin_numbers"] == ()

    control = context.reports[CONTROL_CASE, "first"]
    assert not any(item.rule_id == RULE_ID for item in control.findings)
    three_peer_control = context.reports[THREE_PEER_CONTROL_CASE, "first"]
    assert not any(item.rule_id == RULE_ID for item in three_peer_control.findings)
    for case in FIXTURE_CASES:
        assert (
            context.normalized_netlist_hashes[case, "first"]
            == context.normalized_netlist_hashes[case, "repeat"]
        )
