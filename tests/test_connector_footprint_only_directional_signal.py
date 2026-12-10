"""Review open generic signal pins on footprint-only connector candidates."""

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

RULE_ID = "connector.footprint_only_unconnected_signal_pin"
NETLIST_SHA256 = "c" * 64
SIGNAL_TYPES = (
    "input",
    "output",
    "bidirectional",
    "tri_state",
    "open_collector",
    "open_emitter",
)


def _observed(
    *,
    electrical_type: str = "input",
    function: str = "Pin_1",
    connected_pins: tuple[str, ...] = ("A8.1", "B4.1"),
    a7_footprint: str = "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical",
) -> NetlistContract:
    observed = footprint_only_connector_netlist(
        a7_pin_electrical_types={"1": electrical_type, "2": "passive", "3": "passive"},
        a7_pin_numbers=("1", "2", "3"),
        connected_pins=connected_pins,
        a7_footprint=a7_footprint,
        a7_symbol="Vendor:DirectionalSignalPort",
        other_electrical_type="passive",
    )
    return observed.model_copy(
        update={"pin_functions": {**observed.pin_functions, "A7.1": function}}
    )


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
        "synthetic-footprint-directional-signal",
        coach(
            observed,
            NETLIST_SHA256,
            project_id="synthetic-footprint-directional-signal",
        ),
        policy,
        connector_coverage=coverage,
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("electrical_type", SIGNAL_TYPES)
def test_open_generic_directional_signal_is_localized(electrical_type: str) -> None:
    observed = _observed(electrical_type=electrical_type)
    coverage, findings = _findings(observed)
    candidates = tuple(item for item in findings if item.rule_id == RULE_ID)

    assert coverage.status == "UNDECLARED"
    assert tuple(item.subject.split(":", 1)[0] for item in candidates) == ("A7.1",)
    assert candidates[0].evidence == {
        "A7.1": (),
        "symbol": ("Vendor:DirectionalSignalPort",),
        "pin_electrical_type": (electrical_type,),
        "native_pin_function": ("Pin_1",),
        "candidate_footprint": ("Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical",),
        "connector_coverage_status": ("UNDECLARED",),
    }
    assert not any(
        item.rule_id == "connector.unconnected_power_input" and item.subject.startswith("A7.1:")
        for item in findings
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_connected_named_and_non_signal_pin_controls_stay_quiet() -> None:
    connected = _findings(_observed(connected_pins=("A7.1", "A8.1", "B4.1")))[1]
    named = _findings(_observed(function="UART_RX"))[1]
    passive = _findings(_observed(electrical_type="passive"))[1]
    power_input = _findings(_observed(electrical_type="power_in"))[1]
    power_output = _findings(_observed(electrical_type="power_out"))[1]

    assert not any(item.rule_id == RULE_ID for item in connected)
    assert not any(item.rule_id == RULE_ID for item in named)
    assert not any(item.rule_id == RULE_ID for item in passive)
    assert not any(item.rule_id == RULE_ID for item in power_input)
    assert not any(item.rule_id == RULE_ID for item in power_output)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_not_applicable_testpoint_and_ordinary_footprint_controls_stay_quiet() -> None:
    not_applicable, not_applicable_findings = _findings(
        _observed(),
        review=ConnectorInterfaceReview(
            reference="A7",
            disposition="not_applicable",
            basis="Synthetic footprint is intentionally not an off-board interface",
        ),
    )
    testpoint, testpoint_findings = _findings(
        _observed(a7_footprint="Connector_TestPoint:TestPoint_Pad_D1.0mm")
    )
    ordinary, ordinary_findings = _findings(_observed(a7_footprint="Device:R_0603"))

    assert next(entry for entry in not_applicable.entries if entry.reference == "A7").status == (
        "NOT_APPLICABLE"
    )
    assert not any(item.rule_id == RULE_ID for item in not_applicable_findings)
    assert not any(entry.reference == "A7" for entry in testpoint.entries)
    assert not any(item.rule_id == RULE_ID for item in testpoint_findings)
    assert not any(entry.reference == "A7" for entry in ordinary.entries)
    assert not any(item.rule_id == RULE_ID for item in ordinary_findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_stale_or_mismatched_inventory_evidence_stays_quiet() -> None:
    observed = _observed()
    coverage, _ = _findings(observed)
    stale = connector_pin_candidates(
        observed,
        connector_coverage=coverage,
        netlist_sha256="d" * 64,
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

    assert not any(item.rule_id == RULE_ID for item in stale)
    assert not any(item.rule_id == RULE_ID for item in unbound)
    assert not any(item.rule_id == RULE_ID for item in mismatched)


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
def test_review_matches_cli_and_mcp(tmp_path: Path) -> None:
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
    observed = _observed()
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

    cli = run_design_lint_cli(tmp_path, root, summary_path)
    assert cli.returncode in {0, 1}, cli.stderr + cli.stdout
    cli_report = DesignLintReport.model_validate_json(cli.stdout)
    mcp_report = asyncio.run(inspect_mcp())

    assert cli_report == mcp_report
    finding = next(item for item in cli_report.findings if item.rule_id == RULE_ID)
    assert finding.mode == "review"
    assert finding.subject.startswith("A7.1:")


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("mode", ("block", "off"))
def test_rule_override_controls_the_candidate(mode: str) -> None:
    report = _configured_report(
        _observed(),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode=mode,
                    reason="Synthetic project records its connector pin review decision",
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
def test_exact_fingerprint_ignore_is_recorded() -> None:
    observed = _observed()
    initial = _configured_report(observed, DesignLintPolicy())
    initial_finding = next(item for item in initial.findings if item.rule_id == RULE_ID)
    ignored = _configured_report(
        observed,
        DesignLintPolicy(
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=initial_finding.fingerprint,
                    reason="Synthetic review records this exact pin as intentionally unused",
                ),
            )
        ),
    )
    ignored_finding = next(item for item in ignored.findings if item.rule_id == RULE_ID)

    assert ignored_finding.fingerprint == initial_finding.fingerprint
    assert ignored_finding.disposition == "IGNORED"
