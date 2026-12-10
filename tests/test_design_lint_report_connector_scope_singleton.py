"""Current-schema connector scope reports retain and replay their normalized input."""

from __future__ import annotations

import json

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.interface_catalog_models import InterfaceCatalogSourceIdentity
from kicad_tooling.hwrepo.models import ContractCoachReport, DesignLintPolicy, DesignLintReport
from tests.connector_mapped_interface_support import netlist_contract_sha256
from tests.design_lint_fixtures.connector_mixed_return import (
    two_usb_one_serial_return_case,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
    pytest.mark.evidence_lint,
]

_RULE_ID = "connector.return_supply_scope_singleton"


def _report(*, isolated_scope: bool = True) -> DesignLintReport:
    return_comparison_groups = (
        {"J1": "usb-returns", "J2": "serial-return", "J3": "usb-returns"}
        if isolated_scope
        else None
    )
    observed, coverage = two_usb_one_serial_return_case(
        common_return=True,
        return_comparison_groups=return_comparison_groups,
    )
    project_id = "synthetic-connector-scope-report"
    return evaluate(
        project_id,
        ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id=project_id,
            observed=observed,
            netlist_sha256=netlist_contract_sha256(observed),
        ),
        DesignLintPolicy(),
        connector_coverage=coverage,
        current_interface_catalog_source_identity=InterfaceCatalogSourceIdentity(
            path="catalog/interfaces.json",
            sha256=str(coverage.interface_catalog_sha256),
        ),
    )


def test_schema_58_retains_scope_replay_input_and_roundtrips() -> None:
    report = _report()

    assert report.schema_version == "60"
    assert any(finding.rule_id == _RULE_ID for finding in report.findings)
    source_scan = report.connector_scope_singleton_source_scan
    assert source_scan is not None
    assert source_scan.netlist_sha256 == report.netlist_sha256
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


def test_schema_58_rejects_scope_source_edits_that_change_candidates() -> None:
    payload = _report().model_dump(mode="json")
    payload["connector_scope_singleton_source_scan"]["observed_netlist"]["nets"][
        "COMMON_RETURN"
    ] = ["J1.3", "J3.3"]

    with pytest.raises(ValueError, match="Connector scope singleton findings"):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_schema_58_requires_an_empty_scope_scan_when_coverage_has_no_candidate() -> None:
    payload = _report(isolated_scope=False).model_dump(mode="json")
    assert not any(item["rule_id"] == _RULE_ID for item in payload["findings"])
    assert payload["connector_scope_singleton_source_scan"] is not None
    payload["connector_scope_singleton_source_scan"] = None

    with pytest.raises(ValueError, match="schema v56 requires connector scope source rows"):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_schema_55_remains_readable_without_scope_replay_input() -> None:
    payload = _report().model_dump(mode="json")
    payload["schema_version"] = "55"
    payload.pop("protocol_candidate_source_scan", None)
    payload.pop("connector_scope_singleton_source_scan")

    restored = DesignLintReport.model_validate_json(json.dumps(payload))

    assert restored.schema_version == "55"
    assert any(finding.rule_id == _RULE_ID for finding in restored.findings)
