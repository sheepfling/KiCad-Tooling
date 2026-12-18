"""Source-pinned exact-version fixtures for named return connector contacts."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from types import MappingProxyType, SimpleNamespace
from typing import Any, cast

import pytest

from kicad_tooling.ci_hosted_connector_return_fixture_sources import (
    CONNECTOR_RETURN_FIXTURE_SOURCE_HASHES,
    connector_return_fixture_sources,
)
from kicad_tooling.ci_hosted_connector_return_named_return_open import (
    CONTROL_CASE,
    FAULT_CASE,
    RULE_ID,
    verify_footprint_alias_named_return_open,
)
from kicad_tooling.ci_hosted_support import HostedLog
from kicad_tooling.hwrepo.electrical import selected_config
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintRuleOverride
from tests.native_fixture_support import assert_native_fixture_mounts
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.interface_lint]

FIXTURE_CASES = (FAULT_CASE, CONTROL_CASE)
EXPECTED_SOURCE_HASHES = MappingProxyType(
    {
        FAULT_CASE: "7b1672bc6f5b4022e9dbe750222b0b403ed28a0a85535f4256805270d9705ecc",
        CONTROL_CASE: "25dad68236f016a8f19d68fd35d65b8226733f6accd6a7467e38fb24016cc527",
    }
)
FIXTURE_DIRECTORY = "connector-footprint-named-return-open-native"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_named_return_fixture_sources_match_reviewed_hashes() -> None:
    fixture_root = Path(__file__).resolve().parent / "fixtures/design_lint" / FIXTURE_DIRECTORY
    for case, filename in zip(FIXTURE_CASES, ("fault.kicad_sch", "control.kicad_sch"), strict=True):
        assert (
            hashlib.sha256((fixture_root / filename).read_bytes()).hexdigest()
            == (EXPECTED_SOURCE_HASHES[case])
        )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_named_return_fixtures_are_registered_for_hosted_capture() -> None:
    fixture_root = Path(__file__).resolve().parent / "fixtures/design_lint"
    sources = connector_return_fixture_sources(fixture_root)
    for case, filename in zip(FIXTURE_CASES, ("fault.kicad_sch", "control.kicad_sch"), strict=True):
        assert sources[case] == fixture_root / FIXTURE_DIRECTORY / filename
        assert CONNECTOR_RETURN_FIXTURE_SOURCE_HASHES[case] == EXPECTED_SOURCE_HASHES[case]


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_named_return_validator_checks_fault_and_control() -> None:
    def fault_dump(*, mode: str) -> dict[str, str]:
        return {"netlist_sha256": "synthetic-native-netlist-hash"}

    def control_dump(*, mode: str) -> dict[str, str]:
        return {"status": "PASS"}

    fault_alias = SimpleNamespace(open_peer_pin_group_count=1, open_outlier_finding_count=1)
    fault_coverage = SimpleNamespace(
        netlist_sha256="synthetic-native-netlist-hash",
        footprint_alias_coverage=fault_alias,
        model_dump=fault_dump,
    )
    finding = SimpleNamespace(
        rule_id=RULE_ID,
        disposition="OPEN",
        evidence={
            "assignments": ("J1.1=SIGNAL_GND", "J2.1=<unassigned>"),
            "open_pins": ("J2.1",),
            "pin_electrical_type": ("passive",),
            "common_anchor_pin_numbers": ("2",),
        },
    )
    fault = SimpleNamespace(
        status="REVIEW", findings=(finding,), connector_peer_pin_coverage=fault_coverage
    )
    control_alias = SimpleNamespace(open_outlier_finding_count=0)
    control_coverage = SimpleNamespace(
        footprint_alias_coverage=control_alias,
        model_dump=control_dump,
    )
    control = SimpleNamespace(
        status="PASS", findings=(), connector_peer_pin_coverage=control_coverage
    )
    observed = SimpleNamespace(
        components={
            reference: SimpleNamespace(
                part_id=None,
                value="Synthetic named return peer",
                footprint="Synthetic:Package",
            )
            for reference in ("J1", "J2")
        },
        component_symbols={"J1": "Lint:NamedPassiveA", "J2": "Lint:NamedPassiveB"},
        component_pin_numbers={"J1": ("1", "2"), "J2": ("1", "2")},
        pin_functions={"J1.1": "SIGNAL_GND", "J2.1": "SIGNAL_GND", "J1.2": "2", "J2.2": "2"},
        pin_electrical_types={
            "J1.1": "passive",
            "J2.1": "passive",
            "J1.2": "passive",
            "J2.2": "passive",
        },
        nets={"SIGNAL_GND": ("J1.1",), "COMMON_ANCHOR": ("J1.2", "J2.2")},
    )
    control_observed = SimpleNamespace(
        nets={"SIGNAL_GND": ("J1.1", "J2.1"), "COMMON_ANCHOR": ("J1.2", "J2.2")}
    )
    context = SimpleNamespace(
        reports={(FAULT_CASE, "first"): fault, (CONTROL_CASE, "first"): control},
        observed_contracts={
            (FAULT_CASE, "first"): observed,
            (CONTROL_CASE, "first"): control_observed,
        },
        netlist_hashes={(FAULT_CASE, "first"): "synthetic-native-netlist-hash"},
    )

    receipts = verify_footprint_alias_named_return_open(cast(Any, context))

    assert tuple(receipts) == FIXTURE_CASES
    assert json.loads(receipts[FAULT_CASE]) == {"netlist_sha256": "synthetic-native-netlist-hash"}
    assert json.loads(receipts[CONTROL_CASE]) == {"status": "PASS"}


@pytest.mark.native_kicad
@pytest.mark.slow
@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="digest-pinned native connector fixtures run in package acceptance",
)
@pytest.mark.parametrize(
    ("project", "version"), (("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5"))
)
def test_native_named_return_open_fault_control_repeatable(
    tmp_path: Path,
    project: str,
    version: str,
) -> None:
    from kicad_tooling.ci_hosted_connector_return_context import (
        prepare_connector_return_fixture_context,
    )

    image = PINNED_NATIVE_KICAD_IMAGES[version]
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Synthetic native fixture enables named return-contact review.",
            ),
            DesignLintRuleOverride(
                rule_id="connector.repeated_pin_function",
                mode="off",
                reason="This fixture isolates the footprint return-open review.",
            ),
        )
    )
    root, _ = synthetic_design_lint_project(
        tmp_path, policy, project_id=project, kicad_version=version, image=image
    )
    config = selected_config(root, project)
    assert (config.kicad_version, config.image) == (version, image)

    log = HostedLog(root, f"native-named-return-open-{project}")
    context = prepare_connector_return_fixture_context(
        root,
        project=project,
        image=config.image,
        log=log,
        case_names=FIXTURE_CASES,
        stage_prefix="named-return-open-fixture",
    )
    events = tuple(json.loads(line) for line in log.events.read_text(encoding="utf-8").splitlines())
    native_events = tuple(
        item for item in events if item.get("stage") == "named-return-open-fixture/native-export"
    )
    assert tuple(item["status"] for item in native_events) == ("START", "PASS")
    assert native_events[-1]["kicad_version"] == version
    assert context.source_hashes == EXPECTED_SOURCE_HASHES
    assert_native_fixture_mounts(root, native_events[-1]["command_receipt"])
    verify_footprint_alias_named_return_open(context)

    fault = context.reports[FAULT_CASE, "first"]
    assert fault.status == "REVIEW"
    assert fault.findings[0].rule_id == RULE_ID
    assert fault.findings[0].evidence["assignments"] == (
        "J1.1=SIGNAL_GND",
        "J2.1=<unassigned>",
    )
    for case in FIXTURE_CASES:
        assert (
            context.normalized_netlist_hashes[case, "first"]
            == (context.normalized_netlist_hashes[case, "repeat"])
        )
