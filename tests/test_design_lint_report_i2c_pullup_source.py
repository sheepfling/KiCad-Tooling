"""Current I2C pull-up reports preserve replayable candidate source facts."""

from __future__ import annotations

import json

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_finding_identity import finding_fingerprint
from kicad_tooling.hwrepo.design_lint_i2c_pullup_candidate_evidence import (
    i2c_pullup_candidate_from_source_evidence,
)
from kicad_tooling.hwrepo.design_lint_i2c_pullup_report_source_projection import (
    capture_i2c_pullup_candidate_report_source_scan,
    i2c_pullup_candidates_from_report_source_scan,
)
from kicad_tooling.hwrepo.design_lint_report_i2c_pullup_validation import (
    I2cPullupCandidateReportValidationInput,
    validate_i2c_pullup_candidate_report_sources,
)
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.finding_evidence import freeze_finding_evidence
from kicad_tooling.hwrepo.i2c_pullup_heuristics import (
    I2cLowEquivalentLineEvidence,
    I2cLowEquivalentResistanceObservation,
    I2cMultiplePullupRailFamilies,
    I2cPullupGap,
)
from kicad_tooling.hwrepo.i2c_pullup_models import I2cPullupHeuristicCoverage
from kicad_tooling.hwrepo.i2c_pullup_report_source_models import (
    I2cPullupCandidateReportSourceScan,
)
from kicad_tooling.hwrepo.i2c_pullup_voltage_models import I2cPullupVoltageCoverageEntry
from kicad_tooling.hwrepo.models import DesignLintFinding
from kicad_tooling.hwrepo.resistor_paths import VisibleResistorPath
from tests.design_lint_fixtures import coach, i2c_netlist, policy_without_i2c_map_prompt

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
]

_NETLIST_SHA256 = "a" * 64


def _source_candidates():
    low_path = VisibleResistorPath(
        references=("R1", "R2"),
        resistance_ohms=500.0,
        rail_net="+3V3",
    )
    sources = (
        I2cPullupGap(
            sda_net="I2C_SDA",
            scl_net="I2C_SCL",
            sda_pins=("U1.1",),
            scl_pins=("U1.2",),
            missing_lines=("SDA", "SCL"),
        ),
        I2cLowEquivalentResistanceObservation(
            sda_net="I2C_SDA",
            scl_net="I2C_SCL",
            sda_pins=("U1.1",),
            scl_pins=("U1.2",),
            lines=(
                I2cLowEquivalentLineEvidence(
                    line="SDA",
                    pullup_paths=(low_path,),
                    equivalent_resistance_ohms=500.0,
                ),
            ),
        ),
        I2cMultiplePullupRailFamilies(
            sda_net="I2C_SDA",
            scl_net="I2C_SCL",
            pins=("U1.1", "U1.2"),
            rail_families=("3v3", "5v"),
            pullup_paths=("R1 -> +3V3", "R2 -> +5V"),
        ),
        I2cPullupVoltageCoverageEntry(
            status="OPEN",
            bus_id=None,
            sda_net="I2C_SDA",
            scl_net="I2C_SCL",
            line="SDA",
            signal_net="I2C_SDA",
            pullup_rails=("+3V3",),
            endpoint_pins=("U1.1",),
            covered_input_pins=(),
            missing_input_pins=("U1.1",),
            issues=("No exact input limit was supplied.",),
        ),
    )
    return tuple(i2c_pullup_candidate_from_source_evidence(item) for item in sources)


def _findings(candidates) -> tuple[DesignLintFinding, ...]:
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


def test_all_i2c_pullup_candidate_sources_round_trip_and_reproject() -> None:
    coverage = I2cPullupHeuristicCoverage(
        source_path="projects/synthetic/electrical.json",
        source_sha256="b" * 64,
        netlist_sha256=_NETLIST_SHA256,
    )
    candidates = _source_candidates()
    source_scan = capture_i2c_pullup_candidate_report_source_scan(
        candidates,
        coverage,
        _NETLIST_SHA256,
    )

    restored = I2cPullupCandidateReportSourceScan.model_validate_json(source_scan.model_dump_json())
    assert restored == source_scan
    assert tuple(type(item).__name__ for item in restored.candidates) == (
        "I2cPullupGapReportSource",
        "I2cLowEquivalentResistanceReportSource",
        "I2cMultiplePullupRailFamiliesReportSource",
        "I2cPullupVoltageCoverageReportSource",
    )
    assert i2c_pullup_candidates_from_report_source_scan(restored) == candidates
    validate_i2c_pullup_candidate_report_sources(
        I2cPullupCandidateReportValidationInput(
            findings=_findings(candidates),
            source_scan=restored,
            coverage=coverage,
            report_netlist_sha256=_NETLIST_SHA256,
            require_source_scan=True,
            findings_complete=True,
        )
    )


def _report() -> DesignLintReport:
    return evaluate(
        "synthetic-i2c-report-source",
        coach(i2c_netlist()),
        policy_without_i2c_map_prompt(),
    )


def test_schema_35_report_retains_i2c_pullup_source_scan() -> None:
    report = _report()

    assert report.schema_version == "60"
    assert report.i2c_pullup_candidate_scan is not None
    assert len(report.i2c_pullup_candidate_scan.candidates) == 1
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


def test_schema_35_requires_i2c_sources_and_schema_34_remains_readable() -> None:
    payload = json.loads(_report().model_dump_json())
    del payload["i2c_pullup_candidate_scan"]

    with pytest.raises(
        ValueError,
        match="Design-lint schema v35 requires I2C pull-up candidate source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))

    payload["schema_version"] = "34"
    payload.pop("protocol_candidate_source_scan", None)
    legacy = DesignLintReport.model_validate_json(json.dumps(payload))
    assert legacy.schema_version == "34"
    assert legacy.i2c_pullup_candidate_scan is None


def test_report_rejects_i2c_scan_with_a_different_netlist_or_contract_source() -> None:
    for field, value, message in (
        ("netlist_sha256", "c" * 64, "must match the report netlist"),
        (
            "contract_source_sha256",
            "c" * 64,
            "must match retained contract source identity",
        ),
    ):
        payload = json.loads(_report().model_dump_json())
        payload["i2c_pullup_candidate_scan"][field] = value
        if field == "contract_source_sha256":
            payload["i2c_pullup_candidate_scan"]["contract_source_path"] = (
                "projects/synthetic/changed-electrical.json"
            )
        with pytest.raises(ValueError, match=message):
            DesignLintReport.model_validate_json(json.dumps(payload))


def test_recomputed_fingerprint_cannot_hide_i2c_finding_evidence_drift() -> None:
    payload = json.loads(_report().model_dump_json())
    finding = next(
        item for item in payload["findings"] if item["rule_id"] == "bus.i2c_missing_pullup"
    )
    evidence = dict(
        freeze_finding_evidence({key: tuple(values) for key, values in finding["evidence"].items()})
    )
    evidence["missing_pullups"] = ("SDA",)
    finding["evidence"] = {key: list(values) for key, values in evidence.items()}
    finding["fingerprint"] = finding_fingerprint(
        rule_id=finding["rule_id"],
        subject=finding["subject"],
        evidence=freeze_finding_evidence(evidence),
    )

    with pytest.raises(
        ValueError,
        match="I2C pull-up findings must match retained typed source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))
