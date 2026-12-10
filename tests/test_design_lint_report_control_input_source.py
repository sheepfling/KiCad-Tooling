"""Control findings retain compact source rows and validate saved projections."""

from __future__ import annotations

import json

import pytest

from kicad_tooling.hwrepo.control_candidate_report_source_models import (
    ControlCandidateReportSourceScan,
    OpenOutputBiasGapReportSource,
)
from kicad_tooling.hwrepo.control_candidate_report_source_projection import (
    CONTROL_CANDIDATE_RULE_IDS,
    capture_control_candidate_report_source_scan,
    control_candidates_from_report_source_scan,
)
from kicad_tooling.hwrepo.control_input_models import (
    ControlInputBiasHeuristicCoverage,
    ControlInputBiasHeuristicEntry,
)
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_control_candidates import scan_control_candidates
from kicad_tooling.hwrepo.design_lint_control_inputs import ControlCandidateInputs
from kicad_tooling.hwrepo.design_lint_finding_identity import finding_fingerprint
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.design_lint_open_output_candidate_evidence import (
    OpenOutputBiasGapCandidateSource,
    open_output_bias_candidate_from_source_evidence,
)
from kicad_tooling.hwrepo.design_lint_report_control_candidate_validation import (
    ControlCandidateReportValidationInput,
    validate_control_candidate_report_sources,
)
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_types import Candidate
from kicad_tooling.hwrepo.electrical_contract_source_binding import (
    ElectricalContractSourceIdentity,
)
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from tests.design_lint_fixtures import coach, control_input_pins, policy_without_i2c_map_prompt

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.evidence_lint,
    pytest.mark.power_lint,
]

_NETLIST_SHA256 = "a" * 64
_CONTRACT_SHA256 = "b" * 64
_CONTRACT_PATH = "projects/synthetic/control-inputs.json"


def _netlist_with_all_control_candidate_families() -> NetlistContract:
    base = control_input_pins(connected=True, visible_bias=False)
    components = dict(base.components)
    components.update(
        {
            "U2": ComponentContract(value="Synthetic open output", footprint=""),
            "U3": ComponentContract(value="Synthetic input", footprint=""),
        }
    )
    nets = dict(base.nets)
    nets.update(
        {
            "unconnected-(U1-RESET2-Pad14)": ("U1.14",),
            "ALERT_N": ("U2.1", "U3.1"),
            "+3V3": (),
            "GND": (),
        }
    )
    component_symbols = dict(base.component_symbols)
    component_symbols.update({"U2": "Synthetic:OpenOutput", "U3": "Synthetic:Input"})
    component_pin_numbers = dict(base.component_pin_numbers)
    component_pin_numbers.update(
        {"U1": (*component_pin_numbers["U1"], "14"), "U2": ("1",), "U3": ("1",)}
    )
    pin_functions = dict(base.pin_functions)
    pin_functions.update({"U1.14": "RESET", "U2.1": "ALERT_N", "U3.1": "ALERT_N"})
    pin_electrical_types = dict(base.pin_electrical_types)
    pin_electrical_types.update({"U1.14": "input", "U2.1": "open_collector", "U3.1": "input"})
    return NetlistContract(
        components=components,
        nets=nets,
        dnp_components=base.dnp_components,
        component_symbols=component_symbols,
        component_pin_numbers=component_pin_numbers,
        pin_functions=pin_functions,
        pin_electrical_types=pin_electrical_types,
    )


def _coverage() -> ControlInputBiasHeuristicCoverage:
    return ControlInputBiasHeuristicCoverage(
        status="NOT_CONFIGURED",
        netlist_sha256=_NETLIST_SHA256,
    )


def _candidates(
    observed: NetlistContract,
    coverage: ControlInputBiasHeuristicCoverage | None = None,
) -> tuple[Candidate, ...]:
    result = scan_control_candidates(
        ControlCandidateInputs.from_legacy_arguments(
            observed,
            _coverage() if coverage is None else coverage,
            netlist_sha256=_NETLIST_SHA256,
        )
    )
    return result.candidates


def _findings(candidates: tuple[Candidate, ...]) -> tuple[DesignLintFinding, ...]:
    return tuple(
        DesignLintFinding(
            rule_id=candidate.rule_id,
            fingerprint=finding_fingerprint(
                rule_id=candidate.rule_id,
                subject=candidate.subject,
                evidence=candidate.evidence,
            ),
            subject=candidate.subject,
            message=candidate.message,
            evidence=candidate.evidence,
            mode="review",
            disposition="OPEN",
        )
        for candidate in candidates
    )


def test_control_candidate_source_rows_round_trip_and_reproject() -> None:
    candidates = _candidates(_netlist_with_all_control_candidate_families())
    coverage = _coverage()
    scan = capture_control_candidate_report_source_scan(
        candidates,
        coverage,
        _NETLIST_SHA256,
    )

    restored = ControlCandidateReportSourceScan.model_validate_json(scan.model_dump_json())
    assert restored == scan
    assert {row.kind for row in restored.candidates} == {
        "unconnected_control_input",
        "connected_control_bias_gap",
    }
    restored_candidates = control_candidates_from_report_source_scan(restored)
    validate_control_candidate_report_sources(
        ControlCandidateReportValidationInput(
            findings=_findings(candidates),
            source_scan=restored,
            coverage=coverage,
            report_netlist_sha256=_NETLIST_SHA256,
            require_source_scan=True,
            findings_complete=True,
        )
    )
    assert tuple(
        (item.rule_id, item.subject, item.message, item.evidence) for item in restored_candidates
    ) == tuple((item.rule_id, item.subject, item.message, item.evidence) for item in candidates)
    assert {item.rule_id for item in candidates} <= CONTROL_CANDIDATE_RULE_IDS
    serialized = scan.model_dump(mode="json")
    assert all("observed" not in json.dumps(row) for row in serialized["candidates"])


