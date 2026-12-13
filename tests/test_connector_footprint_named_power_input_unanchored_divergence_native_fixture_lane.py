"""Exact-version native acceptance for unanchored named power-input splits."""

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
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintRuleOverride
from tests.native_fixture_support import assert_native_fixture_mounts
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)

RULE_ID = "connector.footprint_named_power_input_assignment_divergence_unanchored"
FAULT_CASE = "footprint-alias-named-power-input-unanchored-divergence-fault"
CONTROL_CASE = "footprint-alias-named-power-input-unanchored-divergence-control"
THREE_PEER_FAULT_CASE = "footprint-alias-named-power-input-unanchored-three-peer-fault"
THREE_PEER_CONTROL_CASE = "footprint-alias-named-power-input-unanchored-three-peer-control"
FIXTURE_CASES = (FAULT_CASE, CONTROL_CASE, THREE_PEER_FAULT_CASE, THREE_PEER_CONTROL_CASE)
EXPECTED_SOURCE_HASHES = MappingProxyType(
    {
        FAULT_CASE: "f18520a209118b68e165c4847f13f9bfde1619ef87c5bf208a5ed477a7dd2811",
        CONTROL_CASE: "a20e40cc502793962b5ac72df03e954a2aeb2f451a5378bb326ef0d3efd51552",
        THREE_PEER_FAULT_CASE: "8301e56e74b640830f2bdc3b025478d33f80c07500d40521b3f98e2e76f38a80",
        THREE_PEER_CONTROL_CASE: "f24050e90b459f0372f7bdecd4eced42478d8de14e24a16c32aa5b02a5d3c1ef",
    }
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unanchored_named_power_input_divergence_sources_match_reviewed_hashes() -> None:
    fixture_root = Path(__file__).resolve().parent / "fixtures/design_lint"
    sources = connector_return_fixture_sources(fixture_root)
    assert {
        case: hashlib.sha256(sources[case].read_bytes()).hexdigest() for case in FIXTURE_CASES
    } == EXPECTED_SOURCE_HASHES


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unanchored_named_power_input_divergence_sources_are_registered() -> None:
    fixture_root = Path(__file__).resolve().parent / "fixtures/design_lint"
    sources = connector_return_fixture_sources(fixture_root)
    expected_directory = (
        fixture_root / "connector-footprint-named-power-input-unanchored-divergence-native"
    )
    assert sources[FAULT_CASE] == expected_directory / "fault.kicad_sch"
    assert sources[CONTROL_CASE] == expected_directory / "control.kicad_sch"
    assert sources[THREE_PEER_FAULT_CASE] == expected_directory / "three-peer-fault.kicad_sch"
    assert sources[THREE_PEER_CONTROL_CASE] == expected_directory / "three-peer-control.kicad_sch"
    assert {case: CONNECTOR_RETURN_FIXTURE_SOURCE_HASHES[case] for case in FIXTURE_CASES} == dict(
        EXPECTED_SOURCE_HASHES
    )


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
def test_native_unanchored_named_power_input_fault_control_are_repeatable(
    tmp_path: Path,
    project: str,
    version: str,
) -> None:
    from kicad_tooling.ci_hosted_connector_return_context import (
        prepare_connector_return_fixture_context,
    )

    image = PINNED_NATIVE_KICAD_IMAGES[version]
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Synthetic native case opts in to unanchored power-input review.",
            ),
        )
    )
    root, _ = synthetic_design_lint_project(
        tmp_path,
        policy,
        project_id=project,
        kicad_version=version,
        image=image,
    )
    config = selected_config(root, project)
    assert (config.kicad_version, config.image) == (version, image)
    log = HostedLog(root, f"native-named-power-input-unanchored-divergence-{project}")
    context = prepare_connector_return_fixture_context(
        root,
        project=project,
        image=config.image,
        log=log,
        case_names=FIXTURE_CASES,
        stage_prefix="named-power-input-unanchored-divergence-fixture",
        rule_overrides_by_case={FAULT_CASE: (RULE_ID,), THREE_PEER_FAULT_CASE: (RULE_ID,)},
    )
    events = tuple(json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines())
    native_events = tuple(
        item
        for item in events
        if item.get("stage") == "named-power-input-unanchored-divergence-fixture/native-export"
    )
    assert tuple(item["status"] for item in native_events) == ("START", "PASS")
    assert native_events[-1]["kicad_version"] == version
    assert context.source_hashes == EXPECTED_SOURCE_HASHES
    assert_native_fixture_mounts(root, native_events[-1]["command_receipt"])

    fault = context.reports[FAULT_CASE, "first"]
    findings = tuple(item for item in fault.findings if item.rule_id == RULE_ID)
    assert fault.status == "REVIEW"
    assert len(findings) == 1
    assert findings[0].evidence["assignments"] == (
        "J1.1=SOURCE_DOMAIN_ALPHA",
        "J2.1=SOURCE_DOMAIN_BETA",
    )
    assert findings[0].evidence["common_anchor_pin_numbers"] == ()
    coverage = fault.connector_peer_pin_coverage
    assert coverage is not None
    alias = coverage.footprint_alias_coverage
    assert alias.common_anchor_group_count == 0
    assert alias.unanchored_named_power_input_divergence_pin_group_count == 1
    assert alias.unanchored_general_named_power_input_divergence_finding_count == 1

    three_peer_fault = context.reports[THREE_PEER_FAULT_CASE, "first"]
    three_peer_findings = tuple(
        item for item in three_peer_fault.findings if item.rule_id == RULE_ID
    )
    assert three_peer_fault.status == "REVIEW"
    assert len(three_peer_findings) == 1
    assert three_peer_findings[0].evidence["assignments"] == (
        "J1.1=SOURCE_DOMAIN_ALPHA",
        "J2.1=SOURCE_DOMAIN_BETA",
        "J3.1=SOURCE_DOMAIN_GAMMA",
    )
    three_peer_coverage = three_peer_fault.connector_peer_pin_coverage
    assert three_peer_coverage is not None
    assert (
        three_peer_coverage.footprint_alias_coverage.unanchored_general_named_power_input_divergence_finding_count
        == 1
    )

    control = context.reports[CONTROL_CASE, "first"]
    assert not any(item.rule_id == RULE_ID for item in control.findings)
    three_peer_control = context.reports[THREE_PEER_CONTROL_CASE, "first"]
    assert not any(item.rule_id == RULE_ID for item in three_peer_control.findings)
    for case in FIXTURE_CASES:
        assert (
            context.normalized_netlist_hashes[case, "first"]
            == context.normalized_netlist_hashes[case, "repeat"]
        )
