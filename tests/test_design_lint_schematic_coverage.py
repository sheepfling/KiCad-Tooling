"""Source-bound schematic geometry coverage regressions."""

from __future__ import annotations

from pathlib import Path
from typing import Literal, cast

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_schematic_coverage import (
    SCHEMATIC_GEOMETRY_RULE_IDS,
    SchematicGeometryRuleModeSelection,
    schematic_geometry_coverage,
)
from kicad_tooling.hwrepo.model_primitives import NonEmptyText
from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintRuleOverride,
    NetlistContract,
)
from kicad_tooling.hwrepo.schematic_geometry import scan_wire_ends_on_pin_lines
from kicad_tooling.hwrepo.schematic_geometry_models import (
    SchematicGeometryCoverage,
    SchematicGeometryRuleCoverageStatus,
    SchematicGeometryRuleId,
    SchematicGeometryRuleMode,
)
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.schematic_geometry_fixtures import (
    free_text_wire_fixture,
    symbol_body_wire_fixture,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.schematic_lint]


@pytest.fixture
def near_miss_geometry_case():
    fixture = Path(__file__).parent / "fixtures/design_lint/near-miss-pin-line.kicad_sch"
    source = fixture.read_bytes()
    scan = scan_wire_ends_on_pin_lines(
        source,
        source_path="tests/fixtures/design_lint/near-miss-pin-line.kicad_sch",
        kicad_version="10.0.6",
        unconnected_pins=frozenset({"R1.1"}),
    )
    source_hashes = {binding.source_path: binding.source_sha256 for binding in scan.source_bindings}
    native = coach(
        NetlistContract(components={}, nets={"unconnected-(R1-Pad1)": ("R1.1",)})
    ).model_copy(update={"project_id": "synthetic-geometry", "source_hashes": source_hashes})
    return source, scan, native


def test_schematic_geometry_finding_is_disabled_by_default(
    near_miss_geometry_case,
) -> None:
    _, scan, native = near_miss_geometry_case

    report = evaluate("synthetic-geometry", native, DesignLintPolicy(), schematic_geometry=scan)

    assert report.status == "PASS"
    assert report.schematic_geometry.status == "DISABLED"
    assert report.schematic_geometry.mode == "off"
    finding = next(
        item for item in report.findings if item.rule_id == "schematic.wire_end_on_pin_line"
    )
    assert finding.disposition == "RULE_OFF"


def test_schematic_geometry_finding_can_be_reviewed_with_source_evidence(
    near_miss_geometry_case,
) -> None:
    _, scan, native = near_miss_geometry_case
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id="schematic.wire_end_on_pin_line",
                mode="review",
                reason="Review suspected schematic endpoint near misses",
            ),
        )
    )

    report = evaluate("synthetic-geometry", native, policy, schematic_geometry=scan)
    finding = next(
        item for item in report.findings if item.rule_id == "schematic.wire_end_on_pin_line"
    )

    assert report.status == "REVIEW"
    assert finding.disposition == "OPEN"
    assert finding.evidence["schematic_sha256"] == (scan.source_sha256,)


def test_schematic_geometry_policy_can_block_a_finding(
    near_miss_geometry_case,
) -> None:
    _, scan, native = near_miss_geometry_case
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id="schematic.wire_end_on_pin_line",
                mode="block",
                reason="This reviewed project gates pin-line near misses",
            ),
        )
    )

    report = evaluate("synthetic-geometry", native, policy, schematic_geometry=scan)

    assert report.status == "FAIL"


