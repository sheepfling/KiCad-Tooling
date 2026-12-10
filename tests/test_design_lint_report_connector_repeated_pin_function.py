"""Bind repeated connector-pin findings to their report-retained source rows."""

from __future__ import annotations

import hashlib
import json

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate as evaluate_connector_coverage
from kicad_tooling.hwrepo.contracts import model_json_bytes
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.interface_catalog_models import InterfaceCatalogSourceIdentity
from kicad_tooling.hwrepo.models import (
    ContractCoachReport,
    DesignLintPolicy,
    DesignLintReport,
    NetlistContract,
)
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.connector_coverage import (
    connector_return_role_catalog,
    connector_return_role_netlist,
    connector_return_role_reviews,
    inventory_review,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.evidence_lint]

RULE_ID = "connector.repeated_pin_function"


def _report() -> DesignLintReport:
    observed = NetlistContract(
        components={},
        nets={"DATA_A": ("J1.1",), "DATA_B": ("J2.1",)},
        component_symbols={"J1": "Synthetic:Port", "J2": "Synthetic:Port"},
        pin_functions={"J1.1": "DATA", "J2.1": "DATA"},
    )
    return evaluate(
        "synthetic-repeated-connector-pin-report",
        coach(observed),
        DesignLintPolicy(),
    )


def _reviewed_return_report() -> DesignLintReport:
    observed = connector_return_role_netlist()
    netlist_sha256 = hashlib.sha256(model_json_bytes(observed)).hexdigest()
    catalog_sha256 = "b" * 64
    coverage = evaluate_connector_coverage(
        observed,
        ("usb-interface", "serial-interface"),
        connector_return_role_reviews(),
        interfaces=connector_return_role_catalog(),
        interface_catalog_path="catalog/interfaces.json",
        interface_catalog_sha256=catalog_sha256,
        inventory_review=inventory_review(),
        netlist_sha256=netlist_sha256,
    )
    return evaluate(
        "synthetic-reviewed-return-source-report",
        ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic-reviewed-return-source-report",
            observed=observed,
            netlist_sha256=netlist_sha256,
        ),
        DesignLintPolicy(),
        connector_coverage=coverage,
        current_interface_catalog_source_identity=InterfaceCatalogSourceIdentity(
            path="catalog/interfaces.json",
            sha256=catalog_sha256,
        ),
    )


def test_schema_28_retains_and_roundtrips_repeated_pin_source_rows() -> None:
    report = _report()

    assert report.schema_version == "60"
    coverage = report.connector_peer_pin_coverage
    assert coverage is not None
    sources = coverage.repeated_function_candidate_sources
    assert sources is not None
    assert len(sources) == coverage.repeated_function_finding_count == 1
    source = sources[0]
    assert source.group.symbol == "Synthetic:Port"
    assert source.group.function == "DATA"
    assert source.group.pins == {"J1.1": ("DATA_A",), "J2.1": ("DATA_B",)}
    assert tuple((item.pin, item.function) for item in source.native_pin_functions) == (
        ("J1.1", "DATA"),
        ("J2.1", "DATA"),
    )
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


def test_same_count_cannot_hide_changed_pin_assignments() -> None:
    payload = _report().model_dump(mode="json")
    group = payload["connector_peer_pin_coverage"]["repeated_function_candidate_sources"][0][
        "group"
    ]
    group["pins"]["J2.1"] = ["OTHER_NET"]

    with pytest.raises(
        ValueError,
        match="Repeated connector-pin findings must match retained candidate source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_source_rows_restore_project_reviewed_return_role_evidence() -> None:
    report = _reviewed_return_report()
    coverage = report.connector_peer_pin_coverage
    assert coverage is not None
    sources = coverage.repeated_function_candidate_sources
    assert sources is not None
    source = next(item for item in sources if item.group.function == "ground/return")
    assert source.reviewed_return_pins == ("J1.3", "J2.3")
    assert tuple(item.function for item in source.native_pin_functions) == ("GND", "Pin_3")

    finding = next(item for item in report.findings if item.rule_id == RULE_ID)
    assert finding.evidence["role_classification_sources"] == (
        "J1.3: project interface catalog role=return; native symbol function=GND",
        "J2.3: project interface catalog role=return; native symbol function=Pin_3",
    )
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


def test_same_count_cannot_hide_a_changed_finding_message() -> None:
    payload = _report().model_dump(mode="json")
    finding = next(item for item in payload["findings"] if item["rule_id"] == RULE_ID)
    finding["message"] += " altered"

    with pytest.raises(
        ValueError,
        match="Repeated connector-pin findings must match retained candidate source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_schema_27_requires_sources_while_schema_26_keeps_count_compatibility() -> None:
    payload = _report().model_dump(mode="json")
    coverage = payload["connector_peer_pin_coverage"]
    coverage["repeated_function_candidate_sources"] = None

    with pytest.raises(
        ValueError,
        match="Design-lint schema v27 requires repeated connector-pin source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))

    legacy = _report().model_dump(mode="json")
    legacy["schema_version"] = "26"
    legacy.pop("protocol_candidate_source_scan", None)
    legacy["connector_peer_pin_coverage"].pop("repeated_function_candidate_sources")
    restored = DesignLintReport.model_validate_json(json.dumps(legacy))

    assert restored.schema_version == "26"
    assert restored.connector_peer_pin_coverage is not None
    assert restored.connector_peer_pin_coverage.repeated_function_candidate_sources is None
