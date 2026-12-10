"""Guard focused typed ownership for aggregate report status."""

from __future__ import annotations

import ast
from dataclasses import fields
from inspect import signature
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo.design_lint_report_status_evidence import DesignLintStatusEvidence
from kicad_tooling.hwrepo.design_lint_report_status_validation import (
    ReportFindingStatusValidationInput,
    ReportStatusValidationInput,
    validate_report_finding_status,
    validate_report_status,
)
from tests.design_lint_report_status_support import (
    REPORT_OWNER,
    STATUS_EVIDENCE_OWNER,
    STATUS_MODELS_OWNER,
    STATUS_OWNER,
    TOOLING,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.architecture]


def test_status_validator_has_one_focused_typed_owner() -> None:
    assert len(STATUS_OWNER.read_text(encoding="utf-8").splitlines()) < 500
    assert len(STATUS_EVIDENCE_OWNER.read_text(encoding="utf-8").splitlines()) < 500
    assert len(STATUS_MODELS_OWNER.read_text(encoding="utf-8").splitlines()) < 500
    assert tuple(signature(validate_report_status).parameters) == ("inputs",)
    assert get_type_hints(validate_report_status)["inputs"] is ReportStatusValidationInput
    assert tuple(signature(validate_report_finding_status).parameters) == ("inputs",)
    assert get_type_hints(validate_report_finding_status)["inputs"] is (
        ReportFindingStatusValidationInput
    )
    assert tuple(field.name for field in fields(ReportFindingStatusValidationInput)) == (
        "status",
        "findings",
    )

    report_tree = ast.parse(
        REPORT_OWNER.read_text(encoding="utf-8"), filename=REPORT_OWNER.as_posix()
    )
    calls = [
        node
        for node in ast.walk(report_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "validate_report_status"
    ]
    assert len(calls) == 1
    assert len(calls[0].args) == 1
    assert not calls[0].keywords
    assert isinstance(calls[0].args[0], ast.Call)
    assert isinstance(calls[0].args[0].func, ast.Name)
    assert calls[0].args[0].func.id == "ReportStatusValidationInput"
    assert set(get_type_hints(ReportStatusValidationInput)) == {
        "schema_version",
        "status",
        "project_id",
        "source_hashes",
        "findings",
        "stale_ignores",
        "status_evidence",
        "status_basis",
        "issues",
    }

    assert get_type_hints(ReportStatusValidationInput)["status_evidence"] is (
        DesignLintStatusEvidence
    )


def test_every_production_report_route_emits_typed_status_basis() -> None:
    sites: list[tuple[str, int]] = []
    current_schema_routes = 0
    dynamic_schema_routes = 0
    schema_constant_names = {
        "CURRENT_DESIGN_LINT_REPORT_SCHEMA_VERSION",
        "PCB_DRC_GLOBAL_SEVERITY_REPORT_SCHEMA_VERSION",
        "PCB_DRU_RULE_REPORT_SCHEMA_VERSION",
        "PCB_DRC_EXCLUSION_REPORT_SCHEMA_VERSION",
    }

    def validate_schema_expression(expression: ast.expr) -> bool:
        """Return whether one report constructor uses a dynamically selected schema."""
        if isinstance(expression, ast.Constant):
            assert isinstance(expression.value, str) and expression.value.isdecimal()
            return False
        if isinstance(expression, ast.Name):
            if expression.id == "report_schema_version":
                return True
            assert expression.id in schema_constant_names
            return expression.id != "CURRENT_DESIGN_LINT_REPORT_SCHEMA_VERSION"
        if isinstance(expression, ast.Attribute):
            assert isinstance(expression.value, ast.Name)
            assert (expression.value.id, expression.attr) in {
                ("context", "schema_version"),
                ("request", "report_schema_version"),
            }
            return True
        if isinstance(expression, ast.IfExp):
            validate_schema_expression(expression.body)
            validate_schema_expression(expression.orelse)
            return True
        raise AssertionError(f"Unexpected report schema expression: {ast.dump(expression)}")

    for source in (TOOLING / "hwrepo").glob("*.py"):
        tree = ast.parse(source.read_text(encoding="utf-8"), filename=source.as_posix())
        for node in ast.walk(tree):
            if not (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "DesignLintReport"
            ):
                continue
            keywords = {item.arg: item.value for item in node.keywords if item.arg is not None}
            schema_version = keywords.get("schema_version")
            assert schema_version is not None
            if validate_schema_expression(schema_version):
                dynamic_schema_routes += 1
            else:
                current_schema_routes += 1
            assert "status_basis" in keywords
            sites.append((source.name, node.lineno))
    assert len(sites) == 7
    assert current_schema_routes == 1
    assert dynamic_schema_routes == 6
