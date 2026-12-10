"""Review open generic passive pins on footprint-only connector candidates."""

from __future__ import annotations

import asyncio
import hashlib
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.connector_coverage import evaluate as evaluate_connector_coverage
from kicad_tooling.hwrepo.connector_coverage_models import ConnectorInterfaceReview
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint import evaluate as evaluate_design_lint
from kicad_tooling.hwrepo.design_lint_connector_no_connect_evidence import (
    bind_schematic_no_connect_markers_to_connector_findings,
)
from kicad_tooling.hwrepo.design_lint_connector_pin_candidates import connector_pin_candidates
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintReport,
    DesignLintRuleOverride,
    ProjectManifest,
)
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.schematic_geometry_no_connect_types import (
    SchematicNoConnectMarker,
    SchematicNoConnectPin,
)
from tests.design_lint_fixtures.connector_coverage import inventory_review
from tests.design_lint_fixtures.footprint_only_connector_pins import (
    footprint_only_connector_netlist,
)
from tests.design_lint_fixtures.power import coach
from tests.electrical_parity_support import contract_netlist_xml
from tests.synthetic_design_lint_project import (
    install_synthetic_netlist,
    run_design_lint_cli,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
]

RULE_ID = "connector.footprint_only_unconnected_passive_pin"
NETLIST_SHA256 = "e" * 64


def _observed(
    *,
    function: str = "Pin_1",
    electrical_type: str = "passive",
    connected_pins: tuple[str, ...] = ("A7.2",),
    footprint: str = "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
) -> NetlistContract:
    observed = footprint_only_connector_netlist(
        a7_pin_electrical_types={"1": electrical_type, "2": "passive"},
        a7_pin_numbers=("1", "2"),
        connected_pins=connected_pins,
        a7_footprint=footprint,
        a7_symbol="Vendor:PassiveContactPort",
        other_electrical_type="power_in",
        include_native_connector=False,
    )
    return observed.model_copy(
        update={"pin_functions": {**observed.pin_functions, "A7.1": function}}
    )


def _observed_a9_passive_pin() -> NetlistContract:
    return NetlistContract(
        components={
            "A9": ComponentContract(
                value="Synthetic external port",
                footprint="Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical",
            )
        },
        nets={},
        component_symbols={"A9": "Vendor:ExternalPort"},
        component_pin_numbers={"A9": ("1", "2", "3")},
        pin_functions={"A9.1": "Pin_1", "A9.2": "Pin_2", "A9.3": "Pin_3"},
        pin_electrical_types={"A9.1": "input", "A9.2": "bidirectional", "A9.3": "passive"},
    )


def _coverage(
    observed: NetlistContract,
    review: ConnectorInterfaceReview | None = None,
):
    return evaluate_connector_coverage(
        observed,
        (),
        () if review is None else (review,),
        inventory_review=inventory_review(),
        netlist_sha256=NETLIST_SHA256,
    )


def _findings(
    observed: NetlistContract,
    *,
    review: ConnectorInterfaceReview | None = None,
    netlist_sha256: str | None = NETLIST_SHA256,
):
    coverage = _coverage(observed, review)
    return coverage, connector_pin_candidates(
        observed,
        connector_coverage=coverage,
        netlist_sha256=netlist_sha256,
    )