def test_supplied_geometry_coverage_must_match_current_scan_and_netlist(
    near_miss_geometry_case,
) -> None:
    _, scan, native = near_miss_geometry_case
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id="schematic.wire_end_on_pin_line",
                mode="review",
                reason="Review suspected schematic endpoint near misses",
            ),
        )
    )
    rule_modes: dict[SchematicGeometryRuleId, SchematicGeometryRuleMode] = {
        rule_id: "off" for rule_id in SCHEMATIC_GEOMETRY_RULE_IDS
    }
    rule_modes["schematic.wire_end_on_pin_line"] = "review"
    stale_policy_modes = dict(rule_modes)
    stale_policy_modes["schematic.wire_end_on_pin_line"] = "off"
    mode_selection = SchematicGeometryRuleModeSelection(True, rule_modes)
    stale_mode_selection = SchematicGeometryRuleModeSelection(True, stale_policy_modes)
    stale_coverages = (
        schematic_geometry_coverage(scan, "b" * 64, mode_selection),
        schematic_geometry_coverage(scan, native.netlist_sha256, stale_mode_selection),
    )

    for stale_coverage in stale_coverages:
        report = evaluate(
            "synthetic-geometry",
            native,
            policy,
            schematic_geometry=scan,
            geometry_coverage=stale_coverage,
        )

        assert report.status == "BLOCKED"
        assert report.schematic_geometry.status == "BLOCKED"
        assert report.schematic_geometry.netlist_sha256 == native.netlist_sha256
        assert report.schematic_geometry.issue == (
            "Supplied schematic geometry coverage does not match the current scan, "
            "native netlist, or authored rule modes"
        )
        finding = next(
            item for item in report.findings if item.rule_id == "schematic.wire_end_on_pin_line"
        )
        assert finding.disposition == "OPEN"


def test_geometry_scan_must_match_current_native_source_inventory(
    near_miss_geometry_case,
) -> None:
    _, scan, native = near_miss_geometry_case
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id="schematic.wire_end_on_pin_line",
                mode="review",
                reason="Review suspected schematic endpoint near misses",
            ),
        )
    )
    changed_source_hashes = {scan.source_path: "c" * 64}
    current_native = native.model_copy(
        update={
            "project_id": "synthetic-geometry",
            "source_hashes": changed_source_hashes,
        }
    )

    report = evaluate(
        "synthetic-geometry",
        current_native,
        policy,
        schematic_geometry=scan,
    )

    assert report.status == "BLOCKED"
    assert report.schematic_geometry.status == "BLOCKED"
    assert report.schematic_geometry.issue == (
        "Schematic geometry source bindings differ from current native source hashes: "
        f"{scan.source_path}"
    )


def test_geometry_scan_requires_current_native_source_inventory(
    near_miss_geometry_case,
) -> None:
    _, scan, native = near_miss_geometry_case
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id="schematic.wire_end_on_pin_line",
                mode="review",
                reason="Review suspected schematic endpoint near misses",
            ),
        )
    )
    without_source_hashes = native.model_copy(update={"source_hashes": {}})

    report = evaluate(
        "synthetic-geometry",
        without_source_hashes,
        policy,
        schematic_geometry=scan,
    )

    assert report.status == "BLOCKED"
    assert report.schematic_geometry.status == "BLOCKED"
    assert report.schematic_geometry.issue == (
        "Schematic geometry source bindings cannot be compared without current native source hashes"
    )


def test_opted_in_geometry_without_current_scan_is_blocked(
    near_miss_geometry_case,
) -> None:
    _, scan, native = near_miss_geometry_case
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id="schematic.wire_end_on_pin_line",
                mode="review",
                reason="Review suspected schematic endpoint near misses",
            ),
        )
    )
    rule_modes: dict[SchematicGeometryRuleId, SchematicGeometryRuleMode] = {
        rule_id: "off" for rule_id in SCHEMATIC_GEOMETRY_RULE_IDS
    }
    rule_modes["schematic.wire_end_on_pin_line"] = "review"
    mode_selection = SchematicGeometryRuleModeSelection(True, rule_modes)
    cached_coverage = schematic_geometry_coverage(scan, native.netlist_sha256, mode_selection)

    report = evaluate(
        "synthetic-geometry",
        native,
        policy,
        geometry_coverage=cached_coverage,
    )

    assert report.status == "BLOCKED"
    assert report.schematic_geometry.status == "BLOCKED"
    assert report.schematic_geometry.netlist_sha256 == native.netlist_sha256
    assert report.schematic_geometry.issue == (
        "Opted-in schematic geometry cannot be evaluated without its current source scan"
    )


def test_source_scan_failure_reason_is_preserved_for_current_policy(
    near_miss_geometry_case,
) -> None:
    _, _, native = near_miss_geometry_case
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id="schematic.wire_end_on_pin_line",
                mode="review",
                reason="Review suspected schematic endpoint near misses",
            ),
        )
    )
    rule_modes: dict[SchematicGeometryRuleId, SchematicGeometryRuleMode] = {
        rule_id: "off" for rule_id in SCHEMATIC_GEOMETRY_RULE_IDS
    }
    rule_modes["schematic.wire_end_on_pin_line"] = "review"
    blocked_coverage = SchematicGeometryCoverage(
        status="BLOCKED",
        mode="review",
        rule_modes=rule_modes,
        netlist_sha256=native.netlist_sha256,
        issue="Could not bind schematic geometry to native evidence: synthetic failure",
    )

    report = evaluate(
        "synthetic-geometry",
        native,
        policy,
        geometry_coverage=blocked_coverage,
    )

    assert report.status == "BLOCKED"
    assert report.schematic_geometry == blocked_coverage
    assert report.schematic_geometry.issue == (
        "Could not bind schematic geometry to native evidence: synthetic failure"
    )


