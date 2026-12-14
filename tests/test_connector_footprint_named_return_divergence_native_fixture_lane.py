"""Exact-version native acceptance for connector return-net splits."""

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

RULE_ID = "connector.footprint_named_return_assignment_divergence"
FAULT_CASE = "footprint-alias-named-return-divergence-fault"
CONTROL_CASE = "footprint-alias-named-return-divergence-control"
THREE_PEER_FAULT_CASE = "footprint-alias-named-return-three-peer-fault"
THREE_PEER_CONTROL_CASE = "footprint-alias-named-return-three-peer-control"
FIXTURE_CASES = (FAULT_CASE, CONTROL_CASE, THREE_PEER_FAULT_CASE, THREE_PEER_CONTROL_CASE)
EXPECTED_SOURCE_HASHES = MappingProxyType(
    {
        FAULT_CASE: "d456e780726dfcdb0fd347e371254ae4627d35a59efe54307beeb01ae77eb5c2",
        CONTROL_CASE: "8c4ca2961ed18776b4a26c76dafafb9e980736b1d0a47c7408130436fc9e7af4",
        THREE_PEER_FAULT_CASE: "e660e07659ff2403110e1ee10bf1b2380b63a266a2cdc2c6cef876f51f4cfc9e",
        THREE_PEER_CONTROL_CASE: "5115a6e1a0d4d50e162dbd67fff989918a893c7763f48a83866f346c8b74a7cf",
    }
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.interface_lint]


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_named_return_fixture_sources_match_reviewed_hashes() -> None:
    sources = connector_return_fixture_sources(
        Path(__file__).resolve().parent / "fixtures/design_lint"
    )
    assert {
        case: hashlib.sha256(sources[case].read_bytes()).hexdigest() for case in FIXTURE_CASES
    } == dict(EXPECTED_SOURCE_HASHES)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_named_return_fixtures_are_registered_for_native_capture() -> None:
    fixture_root = Path(__file__).resolve().parent / "fixtures/design_lint"
    sources = connector_return_fixture_sources(fixture_root)
    expected_directory = fixture_root / "connector-footprint-named-return-divergence-native"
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
def test_native_named_return_fault_control_are_repeatable(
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

    log = HostedLog(root, f"native-named-return-divergence-{project}")
    context = prepare_connector_return_fixture_context(
        root,
        project=project,
        image=config.image,
        log=log,
        case_names=FIXTURE_CASES,
        stage_prefix="named-return-divergence-fixture",
        rule_overrides_by_case={FAULT_CASE: (RULE_ID,), THREE_PEER_FAULT_CASE: (RULE_ID,)},
    )
    events = tuple(json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines())
    native_events = tuple(
        item
        for item in events
        if item.get("stage") == "named-return-divergence-fixture/native-export"
    )
    assert tuple(item["status"] for item in native_events) == ("START", "PASS")
    assert native_events[-1]["kicad_version"] == version
    assert context.source_hashes == EXPECTED_SOURCE_HASHES
    assert_native_fixture_mounts(root, native_events[-1]["command_receipt"])

    fault = context.reports[FAULT_CASE, "first"]
    observed = context.observed_contracts[FAULT_CASE, "first"]
    findings = tuple(item for item in fault.findings if item.rule_id == RULE_ID)
    assert fault.status == "REVIEW"
    assert len(findings) == 1
    assert findings[0].disposition == "OPEN"
    assert findings[0].evidence["assignments"] == (
        "J1.1=RETURN_DOMAIN_A",
        "J2.1=RETURN_DOMAIN_B",
    )
    assert findings[0].evidence["common_anchor_pin_numbers"] == ("2",)
    assert observed.pin_functions["J1.1"] == "GND"
    assert observed.pin_electrical_types["J1.1"] == "passive"
    coverage = fault.connector_peer_pin_coverage
    assert coverage is not None
    assert coverage.footprint_alias_coverage.named_return_divergence_finding_count == 1

    three_peer_fault = context.reports[THREE_PEER_FAULT_CASE, "first"]
    three_peer_observed = context.observed_contracts[THREE_PEER_FAULT_CASE, "first"]
    three_peer_findings = tuple(
        item for item in three_peer_fault.findings if item.rule_id == RULE_ID
    )
    assert three_peer_fault.status == "REVIEW"
    assert len(three_peer_findings) == 1
    assert three_peer_findings[0].evidence["assignments"] == (
        "J1.1=RETURN_DOMAIN_A",
        "J2.1=RETURN_DOMAIN_B",
        "J3.1=RETURN_DOMAIN_C",
    )
    assert three_peer_findings[0].evidence["common_anchor_pin_numbers"] == ("2",)
    assert three_peer_observed.pin_functions["J3.1"] == "GND"
    assert three_peer_observed.pin_electrical_types["J3.1"] == "passive"
    three_peer_coverage = three_peer_fault.connector_peer_pin_coverage
    assert three_peer_coverage is not None
    assert three_peer_coverage.footprint_alias_coverage.named_return_divergence_finding_count == 1

    control = context.reports[CONTROL_CASE, "first"]
    assert control.status == "PASS"
    assert not any(item.rule_id == RULE_ID for item in control.findings)
    three_peer_control = context.reports[THREE_PEER_CONTROL_CASE, "first"]
    assert not any(item.rule_id == RULE_ID for item in three_peer_control.findings)
    for case in FIXTURE_CASES:
        assert (
            context.normalized_netlist_hashes[case, "first"]
            == context.normalized_netlist_hashes[case, "repeat"]
        )
