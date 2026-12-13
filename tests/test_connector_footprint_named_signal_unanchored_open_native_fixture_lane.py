"""Exact-version native acceptance for unanchored named signal opens."""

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
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.electrical import selected_config
from kicad_tooling.hwrepo.models import (
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
    DesignLintPolicy,
    ProjectManifest,
)
from tests.native_fixture_support import assert_native_fixture_mounts
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)

RULE_ID = "connector.footprint_named_signal_open_outlier_unanchored"
FAULT_CASE = "footprint-alias-named-signal-unanchored-open-fault"
CONTROL_CASE = "footprint-alias-named-signal-unanchored-open-control"
FIXTURE_CASES = (FAULT_CASE, CONTROL_CASE)
EXPECTED_SOURCE_HASHES = MappingProxyType(
    {
        FAULT_CASE: "d7d47a34e0ac43b0eee033b7e58e6e4ea07270a2b0aaec2e383fb27082f6d27d",
        CONTROL_CASE: "d9dfc57cf9047ea185d145c7e019f69d424843ea5b382c42feeffbe7f1667d26",
    }
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.interface_lint]


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unanchored_named_signal_fixture_sources_match_reviewed_hashes() -> None:
    fixture_root = (
        Path(__file__).resolve().parent
        / "fixtures/design_lint/connector-footprint-named-signal-unanchored-open-native"
    )
    assert {
        FAULT_CASE: hashlib.sha256((fixture_root / "fault.kicad_sch").read_bytes()).hexdigest(),
        CONTROL_CASE: hashlib.sha256((fixture_root / "control.kicad_sch").read_bytes()).hexdigest(),
    } == EXPECTED_SOURCE_HASHES


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unanchored_named_signal_sources_are_registered_for_native_capture() -> None:
    fixture_root = Path(__file__).resolve().parent / "fixtures/design_lint"
    sources = connector_return_fixture_sources(fixture_root)
    expected_directory = fixture_root / "connector-footprint-named-signal-unanchored-open-native"
    assert sources[FAULT_CASE] == expected_directory / "fault.kicad_sch"
    assert sources[CONTROL_CASE] == expected_directory / "control.kicad_sch"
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
def test_native_unanchored_named_signal_open_fault_control_repeatably(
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
    manifest_path = root / "projects" / project / "project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "connector_inventory_review": ConnectorInventoryReview(
                    basis="Synthetic native fixture declares both connector symbols reviewed."
                ),
                "connector_reviews": tuple(
                    ConnectorInterfaceReview(
                        reference=reference,
                        disposition="not_applicable",
                        basis="Synthetic fixture symbols are not board interfaces.",
                    )
                    for reference in ("J1", "J2")
                ),
            }
        ),
    )
    log = HostedLog(root, f"native-named-signal-unanchored-open-{project}")
    context = prepare_connector_return_fixture_context(
        root,
        project=project,
        image=config.image,
        log=log,
        case_names=FIXTURE_CASES,
        stage_prefix="named-signal-unanchored-open-fixture",
        rule_overrides_by_case={FAULT_CASE: (RULE_ID,)},
    )
    events = tuple(json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines())
    native_events = tuple(
        item
        for item in events
        if item.get("stage") == "named-signal-unanchored-open-fixture/native-export"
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
    assert findings[0].evidence["assignments"] == ("J1.1=UART_TX_A", "J2.1=<unassigned>")
    assert findings[0].evidence["common_anchor_pin_numbers"] == ()
    assert observed.pin_functions["J1.1"] == "UART_TX"
    assert observed.pin_electrical_types["J1.1"] == "output"
    coverage = fault.connector_peer_pin_coverage
    assert coverage is not None
    assert coverage.footprint_alias_coverage.common_anchor_group_count == 0
    assert coverage.footprint_alias_coverage.unanchored_named_signal_open_finding_count == 1

    control = context.reports[CONTROL_CASE, "first"]
    assert control.status == "PASS", tuple(
        (item.rule_id, item.disposition, item.subject) for item in control.findings
    )
    assert not any(item.rule_id == RULE_ID for item in control.findings)
    for case in FIXTURE_CASES:
        assert (
            context.normalized_netlist_hashes[case, "first"]
            == context.normalized_netlist_hashes[case, "repeat"]
        )
