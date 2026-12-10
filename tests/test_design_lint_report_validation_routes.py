"""Keep report evidence checks routed through their typed evidence groups."""

from __future__ import annotations

import ast
from collections.abc import Callable
from inspect import signature
from pathlib import Path
from typing import cast, get_type_hints

import pytest

from kicad_tooling.hwrepo import (
    design_lint_report_evidence_validation,
    design_lint_report_pcb_drc_rule_coverage_validation,
    design_lint_report_power_validation,
)
from kicad_tooling.hwrepo.design_lint_report_evidence_validation import (
    ConnectorReturnCoverageEvidence,
    HeuristicCoverageEvidence,
    NetlistCoverageEvidence,
    ReportFindingContext,
    ReportSourceIdentityEvidence,
    SourceBoundEvidenceValidationInput,
    validate_source_bound_evidence,
)
from kicad_tooling.hwrepo.design_lint_report_pcb_coverage_evidence import PcbCoverageEvidence
from kicad_tooling.hwrepo.design_lint_report_pcb_drc_rule_coverage_evidence import (
    PcbDrcRuleCoverageEvidence,
)
from kicad_tooling.hwrepo.design_lint_report_power_validation import (
    PowerReportValidationInput,
    validate_power_report_sources,
)
from kicad_tooling.hwrepo.design_lint_report_status_validation import ReportSchemaVersion

pytestmark = [pytest.mark.architecture, pytest.mark.design_lint]

_VALIDATION_SOURCE = (
    Path(__file__).resolve().parents[1]
    / "kicad_tooling/hwrepo/design_lint_report_evidence_validation.py"
)
_ROUTE_ORDER = (
    "_validate_authored_map_identity",
    "_validate_external_protection_coverage",
    "_validate_netlist_and_connector_coverage",
    "_validate_connectivity_snapshot",
    "validate_connector_scope_singleton_report_evidence_if_present",
    "_validate_pcb_inventory_coverage",
    "_validate_heuristic_coverage",
    "_validate_pcb_measurement_coverage",
    "validate_pcb_drc_rule_coverage_findings",
    "_validate_mapped_check_runs",
    "validate_power_report_sources",
    "validate_led_current_report_sources",
)


def test_source_bound_report_validator_only_dispatches_named_routes() -> None:
    tree = ast.parse(_VALIDATION_SOURCE.read_text(encoding="utf-8"))
    coordinator = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "validate_source_bound_evidence"
    )
    body = coordinator.body[1:]  # Skip the docstring.

    assert all(isinstance(statement, ast.Expr) for statement in body)
    assert all(isinstance(statement.value, ast.Call) for statement in body)
    assert tuple(statement.value.func.id for statement in body) == _ROUTE_ORDER
    assert not any(
        isinstance(node, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try))
        for node in ast.walk(coordinator)
    )


def test_report_validators_accept_the_smallest_relevant_evidence_groups() -> None:
    route_inputs = {
        "_validate_authored_map_identity": (
            "netlist_coverage",
            "connector_return",
            "component_map_identity_required",
            "external_protection_map_identity_required",
        ),
        "_validate_external_protection_coverage": (
            "coverage",
            "report_netlist_sha256",
            "finding_context",
        ),
        "_validate_netlist_and_connector_coverage": (
            "netlist_coverage",
            "connector_return",
            "report_netlist_sha256",
            "finding_context",
            "include_i2c_unmapped_findings",
            "require_i2c_unmapped_scan",
        ),
        "_validate_connectivity_snapshot": ("source",),
        "_validate_pcb_inventory_coverage": (
            "coverage",
            "report_netlist_sha256",
            "finding_context",
        ),
        "_validate_heuristic_coverage": ("coverage", "report_netlist_sha256"),
        "_validate_pcb_measurement_coverage": (
            "coverage",
            "report_netlist_sha256",
            "finding_context",
        ),
        "validate_pcb_drc_rule_coverage_findings": (
            "findings",
            "complete",
            "schema_version",
            "coverage",
        ),
        "_validate_mapped_check_runs": ("runs", "report_netlist_sha256", "finding_context"),
        "validate_power_report_sources": ("inputs",),
        "validate_led_current_report_sources": ("inputs",),
    }
    for route_name, parameter_names in route_inputs.items():
        owner = (
            design_lint_report_power_validation
            if route_name == "validate_power_report_sources"
            else (
                design_lint_report_pcb_drc_rule_coverage_validation
                if route_name == "validate_pcb_drc_rule_coverage_findings"
                else design_lint_report_evidence_validation
            )
        )
        validator = cast(Callable[..., object], getattr(owner, route_name))
        parameters = signature(validator).parameters
        assert tuple(parameters) == parameter_names
        assert SourceBoundEvidenceValidationInput not in get_type_hints(validator).values()

    assert signature(validate_source_bound_evidence).parameters.keys() == {"inputs"}
    assert get_type_hints(validate_power_report_sources)["inputs"] is PowerReportValidationInput
    input_types = get_type_hints(SourceBoundEvidenceValidationInput)
    assert input_types["source_identity"] is ReportSourceIdentityEvidence
    assert input_types["finding_context"] is ReportFindingContext
    assert get_type_hints(ReportFindingContext)["schema_version"] is ReportSchemaVersion
    assert input_types["netlist_coverage"] is NetlistCoverageEvidence
    assert input_types["connector_return"] is ConnectorReturnCoverageEvidence
    assert input_types["pcb_coverage"] is PcbCoverageEvidence
    assert input_types["pcb_drc_rule_coverage"] is PcbDrcRuleCoverageEvidence
    assert input_types["heuristic_coverage"] is HeuristicCoverageEvidence
