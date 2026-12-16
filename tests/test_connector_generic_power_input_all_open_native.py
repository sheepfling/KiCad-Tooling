"""Exact-version native exports for generic connector power-input review."""

from __future__ import annotations

import json
import os
from hashlib import sha256
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_connector_generic_power_input_all_open_fixture_sources import (
    SOURCE_HASHES,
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

RULE_ID = "connector.generic_peer_power_input_all_open"
UNCONNECTED_RULE_ID = "connector.unconnected_power_input"
FAULT_CASE = "generic-power-input-all-open-fault"
CONTROL_CASE = "generic-power-input-all-open-control"
FIXTURE_CASES = (FAULT_CASE, CONTROL_CASE)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_fixture_sources_are_registered_and_digest_pinned() -> None:
    fixture_root = Path(__file__).resolve().parent / "fixtures/design_lint"
    sources = {
        case: fixture_root / "connector-generic-power-input-all-open-native" / f"{name}.kicad_sch"
        for case, name in ((FAULT_CASE, "fault"), (CONTROL_CASE, "control"))
    }

    assert {case: sha256(path.read_bytes()).hexdigest() for case, path in sources.items()} == dict(
        SOURCE_HASHES
    )


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="digest-pinned native connector fixtures run in package acceptance",
)
@pytest.mark.parametrize(
    ("project", "version"),
    (("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5")),
)
@pytest.mark.design_lint_rule(rule_id=UNCONNECTED_RULE_ID)
def test_native_generic_power_input_fault_and_control_repeat(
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

    log = HostedLog(root, f"native-generic-power-input-all-open-{project}")
    context = prepare_connector_return_fixture_context(
        root,
        project=project,
        image=config.image,
        log=log,
        case_names=FIXTURE_CASES,
        stage_prefix="generic-power-input-all-open-fixture",
        rule_overrides_by_case={case: (RULE_ID,) for case in FIXTURE_CASES},
    )
    native_events = tuple(
        json.loads(line)
        for line in log.events.read_text(encoding="utf-8").splitlines()
        if json.loads(line).get("stage") == "generic-power-input-all-open-fixture/native-export"
    )
    assert tuple(event["status"] for event in native_events) == ("START", "PASS")
    assert native_events[-1]["kicad_version"] == version
    assert_native_fixture_mounts(root, native_events[-1]["command_receipt"])
    assert context.source_hashes == dict(SOURCE_HASHES)

    fault = context.reports[FAULT_CASE, "first"]
    observed = context.observed_contracts[FAULT_CASE, "first"]
    (finding,) = tuple(item for item in fault.findings if item.rule_id == RULE_ID)
    assert fault.status == "REVIEW"
    assert finding.mode == "review"
    assert finding.evidence["J1.1"] == ()
    assert finding.evidence["J2.1"] == ()
    assert finding.evidence["shared_anchor_contacts"] == ("J1.2 / J2.2 -> SIGNAL",)
    assert observed.pin_functions["J1.1"] == "Pin_1"
    assert observed.pin_electrical_types["J1.1"] == "power_in"

    generic_input_findings = tuple(
        item for item in fault.findings if item.rule_id == UNCONNECTED_RULE_ID
    )
    assert len(generic_input_findings) == 2
    assert {item.subject for item in generic_input_findings} == {
        "J1.1: generic native power-input pin is unassigned",
        "J2.1: generic native power-input pin is unassigned",
    }
    assert all(
        (item.mode, item.disposition) == ("review", "OPEN") for item in generic_input_findings
    )
    for finding in generic_input_findings:
        pin = finding.subject.split(":", maxsplit=1)[0]
        assert finding.evidence["pin_electrical_type"] == ("power_in",)
        assert finding.evidence[pin] == ()
    repeated_fault = context.reports[FAULT_CASE, "repeat"]
    assert tuple(
        (item.fingerprint, item.evidence)
        for item in repeated_fault.findings
        if item.rule_id == UNCONNECTED_RULE_ID
    ) == tuple((item.fingerprint, item.evidence) for item in generic_input_findings)

    control = context.reports[CONTROL_CASE, "first"]
    assert not tuple(item for item in control.findings if item.rule_id == RULE_ID)
    assert not tuple(item for item in control.findings if item.rule_id == UNCONNECTED_RULE_ID)
    repeated_control = context.reports[CONTROL_CASE, "repeat"]
    assert not tuple(
        item for item in repeated_control.findings if item.rule_id == UNCONNECTED_RULE_ID
    )
    for case in FIXTURE_CASES:
        assert (
            context.normalized_netlist_hashes[case, "first"]
            == context.normalized_netlist_hashes[case, "repeat"]
        )
