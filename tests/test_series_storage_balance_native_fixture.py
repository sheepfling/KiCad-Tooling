"""Exact-version native exports for synthetic series-storage balancing cases."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from types import MappingProxyType

import pytest

from kicad_tooling.ci_hosted_component_lint import component_lint_fixture_lane
from kicad_tooling.ci_hosted_support import HostedLog
from kicad_tooling.hwrepo.design_lint_power_series_storage import RULE_ID
from kicad_tooling.hwrepo.electrical import selected_config
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintRuleOverride
from tests.native_fixture_support import assert_native_fixture_mounts, typed_component_fixture_cases
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]

FIXTURES = MappingProxyType(
    {
        "fault": "series-storage-balance-native/fault.kicad_sch",
        "passive-control": "series-storage-balance-native/control.kicad_sch",
    }
)
SOURCE_SHA256 = MappingProxyType(
    {
        "fault": "1bf729181f3b7129f53e5ff77bc7e06fb6e73e970c629cf997ce4f5876c852c3",
        "passive-control": "4b8ee45153ddf0b991ed65ba0617761e4fe5e39968a857d091cfad0596e1b376",
    }
)
EXPECTED_SUBJECTS = MappingProxyType(
    {
        "fault": "C1, C2: series high-capacitance balance review",
        "passive-control": None,
    }
)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_native_series_storage_fixture_sources_are_pinned() -> None:
    fixture_root = Path(__file__).parent / "fixtures/design_lint"
    for case, relative in FIXTURES.items():
        assert (
            hashlib.sha256((fixture_root / relative).read_bytes()).hexdigest()
            == SOURCE_SHA256[case]
        )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.native_kicad
@pytest.mark.slow
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_SERIES_STORAGE_BALANCE_FIXTURES") != "1",
    reason="native series-storage fixtures run in the digest-pinned acceptance lane",
)
@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
def test_native_series_storage_fault_and_passive_control_are_source_bound(
    tmp_path: Path,
    version: str,
) -> None:
    fixture_root = Path(__file__).parent / "fixtures/design_lint"
    for case, relative in FIXTURES.items():
        assert (
            hashlib.sha256((fixture_root / relative).read_bytes()).hexdigest()
            == SOURCE_SHA256[case]
        )
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Synthetic native fixture acceptance",
            ),
        )
    )
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    root, _ = synthetic_design_lint_project(
        tmp_path,
        policy,
        project_id="controller",
        kicad_version=version,
        image=image,
    )
    config = selected_config(root, "controller")
    assert config.kicad_version == version
    assert config.image == image
    log = HostedLog(root, f"native-series-storage-balance-{version}")
    reports = component_lint_fixture_lane(
        root,
        project="controller",
        image=image,
        log=log,
        fixture_prefix="native-series-storage-balance",
        project_id_prefix="synthetic-series-storage",
        rule_id=RULE_ID,
        cases=typed_component_fixture_cases(FIXTURES, EXPECTED_SUBJECTS),
        policy=policy,
    )
    events = tuple(json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines())
    native = next(
        event
        for event in events
        if event["stage"] == "native-series-storage-balance/native-export"
        and event["status"] == "PASS"
    )
    assert native["kicad_version"] == version
    assert native["image"] == image
    assert native["source_hashes"] == ",".join(f"{case}:{SOURCE_SHA256[case]}" for case in FIXTURES)
    assert_native_fixture_mounts(root, native["command_receipt"])
    assert not any(
        item.rule_id == RULE_ID
        for item in reports.fixture("passive-control").runs.first.lint_report.findings
    )
    finding = next(
        item
        for item in reports.fixture("fault").runs.first.lint_report.findings
        if item.rule_id == RULE_ID
    )
    assert finding.subject == EXPECTED_SUBJECTS["fault"]
    assert finding.mode == "review"
    assert reports.fixture("fault").runs.first.lint_report.netlist_sha256
