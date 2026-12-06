"""Exact-version native export tests for regulator required-passive maps."""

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
from tests.native_fixture_support import assert_native_fixture_mounts
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)
from tests.test_regulator_feedback import regulator_feedback_map
from tests.test_regulator_required_passives import RULE_ID, topology_map

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]

FIXTURES = MappingProxyType(
    {
        "control": "regulator-required-passive-native/control.kicad_sch",
        "alternate-control": "regulator-required-passive-native/alternate-control.kicad_sch",
        "missing-passive": "regulator-required-passive-native/missing-passive.kicad_sch",
        "wrong-net": "regulator-required-passive-native/wrong-net.kicad_sch",
    }
)
EXPECTED_SOURCE_HASHES = MappingProxyType(
    {
        "control": "10ac24d66c489a3258d3827d571cb2ab826ee76ef5a97070a1e9a87274854c7f",
        "alternate-control": "279638135bc6ea387892159b3c8e65b75d4f62932b323414753e3cd1cdeb018b",
        "missing-passive": "920b189071c13b2fcbf0dc31137d908c9bf38caadef495efea1ef2b0fd6e9a5b",
        "wrong-net": "0468d7a5b636346e0f56e656ece602cce87200f5a07daa7b3b5ebe93445466ea",
    }
)
EXPECTED_SUBJECTS = MappingProxyType(
    {
        "control": None,
        "alternate-control": None,
        "missing-passive": "U1: required passive topology differs",
        "wrong-net": "U1: required passive topology differs",
    }
)
COVERAGE_RULE_ID = "power.regulator_passive_topology_map_coverage_missing"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_native_regulator_passive_fixture_sources_are_pinned() -> None:
    fixture_root = Path(__file__).parent / "fixtures/design_lint"
    for case, relative in FIXTURES.items():
        assert (
            hashlib.sha256((fixture_root / relative).read_bytes()).hexdigest()
            == (EXPECTED_SOURCE_HASHES[case])
        )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.native_kicad
@pytest.mark.slow
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_REGULATOR_REQUIRED_PASSIVE_FIXTURES") != "1",
    reason="native regulator passive fixtures run in the digest-pinned acceptance lane",
)
@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
def test_native_regulator_passive_topology_faults_and_control_are_source_bound(
    tmp_path: Path,
    version: str,
) -> None:
    fixture_root = Path(__file__).parent / "fixtures/design_lint"
    for case, relative in FIXTURES.items():
        assert (
            hashlib.sha256((fixture_root / relative).read_bytes()).hexdigest()
            == (EXPECTED_SOURCE_HASHES[case])
        )
    policy = DesignLintPolicy(regulator_passive_topology_map=topology_map(include_alternative=True))
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    root, _ = synthetic_design_lint_project(
        tmp_path,
        policy,
        project_id="controller",
        kicad_version=version,
        image=image,
    )
    log = HostedLog(root, f"native-regulator-passive-{version}")
    reports = component_lint_fixture_lane(
        root,
        project="controller",
        image=image,
        log=log,
        fixture_prefix="regulator-required-passive-fixture",
        project_id_prefix="synthetic-regulator-required-passive",
        rule_id=RULE_ID,
        fixtures=FIXTURES,
        expected_subjects=EXPECTED_SUBJECTS,
        policy=policy,
    )
    events = tuple(json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines())
    native = next(
        event
        for event in events
        if event["stage"] == "regulator-required-passive-fixture/native-export"
        and event["status"] == "PASS"
    )
    assert native["status"] == "PASS"
    assert native["kicad_version"] == version
    assert native["image"] == image
    assert native["source_hashes"] == ",".join(
        f"{case}:{EXPECTED_SOURCE_HASHES[case]}" for case in FIXTURES
    )
    assert_native_fixture_mounts(root, native["command_receipt"])
    for case in ("control", "alternate-control"):
        assert not any(item.rule_id == RULE_ID for item in reports[case].findings)
    for case in ("missing-passive", "wrong-net"):
        finding = next(item for item in reports[case].findings if item.rule_id == RULE_ID)
        assert finding.mode == "review"
        assert reports[case].netlist_sha256


@pytest.mark.design_lint_rule(rule_id=COVERAGE_RULE_ID)
@pytest.mark.native_kicad
@pytest.mark.slow
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_REGULATOR_REQUIRED_PASSIVE_FIXTURES") != "1",
    reason="native regulator passive fixtures run in the digest-pinned acceptance lane",
)
@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
def test_native_regulator_passive_coverage_fault_and_control_are_source_bound(
    tmp_path: Path,
    version: str,
) -> None:
    fixture_root = Path(__file__).parent / "fixtures/design_lint"
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    cases = (
        (
            "fault",
            "missing-passive",
            "regulator-required-passive-native/missing-passive.kicad_sch",
            DesignLintPolicy(regulator_feedback_map=regulator_feedback_map()),
            "U1: regulator passive-map coverage is missing",
        ),
        (
            "control",
            "control",
            "regulator-required-passive-native/control.kicad_sch",
            DesignLintPolicy(
                regulator_feedback_map=regulator_feedback_map(),
                regulator_passive_topology_map=topology_map(),
            ),
            None,
        ),
    )
    for case_name, fixture_name, relative, policy, expected in cases:
        fixture = fixture_root / relative
        assert (
            hashlib.sha256(fixture.read_bytes()).hexdigest() == EXPECTED_SOURCE_HASHES[fixture_name]
        )
        root, _ = synthetic_design_lint_project(
            tmp_path / case_name,
            policy,
            project_id="controller",
            kicad_version=version,
            image=image,
        )
        log = HostedLog(root, f"native-regulator-passive-coverage-{case_name}-{version}")
        reports = component_lint_fixture_lane(
            root,
            project="controller",
            image=image,
            log=log,
            fixture_prefix=f"regulator-passive-map-coverage-{case_name}",
            project_id_prefix=f"synthetic-regulator-passive-coverage-{case_name}",
            rule_id=COVERAGE_RULE_ID,
            fixtures={fixture_name: relative},
            expected_subjects={fixture_name: expected},
            policy=policy,
        )
        native = next(
            event
            for event in (
                json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines()
            )
            if event["stage"] == f"regulator-passive-map-coverage-{case_name}/native-export"
            and event["status"] == "PASS"
        )
        assert native["kicad_version"] == version
        assert native["image"] == image
        assert native["source_hashes"] == f"{fixture_name}:{EXPECTED_SOURCE_HASHES[fixture_name]}"
        assert_native_fixture_mounts(root, native["command_receipt"])
        target_findings = [
            item.rule_id
            for item in reports[fixture_name].findings
            if item.rule_id == COVERAGE_RULE_ID
        ]
        assert bool(target_findings) is (expected is not None)
