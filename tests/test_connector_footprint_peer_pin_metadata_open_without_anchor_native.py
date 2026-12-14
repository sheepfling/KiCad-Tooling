"""Pinned native exports for anchorless exact-part connector metadata review."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_connector_peer_metadata_open_without_anchor_fixture_sources import (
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

RULE_ID = "connector.footprint_peer_pin_metadata_open_part_id_without_anchor"
FAULT_CASE = "peer-pin-metadata-open-without-anchor-fault"
CONTROL_CASE = "peer-pin-metadata-open-without-anchor-control"
FIXTURE_CASES = (FAULT_CASE, CONTROL_CASE)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_native_fixture_sources_are_registered_and_digest_pinned() -> None:
    from hashlib import sha256

    fixture_root = Path(__file__).resolve().parent / "fixtures/design_lint"
    sources = {
        FAULT_CASE: fixture_root
        / "connector-peer-pin-metadata-open-without-anchor-native/fault.kicad_sch",
        CONTROL_CASE: fixture_root
        / "connector-peer-pin-metadata-open-without-anchor-native/control.kicad_sch",
    }
    assert {case: sha256(path.read_bytes()).hexdigest() for case, path in sources.items()} == dict(
        SOURCE_HASHES
    )


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="digest-pinned native connector fixtures run in package acceptance",
)
@pytest.mark.parametrize(
    ("project", "version"), (("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5"))
)
def test_native_unanchored_open_part_id_fault_control_are_repeatable(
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

    log = HostedLog(root, f"native-peer-pin-metadata-open-without-anchor-{project}")
    context = prepare_connector_return_fixture_context(
        root,
        project=project,
        image=config.image,
        log=log,
        case_names=FIXTURE_CASES,
        stage_prefix="peer-pin-metadata-open-without-anchor-fixture",
        rule_overrides_by_case={case: (RULE_ID,) for case in FIXTURE_CASES},
    )
    events = tuple(json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines())
    native_events = tuple(
        item
        for item in events
        if item.get("stage") == "peer-pin-metadata-open-without-anchor-fixture/native-export"
    )
    assert tuple(item["status"] for item in native_events) == ("START", "PASS")
    assert native_events[-1]["kicad_version"] == version
    assert context.source_hashes == dict(SOURCE_HASHES)
    assert_native_fixture_mounts(root, native_events[-1]["command_receipt"])

    fault = context.reports[FAULT_CASE, "first"]
    observed = context.observed_contracts[FAULT_CASE, "first"]
    assert observed.components["J1"].part_id == observed.components["J2"].part_id
    assert observed.nets["SYNTHETIC_NET_1"] == ("J1.1",)
    assert observed.nets["SYNTHETIC_NET_1B"] == ("J2.1",)
    assert observed.pin_functions["J1.2"] == "VCC"
    assert observed.pin_functions["J2.2"] == "Pin_2"
    (finding,) = tuple(item for item in fault.findings if item.rule_id == RULE_ID)
    assert fault.status == "REVIEW"
    assert finding.mode == "review"
    assert finding.evidence["common_anchor_pin_numbers"] == ()
    assert finding.evidence["open_references"] == ("J2",)
    assert not tuple(
        item
        for item in fault.findings
        if item.rule_id == "connector.footprint_peer_pin_metadata_open_part_id"
    )

    control = context.reports[CONTROL_CASE, "first"]
    assert not tuple(item for item in control.findings if item.rule_id == RULE_ID)
    for case in FIXTURE_CASES:
        assert (
            context.normalized_netlist_hashes[case, "first"]
            == context.normalized_netlist_hashes[case, "repeat"]
        )
