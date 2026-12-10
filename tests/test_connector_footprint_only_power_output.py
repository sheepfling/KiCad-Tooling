"""Review open generic outputs on undeclared footprint-only connector candidates."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.connector_coverage import evaluate as evaluate_connector_coverage
from kicad_tooling.hwrepo.connector_coverage_models import (
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
)
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint import evaluate as evaluate_design_lint
from kicad_tooling.hwrepo.design_lint_connector_pin_candidates import connector_pin_candidates
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintReport,
    DesignLintRuleOverride,
    ProjectManifest,
)
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.design_lint_fixtures.footprint_only_connector_pins import footprint_only_power_netlist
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

RULE_ID = "connector.footprint_only_unconnected_power_output"
NETLIST_SHA256 = "a" * 64


def _findings(
    observed: NetlistContract,
    *,
    review: ConnectorInterfaceReview | None = None,
    netlist_sha256: str | None = NETLIST_SHA256,
):
    coverage = evaluate_connector_coverage(
        observed,
        (),
        () if review is None else (review,),
        netlist_sha256=NETLIST_SHA256,
    )
    return coverage, connector_pin_candidates(
        observed,
        connector_coverage=coverage,
        netlist_sha256=netlist_sha256,
    )


def _configured_report(observed: NetlistContract, policy: DesignLintPolicy) -> DesignLintReport:
    coverage = evaluate_connector_coverage(
        observed,
        (),
        (),
        netlist_sha256=NETLIST_SHA256,
    )
    return evaluate_design_lint(
        "synthetic-footprint-power-output",
        coach(
            observed,
            NETLIST_SHA256,
            project_id="synthetic-footprint-power-output",
        ),
        policy,
        connector_coverage=coverage,
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unassigned_generic_power_output_on_footprint_candidate_is_localized() -> None:
    observed = footprint_only_power_netlist(
        electrical_type="power_out",
        connected_pins=("A8.1", "B4.1"),
    )

    coverage, findings = _findings(observed)
    candidates = tuple(item for item in findings if item.rule_id == RULE_ID)

    assert coverage.status == "UNDECLARED"
    assert tuple(item.subject.split(":", 1)[0] for item in candidates) == ("A7.1",)
    assert candidates[0].evidence == {
        "A7.1": (),
        "symbol": ("Vendor:CustomPort",),
        "pin_electrical_type": ("power_out",),
        "native_pin_function": ("1",),
        "candidate_footprint": ("Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",),
        "connector_coverage_status": ("UNDECLARED",),
    }
    assert not any(
        item.rule_id == "connector.unconnected_power_output" and item.subject.startswith("A7.1:")
        for item in findings
    )
    assert any(
        item.rule_id == "connector.unconnected_power_output" and item.subject.startswith("J1.1:")
        for item in findings
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_connected_power_output_and_not_applicable_candidate_are_controls() -> None:
    connected, connected_findings = _findings(
        footprint_only_power_netlist(
            electrical_type="power_out",
            connected_pins=("A7.1", "A8.1", "B4.1"),
        )
    )
    not_applicable, n_a_findings = _findings(
        footprint_only_power_netlist(
            electrical_type="power_out",
            connected_pins=("A8.1", "B4.1"),
        ),
        review=ConnectorInterfaceReview(
            reference="A7",
            disposition="not_applicable",
            basis="Synthetic fixture footprint is intentionally not an interface",
        ),
    )

    assert connected.status == "UNDECLARED"
    assert not any(item.rule_id == RULE_ID for item in connected_findings)
    assert next(entry for entry in not_applicable.entries if entry.reference == "A7").status == (
        "NOT_APPLICABLE"
    )
    assert not any(item.rule_id == RULE_ID for item in n_a_findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(
    "footprint",
    (
        "Connector_TestPoint:TestPoint_Pad_D1.0mm",
        "Device:R_0603",
    ),
)
def test_testpoint_alias_and_ordinary_footprints_stay_out_of_scope(footprint: str) -> None:
    coverage, findings = _findings(
        footprint_only_power_netlist(
            electrical_type="power_out",
            connected_pins=("A8.1", "B4.1"),
            a7_footprint=footprint,
        )
    )

    assert not any(entry.reference == "A7" for entry in coverage.entries)
    assert not any(item.rule_id == RULE_ID for item in findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_stale_unbound_or_mismatched_footprint_evidence_stays_quiet() -> None:
    observed = footprint_only_power_netlist(
        electrical_type="power_out",
        connected_pins=("A8.1", "B4.1"),
    )
    coverage, _ = _findings(observed)
    stale = connector_pin_candidates(
        observed,
        connector_coverage=coverage,
        netlist_sha256="b" * 64,
    )
    unbound = connector_pin_candidates(observed, connector_coverage=coverage)
    mismatched = observed.model_copy(
        update={
            "components": {
                **observed.components,
                "A7": observed.components["A7"].model_copy(update={"footprint": "Device:R_0603"}),
            }
        }
    )
    mismatch_findings = connector_pin_candidates(
        mismatched,
        connector_coverage=coverage,
        netlist_sha256=NETLIST_SHA256,
    )

    assert not any(item.rule_id == RULE_ID for item in stale)
    assert not any(item.rule_id == RULE_ID for item in unbound)
    assert not any(item.rule_id == RULE_ID for item in mismatch_findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_footprint_only_power_output_finding_is_stable_under_mapping_order() -> None:
    observed = footprint_only_power_netlist(
        electrical_type="power_out",
        connected_pins=("A8.1", "B4.1"),
    )
    reordered = observed.model_copy(
        update={
            "components": dict(reversed(tuple(observed.components.items()))),
            "nets": dict(reversed(tuple(observed.nets.items()))),
            "component_symbols": dict(reversed(tuple(observed.component_symbols.items()))),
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
def test_footprint_only_power_output_review_matches_cli_and_mcp(tmp_path: Path) -> None:
    root, summary_path = synthetic_design_lint_project(tmp_path, DesignLintPolicy())
    manifest_path = root / "projects/controller/project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "connector_inventory_review": ConnectorInventoryReview(
                    basis="Synthetic fixture reviews complete source inventory"
                )
            }
        ),
    )
    observed = footprint_only_power_netlist(
        electrical_type="power_out",
        connected_pins=("A8.1", "B4.1"),
    )
    install_synthetic_netlist(summary_path, contract_netlist_xml(observed))

    async def inspect_mcp() -> DesignLintReport:
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "inspect_design_lint",
                {
                    "project_id": "controller",
                    "native_summary": summary_path.relative_to(root).as_posix(),
                },
            )
            assert not result.is_error, result.content
            assert result.structured_content is not None
            return DesignLintReport.model_validate_json(json.dumps(result.structured_content))

    fault_process = run_design_lint_cli(tmp_path, root, summary_path)
    assert fault_process.returncode in {0, 1}, fault_process.stderr + fault_process.stdout
    fault_cli = DesignLintReport.model_validate_json(fault_process.stdout)
    fault_mcp = asyncio.run(inspect_mcp())
    assert fault_cli == fault_mcp
    finding = next((item for item in fault_cli.findings if item.rule_id == RULE_ID), None)
    assert finding is not None, tuple((item.rule_id, item.subject) for item in fault_cli.findings)
    assert finding.mode == "review"
    assert finding.subject.startswith("A7.1:")
    assert finding.evidence["candidate_footprint"] == (
        "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
    )

    connected = observed.model_copy(
        update={"nets": {"SYNTHETIC_CONNECTED": ("A7.1", "A8.1", "B4.1")}}
    )
    install_synthetic_netlist(summary_path, contract_netlist_xml(connected))
    control_process = run_design_lint_cli(tmp_path, root, summary_path)
    assert control_process.returncode in {0, 1}, control_process.stderr + control_process.stdout
    control_cli = DesignLintReport.model_validate_json(control_process.stdout)
    control_mcp = asyncio.run(inspect_mcp())
    assert control_cli == control_mcp
    assert not any(item.rule_id == RULE_ID for item in control_cli.findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("mode", ("block", "off"))
def test_project_policy_can_block_or_disable_the_review(mode: str) -> None:
    observed = footprint_only_power_netlist(
        electrical_type="power_out",
        connected_pins=("A8.1", "B4.1"),
    )
    report = _configured_report(
        observed,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode=mode,
                    reason="Synthetic project records its connector-pin review policy",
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
def test_project_can_ignore_one_exact_power_output_finding() -> None:
    observed = footprint_only_power_netlist(
        electrical_type="power_out",
        connected_pins=("A8.1", "B4.1"),
    )
    initial = _configured_report(observed, DesignLintPolicy())
    initial_finding = next(item for item in initial.findings if item.rule_id == RULE_ID)
    ignored = _configured_report(
        observed,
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
