"""Schema-58 saved reports replay open-output candidates from the retained netlist."""

from __future__ import annotations

import json

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_report_open_output_bias_validation import (
    OpenOutputBiasReportValidationInput,
    validate_open_output_bias_report_sources,
)
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from tests.design_lint_fixtures import coach

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.evidence_lint,
    pytest.mark.power_lint,
]

_NETLIST_SHA256 = "a" * 64
_COLLECTOR_RULE_ID = "signal.open_collector_input_without_visible_bias"


def _open_output_netlist(
    *,
    output_type: str = "open_collector",
    visible_bias: bool = False,
) -> NetlistContract:
    components = {
        "U1": ComponentContract(value="Synthetic open output", footprint=""),
        "U2": ComponentContract(value="Synthetic input", footprint=""),
    }
    nets = {
        "ALERT_N": ("U1.1", "U2.1"),
        "+3V3": (),
        "GND": (),
    }
    if visible_bias and output_type == "open_collector":
        components["R1"] = ComponentContract(value="10k", footprint="")
        nets["ALERT_N"] = (*nets["ALERT_N"], "R1.1")
        nets["+3V3"] = ("R1.2",)
    elif visible_bias:
        components["R1"] = ComponentContract(value="10k", footprint="")
        nets["ALERT_N"] = (*nets["ALERT_N"], "R1.1")
        nets["GND"] = ("R1.2",)
    return NetlistContract(
        components=components,
        nets=nets,
        pin_functions={"U1.1": "ALERT_N", "U2.1": "ALERT_N"},
        pin_electrical_types={"U1.1": output_type, "U2.1": "input"},
    )


def _report(netlist: NetlistContract) -> DesignLintReport:
    return evaluate(
        "synthetic-open-output-replay",
        coach(netlist, _NETLIST_SHA256, project_id="synthetic-open-output-replay"),
        DesignLintPolicy(),
    )


@pytest.mark.parametrize(
    ("output_type", "rule_id"),
    [
        pytest.param(
            "open_collector",
            "signal.open_collector_input_without_visible_bias",
            marks=pytest.mark.design_lint_rule(
                rule_id="signal.open_collector_input_without_visible_bias"
            ),
        ),
        pytest.param(
            "open_emitter",
            "signal.open_emitter_input_without_visible_bias",
            marks=pytest.mark.design_lint_rule(
                rule_id="signal.open_emitter_input_without_visible_bias"
            ),
        ),
    ],
)
def test_schema58_report_replays_open_output_from_shared_netlist_source(
    output_type: str,
    rule_id: str,
) -> None:
    netlist = _open_output_netlist(output_type=output_type)
    report = _report(netlist)

    assert report.schema_version == "60"
    assert any(finding.rule_id == rule_id for finding in report.findings)
    assert report.protocol_candidate_source_scan is not None
    assert report.protocol_candidate_source_scan.observed_netlist == netlist
    assert report.protocol_candidate_source_scan.netlist_sha256 == report.netlist_sha256
    assert report.control_candidate_source_scan is not None
    assert all(
        row.kind != "open_output_bias_gap"
        for row in report.control_candidate_source_scan.candidates
    )
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


@pytest.mark.parametrize("output_type", ["open_collector", "open_emitter"])
def test_schema58_replays_empty_open_output_scan_when_visible_bias_is_present(
    output_type: str,
) -> None:
    report = _report(_open_output_netlist(output_type=output_type, visible_bias=True))

    assert not any(finding.rule_id == _COLLECTOR_RULE_ID for finding in report.findings)
    assert report.protocol_candidate_source_scan is not None
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


def test_saved_report_rejects_netlist_edit_that_removes_open_output_candidate() -> None:
    payload = json.loads(_report(_open_output_netlist()).model_dump_json())
    retained = payload["protocol_candidate_source_scan"]["observed_netlist"]
    retained["pin_electrical_types"]["U1.1"] = "output"

    with pytest.raises(ValueError, match="Open-output findings must match retained netlist replay"):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_open_output_replay_rejects_an_omitted_report_finding() -> None:
    report = _report(_open_output_netlist())
    assert report.protocol_candidate_source_scan is not None
    remaining_findings = tuple(
        finding for finding in report.findings if finding.rule_id != _COLLECTOR_RULE_ID
    )

    with pytest.raises(ValueError, match="Open-output findings must match retained netlist replay"):
        validate_open_output_bias_report_sources(
            OpenOutputBiasReportValidationInput(
                findings=remaining_findings,
                source_scan=report.protocol_candidate_source_scan,
                report_netlist_sha256=report.netlist_sha256,
                schema_version=report.schema_version,
                findings_complete=True,
            )
        )
