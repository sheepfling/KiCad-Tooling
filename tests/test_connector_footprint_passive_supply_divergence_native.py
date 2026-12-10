"""Exact-version native acceptance for passive supply connector divergence."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_connector_return_context import (
    prepare_connector_return_fixture_context,
)
from kicad_tooling.ci_hosted_connector_return_passive_supply_divergence import (
    CONTROL_CASE,
    FAULT_CASE,
    FIXTURE_SOURCE_HASHES,
    RULE_ID,
    passive_supply_divergence_fixture_sources,
    verify_footprint_alias_passive_supply_divergence,
)
from kicad_tooling.ci_hosted_support import HostedLog
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintRuleOverride
from tests.native_fixture_support import assert_native_fixture_mounts
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_passive_supply_fixture_sources_match_reviewed_hashes() -> None:
    fixture_root = Path(__file__).resolve().parent / "fixtures/design_lint"
    sources = passive_supply_divergence_fixture_sources(fixture_root)
    expected = {
        FAULT_CASE: fixture_root
        / "connector-footprint-passive-supply-divergence-native/fault.kicad_sch",
        CONTROL_CASE: fixture_root
        / "connector-footprint-passive-supply-divergence-native/control.kicad_sch",
    }
    assert sources == expected
    assert {
        case: hashlib.sha256(path.read_bytes()).hexdigest() for case, path in expected.items()
    } == FIXTURE_SOURCE_HASHES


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
def test_native_passive_supply_divergence_fault_and_control_repeat(
    tmp_path: Path,
    project: str,
    version: str,
) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Synthetic native fixture enables the supply peer review.",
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
    log = HostedLog(root, f"native-passive-supply-divergence-{project}")
    fixture_root = Path(__file__).resolve().parent / "fixtures/design_lint"
    fixture_sources = passive_supply_divergence_fixture_sources(fixture_root)
    context = prepare_connector_return_fixture_context(
        root,
        project=project,
        image=image,
        log=log,
        case_names=(FAULT_CASE, CONTROL_CASE),
        stage_prefix="passive-supply-divergence-fixture",
        rule_overrides_by_case={FAULT_CASE: (RULE_ID,)},
        fixture_sources_by_case=fixture_sources,
        expected_source_hashes_by_case=FIXTURE_SOURCE_HASHES,
    )
    native_events = tuple(
        json.loads(line)
        for line in log.events.read_text(encoding="utf-8").splitlines()
        if json.loads(line).get("stage") == "passive-supply-divergence-fixture/native-export"
    )
    assert tuple(item["status"] for item in native_events) == ("START", "PASS")
    assert native_events[-1]["kicad_version"] == version
    assert context.source_hashes == FIXTURE_SOURCE_HASHES
    assert_native_fixture_mounts(root, native_events[-1]["command_receipt"])
    assert all(
        context.normalized_netlist_hashes[case, "first"]
        == context.normalized_netlist_hashes[case, "repeat"]
        for case in (FAULT_CASE, CONTROL_CASE)
    )

    receipts = verify_footprint_alias_passive_supply_divergence(context)
    assert tuple(receipts) == (FAULT_CASE,)
    assert (
        json.loads(receipts[FAULT_CASE])["netlist_sha256"]
        == context.netlist_hashes[FAULT_CASE, "first"]
    )
