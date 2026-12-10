"""Exact-version native acceptance for all-open connector peers with missing roles."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from types import MappingProxyType

import pytest

from kicad_tooling.ci_hosted_connector_return_context import (
    ConnectorReturnFixtureContext,
    prepare_connector_return_fixture_context,
)
from kicad_tooling.ci_hosted_connector_return_fixture_sources import (
    CONNECTOR_RETURN_FIXTURE_SOURCE_HASHES,
    connector_return_fixture_sources,
)
from kicad_tooling.ci_hosted_support import HostedLog
from kicad_tooling.hwrepo.electrical import selected_config
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.connector_footprint_peer_support import lint_report
from tests.design_lint_fixtures.connector_peer_missing_metadata_open import (
    missing_metadata_open_peer_netlist,
)
from tests.hosted_connector_return_expected_stages import EXPECTED_CONNECTOR_RETURN_STAGES
from tests.native_fixture_support import assert_native_fixture_mounts
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.interface_lint]

RULE_ID = "connector.footprint_peer_pin_missing_metadata_all_open"
FAULT_CASE = "footprint-alias-peer-missing-metadata-all-open-fault"
CONTROL_CASE = "footprint-alias-peer-missing-metadata-all-open-control"
FIXTURE_CASES = (FAULT_CASE, CONTROL_CASE)
FIXTURE_PATHS = MappingProxyType(
    {
        FAULT_CASE: (
            "connector-footprint-peer-missing-metadata-all-open-native",
            "fault.kicad_sch",
        ),
        CONTROL_CASE: (
            "connector-footprint-peer-missing-metadata-all-open-native",
            "control.kicad_sch",
        ),
    }
)
EXPECTED_SOURCE_HASHES = MappingProxyType(
    {
        FAULT_CASE: "3708760c08331871b2f63e66c8a4ba41b00156fea9076d4dccd25adf9a20b696",
        CONTROL_CASE: "92e142612cefc40094cdc359811874a97cce0ca8d208575b3a7df9d82aa51f55",
    }
)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_all_open_metadata_fixture_sources_match_reviewed_hashes() -> None:
    fixture_root = Path(__file__).resolve().parent / "fixtures/design_lint"
    actual = {
        case: hashlib.sha256((fixture_root / folder / filename).read_bytes()).hexdigest()
        for case, (folder, filename) in FIXTURE_PATHS.items()
    }

    assert actual == EXPECTED_SOURCE_HASHES


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_all_open_metadata_fixtures_are_registered_for_hosted_capture() -> None:
    fixture_root = Path(__file__).resolve().parent / "fixtures/design_lint"
    sources = connector_return_fixture_sources(fixture_root)
    for case, (folder, filename) in FIXTURE_PATHS.items():
        assert sources[case] == fixture_root / folder / filename
        assert CONNECTOR_RETURN_FIXTURE_SOURCE_HASHES[case] == EXPECTED_SOURCE_HASHES[case]
        assert f"connector-return-fixture/{case}" in EXPECTED_CONNECTOR_RETURN_STAGES


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_all_open_metadata_native_validator_checks_anchor_fault_and_control() -> None:
    fault = missing_metadata_open_peer_netlist(
        target_assignments=(None, None),
        anchor_assignments=("ANCHOR_A", "ANCHOR_B"),
        same_symbol_identity=True,
    )
    control = missing_metadata_open_peer_netlist(
        target_assignments=(None, None),
        anchor_assignments=("ANCHOR_A", "ANCHOR_B"),
        missing_fields=(),
        same_symbol_identity=True,
    )
    fault_report = lint_report(fault)
    control_report = lint_report(control)

    findings = tuple(item for item in fault_report.findings if item.rule_id == RULE_ID)

    assert len(findings) == 1
    assert findings[0].evidence["assignments"] == (
        "J1.1=<unassigned>",
        "J2.1=<unassigned>",
    )
    assert findings[0].evidence["common_anchor_pin_numbers"] == ()
    assert not any(item.rule_id == RULE_ID for item in control_report.findings)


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
def test_native_all_open_missing_metadata_fault_and_control_are_repeatable(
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

    log = HostedLog(root, f"native-peer-missing-metadata-all-open-{project}")
    context: ConnectorReturnFixtureContext = prepare_connector_return_fixture_context(
        root,
        project=project,
        image=config.image,
        log=log,
        case_names=FIXTURE_CASES,
        stage_prefix="peer-missing-metadata-all-open-fixture",
    )
    events = tuple(json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines())
    native_events = tuple(
        item
        for item in events
        if item.get("stage") == "peer-missing-metadata-all-open-fixture/native-export"
    )
    assert tuple(item["status"] for item in native_events) == ("START", "PASS")
    assert native_events[-1]["kicad_version"] == version
    assert context.source_hashes == EXPECTED_SOURCE_HASHES
    assert_native_fixture_mounts(root, native_events[-1]["command_receipt"])

    fault = context.reports[FAULT_CASE, "first"]
    control = context.reports[CONTROL_CASE, "first"]
    observed = context.observed_contracts[FAULT_CASE, "first"]
    nets = {net: set(pins) for net, pins in observed.nets.items()}
    findings = tuple(item for item in fault.findings if item.rule_id == RULE_ID)

    assert len(findings) == 1
    assert fault.status == "REVIEW"
    assert observed.component_pin_numbers["J1"] == ("1", "2")
    assert observed.component_pin_numbers["J2"] == ("1", "2")
    assert observed.component_symbols["J1"] != observed.component_symbols["J2"]
    assert (
        observed.components["J1"].part_id
        == observed.components["J2"].part_id
        == ("SYNTHETIC-PEER-42")
    )
    assert nets.get("ANCHOR_A") == {"J1.2"}
    assert nets.get("ANCHOR_B") == {"J2.2"}
    assert findings[0].evidence["missing_metadata"] == (
        "J1.1: pin_function",
        "J2.1: pin_function",
    )
    assert findings[0].evidence["assignments"] == (
        "J1.1=<unassigned>",
        "J2.1=<unassigned>",
    )
    assert findings[0].evidence["common_anchor_pin_numbers"] == ()
    assert findings[0].evidence["part_id"] == ("SYNTHETIC-PEER-42",)
    assert not any(item.rule_id == RULE_ID for item in control.findings)
    for case in FIXTURE_CASES:
        assert (
            context.normalized_netlist_hashes[case, "first"]
            == context.normalized_netlist_hashes[case, "repeat"]
        )