def test_schema57_legacy_open_output_source_rows_remain_readable() -> None:
    evidence = OpenOutputBiasGapCandidateSource(
        net="ALERT_N",
        bias="pull_up",
        output_pins=("U2.1",),
        input_pins=("U3.1",),
        visible_resistors=(),
    )
    scan = ControlCandidateReportSourceScan(
        netlist_sha256=_NETLIST_SHA256,
        contract_source_path=None,
        contract_source_sha256=None,
        candidates=(OpenOutputBiasGapReportSource(kind="open_output_bias_gap", evidence=evidence),),
    )
    candidate = open_output_bias_candidate_from_source_evidence(evidence)
    coverage = _coverage()

    validate_control_candidate_report_sources(
        ControlCandidateReportValidationInput(
            findings=_findings((candidate,)),
            source_scan=scan,
            coverage=coverage,
            report_netlist_sha256=_NETLIST_SHA256,
            require_source_scan=True,
            findings_complete=True,
            schema_version="57",
        )
    )


def test_schema_37_retains_control_sources_and_schema_35_remains_readable() -> None:
    report = evaluate(
        "synthetic-control-candidate-source",
        coach(_netlist_with_all_control_candidate_families(), _NETLIST_SHA256),
        policy_without_i2c_map_prompt(),
    )

    assert report.schema_version == "60"
    assert report.control_candidate_source_scan is not None
    assert len(report.control_candidate_source_scan.candidates) >= 3
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report

    payload = json.loads(report.model_dump_json())
    del payload["control_candidate_source_scan"]
    with pytest.raises(ValueError, match="Design-lint schema v36 requires control candidate"):
        DesignLintReport.model_validate_json(json.dumps(payload))

    payload["schema_version"] = "35"
    payload.pop("protocol_candidate_source_scan", None)
    legacy = DesignLintReport.model_validate_json(json.dumps(payload))
    assert legacy.schema_version == "35"
    assert legacy.control_candidate_source_scan is None


def test_control_report_rejects_source_drift_and_preserves_coverage_context() -> None:
    netlist = _netlist_with_all_control_candidate_families()
    candidates = _candidates(netlist)
    coverage = _coverage()
    scan = capture_control_candidate_report_source_scan(candidates, coverage, _NETLIST_SHA256)
    payload = json.loads(scan.model_dump_json())
    unconnected_row = next(
        row for row in payload["candidates"] if row["kind"] == "unconnected_control_input"
    )
    unconnected_row["evidence"]["function"] = "DRIFTED"
    drifted = ControlCandidateReportSourceScan.model_validate_json(json.dumps(payload))

    with pytest.raises(ValueError, match="Control findings must match retained typed source rows"):
        validate_control_candidate_report_sources(
            ControlCandidateReportValidationInput(
                findings=_findings(candidates),
                source_scan=drifted,
                coverage=coverage,
                report_netlist_sha256=_NETLIST_SHA256,
                require_source_scan=True,
                findings_complete=True,
            )
        )

    covered = ControlInputBiasHeuristicCoverage(
        status="COMPLETE",
        source_path=_CONTRACT_PATH,
        source_sha256=_CONTRACT_SHA256,
        netlist_sha256=_NETLIST_SHA256,
        entries=(
            ControlInputBiasHeuristicEntry(
                net="RESET_LINE",
                control_pins=("U1.1", "U1.8", "U1.10", "U1.13"),
                signal_id="reset-line",
                bias_mode="internal",
                bias_basis="Reviewed internal bias",
                status="COVERED",
            ),
        ),
    )
    stale_candidates = _candidates(netlist, covered)
    assert any(
        candidate.rule_id == "control.connected_control_input_without_visible_bias"
        for candidate in stale_candidates
    )
    stale_scan = capture_control_candidate_report_source_scan(
        stale_candidates,
        covered,
        _NETLIST_SHA256,
    )
    validate_control_candidate_report_sources(
        ControlCandidateReportValidationInput(
            findings=_findings(stale_candidates),
            source_scan=stale_scan,
            coverage=covered,
            report_netlist_sha256=_NETLIST_SHA256,
            require_source_scan=True,
            findings_complete=True,
        )
    )

    current_result = scan_control_candidates(
        ControlCandidateInputs(
            observed=netlist,
            input_bias_coverage=covered,
            netlist_sha256=_NETLIST_SHA256,
            electrical_contract_source_identity=ElectricalContractSourceIdentity(
                path=_CONTRACT_PATH,
                sha256=_CONTRACT_SHA256,
            ),
        )
    )
    assert not any(
        candidate.rule_id == "control.connected_control_input_without_visible_bias"
        and candidate.evidence["net"] == ("RESET_LINE",)
        for candidate in current_result.candidates
    )
    current_scan = capture_control_candidate_report_source_scan(
        current_result.candidates,
        covered,
        _NETLIST_SHA256,
    )
    validate_control_candidate_report_sources(
        ControlCandidateReportValidationInput(
            findings=_findings(current_result.candidates),
            source_scan=current_scan,
            coverage=covered,
            report_netlist_sha256=_NETLIST_SHA256,
            require_source_scan=True,
            findings_complete=True,
        )
    )
