"""Pinned KiCad checks for unanchored named signal connector divergence."""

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

RULE_ID = "connector.footprint_named_signal_assignment_divergence_unanchored"
FAULT_CASE = "footprint-alias-named-signal-unanchored-divergence-fault"
CONTROL_CASE = "footprint-alias-named-signal-unanchored-divergence-control"
FIXTURE_CASES = (FAULT_CASE, CONTROL_CASE)
EXPECTED_SOURCE_HASHES = MappingProxyType(
    {
        FAULT_CASE: "da46996cf9b7b0ebff605264ee0493fcf3038c024fa80c003fc7283a13dab762",
        CONTROL_CASE: "7b9ad85fb7847e3beb0517a7fbdf127a2cdd7174dbae65a18062cf6b61bdbd7f",
    }
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.interface_lint]


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unanchored_named_signal_fixture_sources_match_reviewed_hashes() -> None:
    fixture_root = (
        Path(__file__).resolve().parent
        / "fixtures/design_lint/connector-footprint-named-signal-unanchored-divergence-native"
    )
    assert {
        FAULT_CASE: hashlib.sha256((fixture_root / "fault.kicad_sch").read_bytes()).hexdigest(),
        CONTROL_CASE: hashlib.sha256((fixture_root / "control.kicad_sch").read_bytes()).hexdigest(),
    } == EXPECTED_SOURCE_HASHES


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unanchored_named_signal_sources_are_registered_for_native_capture() -> None:
    fixture_root = Path(__file__).resolve().parent / "fixtures/design_lint"
    sources = connector_return_fixture_sources(fixture_root)
    assert sources[FAULT_CASE] == (
        fixture_root
        / "connector-footprint-named-signal-unanchored-divergence-native/fault.kicad_sch"
    )
    assert sources[CONTROL_CASE] == (
        fixture_root
        / "connector-footprint-named-signal-unanchored-divergence-native/control.kicad_sch"
    )
    assert {case: CONNECTOR_RETURN_FIXTURE_SOURCE_HASHES[case] for case in FIXTURE_CASES} == (
        dict(EXPECTED_SOURCE_HASHES)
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
def test_native_unanchored_named_signal_fault_control_are_repeatable(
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
                reason="Synthetic native fixture explicitly opts into unanchored signal review.",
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

    log = HostedLog(root, f"native-named-signal-unanchored-{project}")
    context = prepare_connector_return_fixture_context(
        root,
        project=project,
        image=config.image,
        log=log,
        case_names=FIXTURE_CASES,
        stage_prefix="named-signal-unanchored-fixture",
        rule_overrides_by_case={FAULT_CASE: (RULE_ID,)},
    )
    events = tuple(json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines())
    native_events = tuple(
        item
        for item in events
        if item.get("stage") == "named-signal-unanchored-fixture/native-export"
    )
    assert tuple(item["status"] for item in native_events) == ("START", "PASS")
    assert native_events[-1]["kicad_version"] == version
    assert context.source_hashes == EXPECTED_SOURCE_HASHES
    assert_native_fixture_mounts(root, native_events[-1]["command_receipt"])

    fault = context.reports[FAULT_CASE, "first"]
    findings = tuple(item for item in fault.findings if item.rule_id == RULE_ID)
    assert fault.status == "REVIEW", {
        "findings": tuple(
            (item.rule_id, item.disposition, item.subject) for item in fault.findings
        ),
        "symbols": context.observed_contracts[FAULT_CASE, "first"].component_symbols,
        "pin_numbers": context.observed_contracts[FAULT_CASE, "first"].component_pin_numbers,
        "pin_functions": context.observed_contracts[FAULT_CASE, "first"].pin_functions,
        "pin_types": context.observed_contracts[FAULT_CASE, "first"].pin_electrical_types,
        "coverage": None
        if fault.connector_peer_pin_coverage is None
        else fault.connector_peer_pin_coverage.footprint_alias_coverage.model_dump(),
    }
    assert len(findings) == 2
    assert {item.evidence["assignments"] for item in findings} == {
        ("J1.1=CHANNEL_ALPHA_LEFT", "J2.1=CHANNEL_ALPHA_RIGHT"),
        ("J1.2=CHANNEL_BETA_LEFT", "J2.2=CHANNEL_BETA_RIGHT"),
    }
    coverage = fault.connector_peer_pin_coverage
    assert coverage is not None
    alias = coverage.footprint_alias_coverage
    assert alias.common_anchor_group_count == 0
    assert alias.unanchored_named_signal_divergence_pin_group_count == 2
    assert alias.unanchored_named_signal_divergence_finding_count == 2

    control = context.reports[CONTROL_CASE, "first"]
    assert control.status == "PASS"
    assert not control.findings
    for case in FIXTURE_CASES:
        assert (
            context.normalized_netlist_hashes[case, "first"]
            == context.normalized_netlist_hashes[case, "repeat"]
        )
