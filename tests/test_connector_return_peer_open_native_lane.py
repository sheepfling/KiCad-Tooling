"""Native regressions for open returns among similar connector peers."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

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

RULE_ID = "connector.repeated_pin_function"
FAULT_CASE = "footprint-alias-named-return-three-peer-open-fault"
CONTROL_CASE = "footprint-alias-named-return-three-peer-control"
CASES = (FAULT_CASE, CONTROL_CASE)
EXPECTED_SOURCE_HASHES = {
    FAULT_CASE: "87dee401fec65dc3d2a531346590743b8fdf24cfc3aea34c7ed2874da29d7df8",
    CONTROL_CASE: "5115a6e1a0d4d50e162dbd67fff989918a893c7763f48a83866f346c8b74a7cf",
}

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
]


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_three_peer_open_return_sources_match_reviewed_hashes() -> None:
    fixture_root = Path(__file__).resolve().parent / "fixtures/design_lint"
    sources = connector_return_fixture_sources(fixture_root)
    assert {case: hashlib.sha256(sources[case].read_bytes()).hexdigest() for case in CASES} == (
        EXPECTED_SOURCE_HASHES
    )
    assert {case: CONNECTOR_RETURN_FIXTURE_SOURCE_HASHES[case] for case in CASES} == (
        EXPECTED_SOURCE_HASHES
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.native_kicad
@pytest.mark.slow
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="digest-pinned connector fixture tests run in package acceptance",
)
@pytest.mark.parametrize(
    ("project", "version"),
    (("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5")),
)
def test_native_three_peer_open_return_fault_and_control_repeatable(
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

    log = HostedLog(root, f"native-three-peer-open-return-{project}")
    context = prepare_connector_return_fixture_context(
        root,
        project=project,
        image=config.image,
        log=log,
        case_names=CASES,
        stage_prefix="three-peer-open-return-fixture",
    )
    events = tuple(json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines())
    native_export = tuple(
        item
        for item in events
        if item.get("stage") == "three-peer-open-return-fixture/native-export"
    )
    assert tuple(item["status"] for item in native_export) == ("START", "PASS")
    assert native_export[-1]["kicad_version"] == version
    assert context.source_hashes == EXPECTED_SOURCE_HASHES
    assert_native_fixture_mounts(root, native_export[-1]["command_receipt"])

    fault = context.reports[FAULT_CASE, "first"]
    fault_netlist = context.observed_contracts[FAULT_CASE, "first"]
    fault_findings = tuple(item for item in fault.findings if item.rule_id == RULE_ID)
    assert fault.status == "REVIEW"
    assert tuple((item.subject, dict(item.evidence)) for item in fault_findings) == (
        (
            "multiple connector symbols: ground/return",
            {"J1.1": ("GND",), "J2.1": ("GND",), "J3.1": ()},
        ),
    )
    assert fault_netlist.pin_functions["J3.1"] == "GND"
    assert fault_netlist.nets["GND"] == ("J1.1", "J2.1")
    assert "J3.1" not in {pin for pins in fault_netlist.nets.values() for pin in pins}

    control = context.reports[CONTROL_CASE, "first"]
    control_netlist = context.observed_contracts[CONTROL_CASE, "first"]
    assert control.status == "PASS"
    assert not control.findings
    assert control_netlist.nets["GND"] == ("J1.1", "J2.1", "J3.1")

    for case in CASES:
        assert (
            context.normalized_netlist_hashes[case, "first"]
            == context.normalized_netlist_hashes[case, "repeat"]
        )
