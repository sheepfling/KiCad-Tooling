"""Exact KiCad exports for distinct mapped signal names sharing one net."""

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
from tests.design_lint_fixtures.connector_mapped_signal_sharing import (
    signal_sharing_coverage,
    signal_sharing_report,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
]

RULE_ID = "connector.mapped_signals_share_net"
SHIELD_SIGNAL_RULE_ID = "connector.mapped_shield_signal_share_net"
SIGNAL_RETURN_RULE_ID = "connector.mapped_signal_return_share_net"
SIGNAL_SUPPLY_RULE_ID = "connector.mapped_signal_supply_share_net"
FIXTURE_CASE = "mapped-distinct-signals-share-net"
EXPECTED_SOURCE_SHA256 = "3716e8019bc5d5572d8a4f2e9112e01aecd69a8c035354c37e92aa481a0595ba"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.design_lint_rule(rule_id=SHIELD_SIGNAL_RULE_ID)
@pytest.mark.design_lint_rule(rule_id=SIGNAL_RETURN_RULE_ID)
@pytest.mark.design_lint_rule(rule_id=SIGNAL_SUPPLY_RULE_ID)
@pytest.mark.design_lint_rule(rule_id="connector.mapped_supply_return_share_net")
@pytest.mark.design_lint_rule(rule_id="connector.mapped_shield_supply_share_net")
@pytest.mark.design_lint_rule(rule_id="connector.mapped_shield_return_share_net")
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="exact-version native connector fixtures run in package acceptance",
)
@pytest.mark.parametrize(
    ("project", "version"), (("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5"))
)
def test_native_shared_net_is_reviewed_only_for_distinct_mapped_signals(
    tmp_path: Path,
    project: str,
    version: str,
) -> None:
    from kicad_tooling.ci_hosted_connector_return_context import (
        prepare_connector_return_fixture_context,
    )
    from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
    from tests.native_fixture_support import assert_native_fixture_mounts
    from tests.synthetic_design_lint_project import (
        PINNED_NATIVE_KICAD_IMAGES,
        synthetic_design_lint_project,
    )

    fixture_root = Path(__file__).resolve().parent / "fixtures/design_lint"
    source = connector_return_fixture_sources(fixture_root)[FIXTURE_CASE]
    assert source == fixture_root / "mapped-distinct-signals-shared-net/shared-net.kicad_sch"
    assert hashlib.sha256(source.read_bytes()).hexdigest() == EXPECTED_SOURCE_SHA256
    assert CONNECTOR_RETURN_FIXTURE_SOURCE_HASHES[FIXTURE_CASE] == EXPECTED_SOURCE_SHA256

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

    log = HostedLog(root, f"native-mapped-signal-sharing-{project}")
    context = prepare_connector_return_fixture_context(
        root,
        project=project,
        image=config.image,
        log=log,
        case_names=(FIXTURE_CASE,),
        stage_prefix="mapped-signal-sharing-native",
    )
    events = tuple(json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines())
    native_events = tuple(
        item for item in events if item.get("stage") == "mapped-signal-sharing-native/native-export"
    )
    assert tuple(item["status"] for item in native_events) == ("START", "PASS")
    assert native_events[-1]["kicad_version"] == version
    assert context.source_hashes == {FIXTURE_CASE: EXPECTED_SOURCE_SHA256}
    assert_native_fixture_mounts(root, native_events[-1]["command_receipt"])

    observed = context.observed_contracts[FIXTURE_CASE, "first"]
    assert observed.pin_functions["J1.1"] == "1"
    assert observed.pin_functions["J1.2"] == "2"
    assert observed.nets["SHARED_SIGNAL_NET"] == ("J1.1", "J1.2")
    assert (
        context.normalized_netlist_hashes[FIXTURE_CASE, "first"]
        == context.normalized_netlist_hashes[FIXTURE_CASE, "repeat"]
    )

    fault, fault_coverage = signal_sharing_report(
        observed,
        coverage=signal_sharing_coverage(observed, signal_names=("CONTROL_A", "CONTROL_B")),
    )
    control, control_coverage = signal_sharing_report(
        observed,
        coverage=signal_sharing_coverage(
            observed, signal_names=("SHARED_SIGNAL_NET", "SHARED_SIGNAL_NET")
        ),
    )
    fault_findings = tuple(item for item in fault.findings if item.rule_id == RULE_ID)
    control_findings = tuple(item for item in control.findings if item.rule_id == RULE_ID)

    assert fault_coverage.status == control_coverage.status == "COMPLETE"
    assert len(fault_findings) == 1
    assert fault_findings[0].evidence["component_pin"] == ("J1.1", "J1.2")
    assert fault_findings[0].evidence["interface_signal"] == ("CONTROL_A", "CONTROL_B")
    assert not control_findings

    shield_fault, shield_coverage = signal_sharing_report(
        observed,
        coverage=signal_sharing_coverage(
            observed,
            signal_names=("CABLE_SHIELD", "USB_DATA"),
            roles=("shield", "signal"),
        ),
    )
    shield_control, _shield_control_coverage = signal_sharing_report(
        observed,
        coverage=signal_sharing_coverage(
            observed,
            signal_names=("SIGNAL_RETURN", "USB_DATA"),
            roles=("return", "signal"),
        ),
    )
    shield_findings = tuple(
        item for item in shield_fault.findings if item.rule_id == SHIELD_SIGNAL_RULE_ID
    )
    assert shield_coverage.status == "COMPLETE"
    assert len(shield_findings) == 1
    assert shield_findings[0].evidence["assigned_net"] == ("SHARED_SIGNAL_NET",)
    assert not any(item.rule_id == SHIELD_SIGNAL_RULE_ID for item in shield_control.findings)

    return_fault, return_coverage = signal_sharing_report(
        observed,
        coverage=signal_sharing_coverage(
            observed,
            signal_names=("SIGNAL_RETURN", "UART_RX"),
            roles=("return", "signal"),
        ),
    )
    return_control, return_control_coverage = signal_sharing_report(
        observed,
        coverage=signal_sharing_coverage(
            observed,
            signal_names=("CABLE_SHIELD", "UART_RX"),
            roles=("shield", "signal"),
        ),
    )
    return_findings = tuple(
        item for item in return_fault.findings if item.rule_id == SIGNAL_RETURN_RULE_ID
    )
    assert return_coverage.status == return_control_coverage.status == "COMPLETE"
    assert len(return_findings) == 1
    assert return_findings[0].evidence["assigned_net"] == ("SHARED_SIGNAL_NET",)
    assert not any(item.rule_id == SIGNAL_RETURN_RULE_ID for item in return_control.findings)

    power_fault, power_coverage = signal_sharing_report(
        observed,
        coverage=signal_sharing_coverage(
            observed, signal_names=("SUPPLY", "RETURN"), roles=("supply", "return")
        ),
    )
    assert power_coverage.status == "COMPLETE"
    power_findings = tuple(
        item
        for item in power_fault.findings
        if item.rule_id == "connector.mapped_supply_return_share_net"
    )
    assert len(power_findings) == 1
    assert power_findings[0].evidence["assigned_net"] == ("SHARED_SIGNAL_NET",)
    assert not any(
        item.rule_id == "connector.mapped_supply_return_share_net" for item in control.findings
    )

    supply_fault, supply_coverage = signal_sharing_report(
        observed,
        coverage=signal_sharing_coverage(
            observed, signal_names=("SUPPLY", "UART_RX"), roles=("supply", "signal")
        ),
    )
    assert supply_coverage.status == "COMPLETE"
    assert any(item.rule_id == SIGNAL_SUPPLY_RULE_ID for item in supply_fault.findings)
    assert not any(item.rule_id == SIGNAL_SUPPLY_RULE_ID for item in return_control.findings)

    shield_supply_coverage = signal_sharing_coverage(
        observed, signal_names=("SUPPLY", "CABLE_SHIELD"), roles=("supply", "shield")
    )
    shield_supply, _ = signal_sharing_report(observed, coverage=shield_supply_coverage)
    (shield_supply_finding,) = tuple(
        item
        for item in shield_supply.findings
        if item.rule_id == "connector.mapped_shield_supply_share_net"
    )
    assert shield_supply_finding.evidence["supply_component_pin"] == ("J1.1",)
    assert shield_supply_finding.evidence["shield_component_pin"] == ("J1.2",)
    shield_control_coverage = signal_sharing_coverage(
        observed, signal_names=("SUPPLY", "CABLE_SHIELD"), roles=("supply", "signal")
    )
    shield_control, _ = signal_sharing_report(observed, coverage=shield_control_coverage)
    assert all(
        item.rule_id != "connector.mapped_shield_supply_share_net"
        for item in shield_control.findings
    )

    shield_return, _ = signal_sharing_report(
        observed,
        coverage=signal_sharing_coverage(
            observed, signal_names=("CABLE_SHIELD", "RETURN"), roles=("shield", "return")
        ),
    )
    (finding,) = tuple(
        item
        for item in shield_return.findings
        if item.rule_id == "connector.mapped_shield_return_share_net"
    )
    assert finding.evidence["shield_component_pin"] == ("J1.1",)
    assert finding.evidence["return_component_pin"] == ("J1.2",)
    assert all(
        item.rule_id != "connector.mapped_shield_return_share_net"
        for item in shield_control.findings
    )