def test_geometry_ignore_clears_finding_and_becomes_stale_after_source_change(
    near_miss_geometry_case,
) -> None:
    source, scan, native = near_miss_geometry_case
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id="schematic.wire_end_on_pin_line",
                mode="review",
                reason="Review suspected schematic endpoint near misses",
            ),
        )
    )
    report = evaluate("synthetic-geometry", native, policy, schematic_geometry=scan)
    finding = next(
        item for item in report.findings if item.rule_id == "schematic.wire_end_on_pin_line"
    )
    ignored_policy = policy.model_copy(
        update={
            "ignores": (
                DesignLintIgnore(
                    rule_id=finding.rule_id,
                    fingerprint=finding.fingerprint,
                    reason="Synthetic control records an intentional drawing exception",
                ),
            )
        }
    )

    ignored = evaluate("synthetic-geometry", native, ignored_policy, schematic_geometry=scan)
    ignored_finding = next(
        item for item in ignored.findings if item.rule_id == "schematic.wire_end_on_pin_line"
    )
    changed_source = source.replace(b"FAULT_NET", b"FAULT_NET_CHANGED", 1)
    changed_scan = scan_wire_ends_on_pin_lines(
        changed_source,
        source_path=scan.source_path,
        kicad_version="10.0.6",
        unconnected_pins=frozenset({"R1.1"}),
    )
    stale = evaluate("synthetic-geometry", native, ignored_policy, schematic_geometry=changed_scan)

    assert ignored_finding.disposition == "IGNORED"
    assert ignored.status == "PASS"
    assert stale.status == "BLOCKED"
    assert stale.schematic_geometry.status == "BLOCKED"
    assert stale.schematic_geometry.issue == (
        "Schematic geometry source bindings differ from current native source hashes: "
        f"{scan.source_path}"
    )
    assert len(stale.stale_ignores) == 1


def test_geometry_coverage_is_scoped_to_enabled_rule_capabilities() -> None:
    source = symbol_body_wire_fixture()
    text = (
        b'  (text "UNSUPPORTED~{LINE}" (at 25.4 25.4 0) '
        b"(effects (font (size 1.27 1.27))) "
        b'(uuid "f1000000-0000-4000-8000-000000000009"))\n'
    )
    source = source.replace(b"  (sheet_instances", text + b"  (sheet_instances", 1)
    scan = scan_wire_ends_on_pin_lines(
        source,
        source_path="synthetic/body-wire-with-unsupported-text.kicad_sch",
        kicad_version="10.0.6",
        unconnected_pins=frozenset(),
    )
    source_hashes = {binding.source_path: binding.source_sha256 for binding in scan.source_bindings}
    native = coach(NetlistContract(components={}, nets={})).model_copy(
        update={"project_id": "synthetic-rule-coverage", "source_hashes": source_hashes}
    )

    wire_policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id="schematic.wire_through_symbol_body",
                mode="review",
                reason="Review body crossings in this project",
            ),
        )
    )
    wire_report = evaluate("synthetic-rule-coverage", native, wire_policy, schematic_geometry=scan)
    assert wire_report.status == "REVIEW"
    assert wire_report.schematic_geometry.status == "COMPLETE"
    assert (
        wire_report.schematic_geometry.rule_coverage["schematic.wire_through_symbol_body"]
        == "COMPLETE"
    )
    assert wire_report.schematic_geometry.rule_coverage["schematic.free_text_overlap"] == (
        "DISABLED"
    )
    assert wire_report.schematic_geometry.unsupported == ()

    text_policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id="schematic.free_text_overlap",
                mode="review",
                reason="Review supported free-text geometry in this project",
            ),
        )
    )
    text_report = evaluate("synthetic-rule-coverage", native, text_policy, schematic_geometry=scan)
    assert text_report.status == "REVIEW"
    assert text_report.schematic_geometry.status == "PARTIAL"
    assert text_report.schematic_geometry.rule_coverage["schematic.free_text_overlap"] == (
        "PARTIAL"
    )
    assert "schematic.free_text_overlap" in text_report.schematic_geometry.unsupported_by_rule
    assert text_report.schematic_geometry.rule_coverage["schematic.wire_through_symbol_body"] == (
        "DISABLED"
    )


