"""Typed base requests for synthetic design-lint evaluator regressions."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from kicad_tooling.hwrepo.connector_coverage_models import ConnectorCoverageReport
from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint_component_coverage import ComponentMapCoverageInputs
from kicad_tooling.hwrepo.design_lint_evaluation_types import DesignLintEvaluationRequest
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.interface_catalog_models import InterfaceCatalogSourceIdentity

SYNTHETIC_CONNECTOR_NETLIST_SHA256 = "a" * 64
SYNTHETIC_CONNECTOR_INTERFACE_CATALOG_PATH = (
    "tests/fixtures/design_lint/generic_connector_interfaces.json"
)
SYNTHETIC_CONNECTOR_INTERFACE_CATALOG_SOURCE = InterfaceCatalogSourceIdentity(
    path=SYNTHETIC_CONNECTOR_INTERFACE_CATALOG_PATH,
    sha256=digest(
        Path(__file__).resolve().parent
        / "fixtures"
        / "design_lint"
        / "generic_connector_interfaces.json"
    ),
)


def empty_design_lint_evaluation_request(
    project_id: str,
    coach: ContractCoachReport,
    policy: DesignLintPolicy,
) -> DesignLintEvaluationRequest:
    """Return a base typed request whose optional evidence can be replaced per case."""
    return DesignLintEvaluationRequest(
        project_id=project_id,
        coach=coach,
        policy=policy,
        component_map_coverage=ComponentMapCoverageInputs(),
    )


def connector_coverage_evaluation_request(
    project_id: str,
    coach: ContractCoachReport,
    policy: DesignLintPolicy,
    connector_coverage: ConnectorCoverageReport | None,
) -> DesignLintEvaluationRequest:
    """Build a typed request with the independent synthetic catalog identity."""
    request = empty_design_lint_evaluation_request(project_id, coach, policy)
    return replace(
        request,
        component_map_coverage=ComponentMapCoverageInputs(
            connector_coverage=connector_coverage,
        ),
        current_interface_catalog_source_identity=SYNTHETIC_CONNECTOR_INTERFACE_CATALOG_SOURCE,
    )
