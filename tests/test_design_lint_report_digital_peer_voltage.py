"""Report validation binds digital-peer voltage findings to retained source rows."""

from __future__ import annotations

import json

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_finding_identity import finding_fingerprint
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.design_lint_fixtures import coach, spi_peer_voltage_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
]


def _report() -> DesignLintReport:
    return evaluate(
        "digital-peer-voltage-report-binding",
        coach(spi_peer_voltage_netlist()),
        DesignLintPolicy(),
    )


def test_current_report_retains_source_rows_and_round_trips() -> None:
    report = _report()
    spi_coverage = next(
        item
        for item in report.digital_peer_voltage_coverage
        if item.rule_id == "bus.spi_peer_voltage_review"
    )

    assert report.schema_version == "60"
    assert spi_coverage.candidate_group_count == 1
    assert spi_coverage.candidate_sources is not None
    assert len(spi_coverage.candidate_sources) == 1
    source = spi_coverage.candidate_sources[0]
    assert source.peer.output_reference == "U1"
    assert source.peer.input_reference == "U2"
    assert source.peer.output_rail.label_value == "5 V"
    assert source.peer.input_rail.label_value == "3.3 V"
    assert source.peer.links
    restored = DesignLintReport.model_validate_json(report.model_dump_json())
    assert restored == report


def test_report_rejects_changed_evidence_even_when_fingerprint_is_consistent() -> None:
    report = _report()
    finding_index = next(
        index
        for index, finding in enumerate(report.findings)
        if finding.rule_id == "bus.spi_peer_voltage_review"
    )
    finding = report.findings[finding_index]
    evidence = dict(finding.evidence)
    evidence["output_supply_net"] = ("+12V",)
    changed_finding = finding.model_copy(
        update={
            "evidence": evidence,
            "fingerprint": finding_fingerprint(
                rule_id=finding.rule_id,
                subject=finding.subject,
                evidence=evidence,
            ),
        }
    )
    findings = list(report.findings)
    findings[finding_index] = changed_finding
    changed_report = report.model_copy(update={"findings": tuple(findings)})

    with pytest.raises(ValueError, match="Digital-peer voltage findings must match"):
        DesignLintReport.model_validate_json(changed_report.model_dump_json())


def test_report_rejects_changed_review_message_with_valid_source_count() -> None:
    report = _report()
    finding_index = next(
        index
        for index, finding in enumerate(report.findings)
        if finding.rule_id == "bus.spi_peer_voltage_review"
    )
    findings = list(report.findings)
    findings[finding_index] = findings[finding_index].model_copy(
        update={"message": "The source proves the devices are incompatible."}
    )
    changed_report = report.model_copy(update={"findings": tuple(findings)})

    with pytest.raises(ValueError, match="Digital-peer voltage findings must match"):
        DesignLintReport.model_validate_json(changed_report.model_dump_json())


def test_schema_17_and_18_require_sources_while_schema_16_keeps_count_compatibility() -> None:
    report = _report()
    for schema_version in ("17", "18"):
        current_data = json.loads(report.model_dump_json())
        current_data["schema_version"] = schema_version
        current_data.pop("protocol_candidate_source_scan", None)
        current_data["digital_peer_voltage_coverage"][0].pop("candidate_sources")
        with pytest.raises(
            ValueError, match=r"schema v17\+ requires digital-peer voltage candidate sources"
        ):
            DesignLintReport.model_validate_json(json.dumps(current_data))

    legacy_data = json.loads(report.model_dump_json())
    legacy_data["schema_version"] = "16"
    legacy_data.pop("protocol_candidate_source_scan", None)
    for item in legacy_data["digital_peer_voltage_coverage"]:
        item.pop("candidate_sources")
    restored_legacy = DesignLintReport.model_validate_json(json.dumps(legacy_data))

    assert restored_legacy.schema_version == "16"