def test_supported_multiline_free_text_geometry_has_complete_coverage() -> None:
    scan = scan_wire_ends_on_pin_lines(
        free_text_wire_fixture("FIRST\nSECOND", (88.9, 80.01)),
        source_path="synthetic/body-wire-with-supported-multiline-text.kicad_sch",
        kicad_version="10.0.6",
        unconnected_pins=frozenset(),
    )
    source_hashes = {binding.source_path: binding.source_sha256 for binding in scan.source_bindings}
    native = coach(NetlistContract(components={}, nets={})).model_copy(
        update={"project_id": "synthetic-rule-coverage", "source_hashes": source_hashes}
    )
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id="schematic.free_text_overlap",
                mode="review",
                reason="Review supported free-text geometry in this project",
            ),
        )
    )

    report = evaluate("synthetic-rule-coverage", native, policy, schematic_geometry=scan)

    assert report.status == "PASS"
    assert report.schematic_geometry.status == "COMPLETE"
    assert report.schematic_geometry.rule_coverage["schematic.free_text_overlap"] == ("COMPLETE")
    assert report.schematic_geometry.unsupported == ()


def test_schematic_geometry_coverage_freezes_rule_maps_and_serializes_them_as_dicts() -> None:
    empty_coverage = SchematicGeometryCoverage()
    separate_empty_coverage = SchematicGeometryCoverage()
    assert empty_coverage.rule_modes == {}
    assert empty_coverage.rule_coverage == {}
    assert empty_coverage.unsupported_by_rule == {}
    assert empty_coverage.rule_modes is not separate_empty_coverage.rule_modes
    assert empty_coverage.rule_coverage is not separate_empty_coverage.rule_coverage
    assert empty_coverage.unsupported_by_rule is not separate_empty_coverage.unsupported_by_rule

    rule_id: SchematicGeometryRuleId = "schematic.free_text_overlap"
    rule_modes: dict[SchematicGeometryRuleId, Literal["review", "block", "off"]] = {
        rule_id: "review"
    }
    rule_coverage: dict[SchematicGeometryRuleId, SchematicGeometryRuleCoverageStatus] = {
        rule_id: "PARTIAL"
    }
    unsupported_by_rule: dict[SchematicGeometryRuleId, tuple[NonEmptyText, ...]] = {
        rule_id: ("Text metrics unavailable",)
    }

    coverage = SchematicGeometryCoverage(
        rule_modes=rule_modes,
        rule_coverage=rule_coverage,
        unsupported_by_rule=unsupported_by_rule,
    )

    rule_modes["schematic.free_text_overlap"] = "off"
    rule_coverage.clear()
    unsupported_by_rule["schematic.free_text_overlap"] = ("Replaced after admission",)

    assert coverage.rule_modes == {"schematic.free_text_overlap": "review"}
    assert coverage.rule_coverage == {"schematic.free_text_overlap": "PARTIAL"}
    assert coverage.unsupported_by_rule == {
        "schematic.free_text_overlap": ("Text metrics unavailable",)
    }
    for values in (coverage.rule_modes, coverage.rule_coverage, coverage.unsupported_by_rule):
        with pytest.raises(TypeError):
            cast(dict[str, object], values)["schematic.free_text_overlap"] = "changed"

    python_dump = coverage.model_dump()
    json_dump = coverage.model_dump(mode="json")
    assert python_dump["rule_modes"] == {"schematic.free_text_overlap": "review"}
    assert python_dump["rule_coverage"] == {"schematic.free_text_overlap": "PARTIAL"}
    assert python_dump["unsupported_by_rule"] == {
        "schematic.free_text_overlap": ("Text metrics unavailable",)
    }
    assert json_dump["rule_modes"] == {"schematic.free_text_overlap": "review"}
    assert json_dump["rule_coverage"] == {"schematic.free_text_overlap": "PARTIAL"}
    assert json_dump["unsupported_by_rule"] == {
        "schematic.free_text_overlap": ["Text metrics unavailable"]
    }