def _report(observed: NetlistContract, policy: DesignLintPolicy) -> DesignLintReport:
    coverage = _coverage(observed)
    return evaluate_design_lint(
        "synthetic-footprint-passive-pin",
        coach(
            observed,
            NETLIST_SHA256,
            project_id="synthetic-footprint-passive-pin",
        ),
        policy,
        connector_coverage=coverage,
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_open_generic_passive_pin_is_localized_with_source_evidence() -> None:
    coverage, findings = _findings(_observed())
    candidates = tuple(item for item in findings if item.rule_id == RULE_ID)

    assert coverage.status == "UNDECLARED"
    assert tuple(item.subject.split(":", 1)[0] for item in candidates) == ("A7.1",)
    assert candidates[0].evidence == {
        "A7.1": (),
        "symbol": ("Vendor:PassiveContactPort",),
        "pin_electrical_type": ("passive",),
        "native_pin_function": ("Pin_1",),
        "candidate_footprint": ("Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",),
        "connector_coverage_status": ("UNDECLARED",),
    }
    assert not any(
        item.rule_id == "connector.footprint_only_unconnected_signal_pin"
        and item.subject.startswith("A7.1:")
        for item in findings
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_connected_named_and_nonpassive_pins_are_controls() -> None:
    connected = _findings(_observed(connected_pins=("A7.1", "A7.2")))[1]
    named = _findings(_observed(function="GND"))[1]
    directional = _findings(_observed(electrical_type="input"))[1]
    power_input = _findings(_observed(electrical_type="power_in"))[1]
    power_output = _findings(_observed(electrical_type="power_out"))[1]

    for findings in (connected, named, directional, power_input, power_output):
        assert not any(item.rule_id == RULE_ID for item in findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_not_applicable_testpoint_and_ordinary_footprints_stay_quiet() -> None:
    not_applicable, not_applicable_findings = _findings(
        _observed(),
        review=ConnectorInterfaceReview(
            reference="A7",
            disposition="not_applicable",
            basis="Synthetic passive contact is a local fixture point",
        ),
    )
    testpoint, testpoint_findings = _findings(
        _observed(footprint="Connector_TestPoint:TestPoint_Pad_D1.0mm")
    )
    ordinary, ordinary_findings = _findings(_observed(footprint="Device:R_0603"))
    review_only_footprints = (
        "Battery:BatteryHolder_Keystone_3034_1x20mm",
        "Display:AG12864E",
        "Jumper:SolderJumper-2_P1.3mm_Bridged_Pad1.0x1.5mm",
        "Socket:DIP_Socket-14_W4.3mm_W5.08mm_W7.62mm_W10.16mm_W10.9mm_3M_214-3339-00-0602J",
    )
    review_only_findings = tuple(
        _findings(_observed(footprint=footprint))[1] for footprint in review_only_footprints
    )

    assert next(entry for entry in not_applicable.entries if entry.reference == "A7").status == (
        "NOT_APPLICABLE"
    )
    assert not any(item.rule_id == RULE_ID for item in not_applicable_findings)
    assert not any(item.rule_id == RULE_ID for item in testpoint_findings)
    assert not any(item.rule_id == RULE_ID for item in ordinary_findings)
    assert all(
        not any(item.rule_id == RULE_ID for item in findings) for findings in review_only_findings
    )
    assert not any(entry.reference == "A7" for entry in testpoint.entries)
    assert not any(entry.reference == "A7" for entry in ordinary.entries)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_dnp_and_stale_or_mismatched_evidence_stay_quiet() -> None:
    observed = _observed().model_copy(update={"dnp_components": ("A7",)})
    assert not any(item.rule_id == RULE_ID for item in _findings(observed)[1])

    observed = _observed()
    coverage, _ = _findings(observed)
    stale = connector_pin_candidates(
        observed,
        connector_coverage=coverage,
        netlist_sha256="f" * 64,
    )
    unbound = connector_pin_candidates(observed, connector_coverage=coverage)
    mismatched_observed = observed.model_copy(
        update={
            "components": {
                **observed.components,
                "A7": observed.components["A7"].model_copy(update={"footprint": "Device:R_0603"}),
            }
        }
    )
    mismatched = connector_pin_candidates(
        mismatched_observed,
        connector_coverage=coverage,
        netlist_sha256=NETLIST_SHA256,
    )

    for findings in (stale, unbound, mismatched):
        assert not any(item.rule_id == RULE_ID for item in findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_finding_is_stable_under_mapping_order() -> None:
    observed = _observed()
    reordered = observed.model_copy(
        update={
            "components": dict(reversed(tuple(observed.components.items()))),
            "nets": dict(reversed(tuple(observed.nets.items()))),
            "component_symbols": dict(reversed(tuple(observed.component_symbols.items()))),
            "component_pin_numbers": dict(reversed(tuple(observed.component_pin_numbers.items()))),
            "pin_functions": dict(reversed(tuple(observed.pin_functions.items()))),
            "pin_electrical_types": dict(reversed(tuple(observed.pin_electrical_types.items()))),
        }
    )
    original = next(item for item in _findings(observed)[1] if item.rule_id == RULE_ID)
    shuffled = next(item for item in _findings(reordered)[1] if item.rule_id == RULE_ID)

    assert (shuffled.subject, shuffled.evidence) == (original.subject, original.evidence)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parity_lint
@pytest.mark.slow
def test_review_matches_cli_and_mcp_with_source_bound_no_connect_marker(tmp_path: Path) -> None:
    fixture = (
        Path(__file__).parent
        / "fixtures"
        / "design_lint"
        / "connector-inventory-native"
        / "fault.kicad_sch"
    )
    schematic_source = fixture.read_bytes()
    project_id = "connector-inventory-fault"
    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id="schematic.wire_end_on_pin_line",
                mode="review",
                reason="Synthetic source-bound no-connect evidence regression",
            ),
        )
    )
    root, summary_path = synthetic_design_lint_project(
        tmp_path,
        policy,
        project_id=project_id,
        schematic_source=schematic_source,
    )
    manifest_path = root / f"projects/{project_id}/project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    write_model(
        manifest_path,
        manifest.model_copy(update={"connector_inventory_review": inventory_review()}),
    )
    observed = _observed_a9_passive_pin()
    install_synthetic_netlist(summary_path, contract_netlist_xml(observed))

    cli = run_design_lint_cli(tmp_path, root, summary_path, project_id=project_id)
    assert cli.returncode in {0, 1}, cli.stderr + cli.stdout
    cli_report = DesignLintReport.model_validate_json(cli.stdout)

    async def inspect_mcp() -> DesignLintReport:
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "inspect_design_lint",
                {
                    "project_id": project_id,
                    "native_summary": summary_path.relative_to(root).as_posix(),
                },
            )
            assert not result.is_error, result.content
            assert result.structured_content is not None
            return DesignLintReport.model_validate_json(json.dumps(result.structured_content))

    mcp_report = asyncio.run(inspect_mcp())

    assert cli_report == mcp_report
    finding = next(item for item in cli_report.findings if item.rule_id == RULE_ID)
    assert finding.mode == "review"
    expected_source_path = (
        "projects/connector-inventory-fault/kicad/connector-inventory-fault.kicad_sch"
    )
    expected_source_sha256 = hashlib.sha256(schematic_source).hexdigest()
    expected_marker = (
        "A9.3: KiCad no_connect marker c1000000-0000-4000-8000-000000000115 at "
        "(223.520, 78.740) mm in "
        f"{expected_source_path} "
        "[sheet instance /c1000000-0000-4000-8000-000000000001; SHA-256 "
        f"{expected_source_sha256}]; review only"
    )
    assert finding.subject.startswith("A9.3:")
    assert finding.evidence["schematic_no_connect_markers"] == (expected_marker,)
    assert "explicit no-connect marker" in finding.message
    assert cli_report.schematic_geometry.source_path == expected_source_path
    assert cli_report.schematic_geometry.source_sha256 == expected_source_sha256
    assert cli_report.schematic_geometry.netlist_sha256 == cli_report.netlist_sha256


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_ambiguous_no_connect_marker_does_not_bind_to_one_pin() -> None:
    finding = next(item for item in _findings(_observed())[1] if item.rule_id == RULE_ID)
    ambiguous_marker = SchematicNoConnectMarker(
        marker_uuid="synthetic-ambiguous-marker",
        point_mm=(12.7, 7.62),
        source_path="projects/controller/kicad/controller.kicad_sch",
        source_sha256="b" * 64,
        sheet_instance_path="/controller",
        matched_pins=(
            SchematicNoConnectPin("A7", "1", "symbol-a", "pin-a"),
            SchematicNoConnectPin("A7", "2", "symbol-a", "pin-b"),
        ),
    )

    (reviewed,) = bind_schematic_no_connect_markers_to_connector_findings(
        (finding,), (ambiguous_marker,)
    )

    assert reviewed == finding


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("mode", ("block", "off"))
def test_project_policy_controls_the_review(mode: str) -> None:
    report = _report(
        _observed(),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode=mode,
                    reason="Synthetic project records its reviewed passive-contact policy",
                ),
            )
        ),
    )
    finding = next(item for item in report.findings if item.rule_id == RULE_ID)

    assert finding.mode == mode
    if mode == "block":
        assert report.status == "FAIL"
        assert finding.disposition == "OPEN"
    else:
        assert finding.disposition == "RULE_OFF"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_exact_fingerprint_ignore_is_retained() -> None:
    initial = _report(_observed(), DesignLintPolicy())
    initial_finding = next(item for item in initial.findings if item.rule_id == RULE_ID)
    ignored = _report(
        _observed(),
        DesignLintPolicy(
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=initial_finding.fingerprint,
                    reason="Synthetic review records this exact contact as intentionally open",
                ),
            )
        ),
    )
    ignored_finding = next(item for item in ignored.findings if item.rule_id == RULE_ID)

    assert ignored_finding.fingerprint == initial_finding.fingerprint
    assert ignored_finding.disposition == "IGNORED"
