"""Exact-version native acceptance for unanchored named power-output splits."""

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

RULE_ID = "connector.footprint_named_power_output_assignment_divergence_unanchored"
FAULT_CASE = "footprint-alias-named-power-output-unanchored-divergence-fault"
CONTROL_CASE = "footprint-alias-named-power-output-unanchored-divergence-control"
FIXTURE_CASES = (FAULT_CASE, CONTROL_CASE)
EXPECTED_SOURCE_HASHES = MappingProxyType(
    {
        FAULT_CASE: "859394f0d40aeb1cf8e7d828e03cea18add842512c0bf406bf34dceae7162b09",
        CONTROL_CASE: "bc781c0a01a5ece7046030da9ab7ee85b873f1fb9c6416e5b6ae0c496a3b8c8a",
    }
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unanchored_named_power_output_divergence_sources_match_reviewed_hashes() -> None:
    fixture_root = (
        Path(__file__).resolve().parent
        / "fixtures/design_lint/connector-footprint-named-power-output-unanchored-divergence-native"
    )
    assert {
        case: hashlib.sha256((fixture_root / f"{name}.kicad_sch").read_bytes()).hexdigest()
        for case, name in ((FAULT_CASE, "fault"), (CONTROL_CASE, "control"))
    } == EXPECTED_SOURCE_HASHES


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unanchored_named_power_output_divergence_sources_are_registered() -> None:
    fixture_root = Path(__file__).resolve().parent / "fixtures/design_lint"
    sources = connector_return_fixture_sources(fixture_root)
    expected_directory = (
        fixture_root / "connector-footprint-named-power-output-unanchored-divergence-native"
    )
    assert sources[FAULT_CASE] == expected_directory / "fault.kicad_sch"
    assert sources[CONTROL_CASE] == expected_directory / "control.kicad_sch"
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
def test_native_unanchored_named_power_output_fault_control_are_repeatable(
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
                reason="Synthetic native case opts in to unanchored power-output review.",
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
    log = HostedLog(root, f"native-named-power-output-unanchored-divergence-{project}")
    context = prepare_connector_return_fixture_context(
        root,
        project=project,
        image=config.image,
        log=log,
        case_names=FIXTURE_CASES,
        stage_prefix="named-power-output-unanchored-divergence-fixture",
        rule_overrides_by_case={FAULT_CASE: (RULE_ID,)},
    )
    events = tuple(json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines())
    native_events = tuple(
        item
        for item in events
        if item.get("stage") == "named-power-output-unanchored-divergence-fixture/native-export"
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
        "J1.1=BIAS_OUTPUT_A",
        "J2.1=BIAS_OUTPUT_B",
    )
    assert findings[0].evidence["common_anchor_pin_numbers"] == ()
    coverage = fault.connector_peer_pin_coverage
    assert coverage is not None
    alias = coverage.footprint_alias_coverage
    assert alias.common_anchor_group_count == 0
    assert alias.unanchored_named_power_output_divergence_pin_group_count == 1
    assert alias.unanchored_named_power_output_divergence_finding_count == 1

    control = context.reports[CONTROL_CASE, "first"]
    assert not any(item.rule_id == RULE_ID for item in control.findings)
    for case in FIXTURE_CASES:
        assert (
            context.normalized_netlist_hashes[case, "first"]
            == context.normalized_netlist_hashes[case, "repeat"]
        )
