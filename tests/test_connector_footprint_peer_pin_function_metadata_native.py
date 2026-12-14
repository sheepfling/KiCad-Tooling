"""Exact-version native evidence for peer pin-function metadata review."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_connector_peer_pin_function_fixture_sources import (
    CONNECTOR_PEER_PIN_FUNCTION_FIXTURE_SOURCE_HASHES,
)
from kicad_tooling.ci_hosted_connector_return_context import (
    prepare_connector_return_fixture_context,
)
from kicad_tooling.ci_hosted_support import HostedLog
from kicad_tooling.hwrepo.electrical import selected_config
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.native_fixture_support import assert_native_fixture_mounts
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)

RULE_ID = "connector.footprint_peer_pin_function_metadata_incomplete"
FAULT_CASE = "peer-function-metadata-fault"
CONTROL_CASE = "peer-function-metadata-control"
FIXTURE_CASES = (FAULT_CASE, CONTROL_CASE)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="digest-pinned native connector fixtures run in package acceptance",
)
@pytest.mark.parametrize(
    ("project", "version"),
    (("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5")),
)
def test_native_peer_function_metadata_fault_control_are_repeatable(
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

    log = HostedLog(root, f"native-peer-function-metadata-{project}")
    context = prepare_connector_return_fixture_context(
        root,
        project=project,
        image=config.image,
        log=log,
        case_names=FIXTURE_CASES,
        stage_prefix="peer-function-metadata-fixture",
        rule_overrides_by_case={FAULT_CASE: (RULE_ID,)},
    )
    events = tuple(json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines())
    native_events = tuple(
        item
        for item in events
        if item.get("stage") == "peer-function-metadata-fixture/native-export"
    )
    assert tuple(item["status"] for item in native_events) == ("START", "PASS")
    assert native_events[-1]["kicad_version"] == version
    assert context.source_hashes == dict(CONNECTOR_PEER_PIN_FUNCTION_FIXTURE_SOURCE_HASHES)
    assert_native_fixture_mounts(root, native_events[-1]["command_receipt"])

    fault = context.reports[FAULT_CASE, "first"]
    observed = context.observed_contracts[FAULT_CASE, "first"]
    assert observed.components["J1"].part_id == observed.components["J2"].part_id
    assert observed.components["J1"].part_id == "SYNTHETIC-PEER-001"
    assert observed.pin_functions["J1.2"] == "Pin_2"
    assert observed.pin_functions["J2.2"] == "UART_RX"
    assert observed.pin_electrical_types["J1.2"] == "passive"
    assert observed.pin_electrical_types["J2.2"] == "passive"
    assert observed.nets["SYNTHETIC_NET_2"] == ("J1.2", "J2.2")
    (finding,) = tuple(item for item in fault.findings if item.rule_id == RULE_ID)
    assert fault.status == "REVIEW"
    assert finding.disposition == "OPEN"
    assert finding.mode == "review"
    assert finding.evidence["peer_pin_functions"] == ("J1.2=Pin_2", "J2.2=UART_RX")

    control = context.reports[CONTROL_CASE, "first"]
    assert control.status == "PASS"
    assert not tuple(item for item in control.findings if item.rule_id == RULE_ID)
    for case in FIXTURE_CASES:
        assert (
            context.normalized_netlist_hashes[case, "first"]
            == context.normalized_netlist_hashes[case, "repeat"]
        )
