"""Typed request boundary and source identity for component-map coverage."""

from __future__ import annotations

from dataclasses import fields
from inspect import signature
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo.connector_coverage_models import (
    ConnectorCoverageEntry,
    ConnectorCoverageReport,
)
from kicad_tooling.hwrepo.connector_return_distribution_models import (
    ConnectorReturnDistributionCoverageReport,
)
from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint import (
    DesignLintEvaluationRequest,
    evaluate,
    evaluate_request,
)
from kicad_tooling.hwrepo.design_lint_component_coverage import (
    ComponentMapCoverageInputs,
    ComponentMapCoverageRequest,
    resolve_component_map_coverage,
    resolve_connector_coverage_binding,
)
from kicad_tooling.hwrepo.design_lint_evaluation_types import (
    DesignLintEvaluationRequest as OwnedDesignLintEvaluationRequest,
)
from kicad_tooling.hwrepo.design_lint_evaluator import evaluate_request as owned_evaluate_request
from kicad_tooling.hwrepo.interface_catalog_models import InterfaceCatalogSourceIdentity
from kicad_tooling.hwrepo.models import DesignLintPolicy, NetlistContract

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
    pytest.mark.architecture,
]

_CURRENT_NETLIST = "a" * 64
_STALE_NETLIST = "b" * 64
_CURRENT_CATALOG = "c" * 64
_STALE_CATALOG = "d" * 64
_CURRENT_CATALOG_PATH = "projects/synthetic/catalogs/interfaces.json"
_STALE_CATALOG_PATH = "projects/old/catalogs/interfaces.json"
_CURRENT_MANIFEST = "e" * 64
_STALE_MANIFEST = "f" * 64


def _request(inputs: ComponentMapCoverageInputs | None = None) -> ComponentMapCoverageRequest:
    return ComponentMapCoverageRequest(
        policy=DesignLintPolicy(),
        observed=NetlistContract(components={}, nets={}),
        netlist_sha256=_CURRENT_NETLIST,
        inputs=inputs if inputs is not None else ComponentMapCoverageInputs(),
    )


def _catalog_bound_coverage() -> ConnectorCoverageReport:
    return ConnectorCoverageReport(
        status="COMPLETE",
        scope="Synthetic catalog-backed connector review",
        netlist_sha256=_CURRENT_NETLIST,
        inventory_review_basis="Synthetic independent inventory review",
        project_interfaces=("SYNTHETIC-INTERFACE",),
        interface_catalog_path=_CURRENT_CATALOG_PATH,
        interface_catalog_sha256=_CURRENT_CATALOG,
        entries=(
            ConnectorCoverageEntry(
                reference="J1",
                status="STALE",
                interface_id="SYNTHETIC-INTERFACE",
            ),
        ),
    )


def test_no_authored_or_supplied_component_map_is_explicitly_not_requested() -> None:
    coverage = resolve_component_map_coverage(_request())

    assert {
        coverage.i2c_address.status,
        coverage.crystal_network.status,
        coverage.regulator_feedback.status,
        coverage.rc_filter.status,
        coverage.connector_return_distribution.status,
    } == {"NOT_REQUESTED"}


def test_legacy_evaluator_coverage_arguments_enter_through_the_typed_group() -> None:
    request_fields = {field.name for field in fields(DesignLintEvaluationRequest)}
    legacy_coverage_fields = {
        "connector_coverage",
        "i2c_address_coverage",
        "crystal_network_coverage",
        "regulator_feedback_coverage",
        "rc_filter_coverage",
        "connector_return_distribution_coverage",
    }

    assert "component_map_coverage" in request_fields
    assert request_fields.isdisjoint(legacy_coverage_fields)
    assert (
        get_type_hints(DesignLintEvaluationRequest)["component_map_coverage"]
        is ComponentMapCoverageInputs
    )
    assert legacy_coverage_fields <= set(signature(evaluate).parameters)
    assert "current_interface_catalog_source_identity" in request_fields
    assert DesignLintEvaluationRequest is OwnedDesignLintEvaluationRequest
    assert evaluate_request is owned_evaluate_request
    assert (
        get_type_hints(DesignLintEvaluationRequest)["current_interface_catalog_source_identity"]
        == InterfaceCatalogSourceIdentity | None
    )
    assert "current_interface_catalog_source_identity" not in signature(evaluate).parameters


def test_stale_connector_coverage_is_blocked_and_keeps_its_original_source() -> None:
    original = ConnectorCoverageReport(
        status="INCOMPLETE",
        scope="Synthetic connector inventory",
        netlist_sha256=_STALE_NETLIST,
        entries=(ConnectorCoverageEntry(reference="J1", status="STALE"),),
    )

    blocked = resolve_connector_coverage_binding(original, _CURRENT_NETLIST)

    assert blocked is not None
    assert blocked.status == "BLOCKED"
    assert blocked.netlist_sha256 == _STALE_NETLIST
    assert blocked.entries == ()
    assert blocked.issue is not None


def test_connector_coverage_binding_blocks_unbound_reports_when_source_is_known() -> None:
    current = ConnectorCoverageReport(
        status="INCOMPLETE",
        scope="Synthetic connector inventory",
        netlist_sha256=_CURRENT_NETLIST,
    )
    legacy = ConnectorCoverageReport(
        status="INCOMPLETE",
        scope="Legacy synthetic connector inventory",
        entries=(ConnectorCoverageEntry(reference="J1", status="STALE"),),
    )

    assert resolve_connector_coverage_binding(current, _CURRENT_NETLIST) is current
    assert resolve_connector_coverage_binding(legacy, None) is legacy
    blocked = resolve_connector_coverage_binding(legacy, _CURRENT_NETLIST)
    assert blocked is not None
    assert blocked.status == "BLOCKED"
    assert blocked.netlist_sha256 is None
    assert blocked.entries == ()
    assert blocked.issue is not None


def test_evaluator_blocks_stale_connector_report_before_candidate_scanning() -> None:
    stale = ConnectorCoverageReport(
        status="INCOMPLETE",
        scope="Synthetic connector inventory",
        netlist_sha256=_STALE_NETLIST,
        entries=(ConnectorCoverageEntry(reference="J1", status="STALE"),),
    )
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic",
        netlist_sha256=_CURRENT_NETLIST,
        observed=NetlistContract(components={}, nets={}),
    )

    report = evaluate(
        "synthetic",
        coach,
        DesignLintPolicy(),
        connector_coverage=stale,
    )

    assert report.status == "BLOCKED"
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "BLOCKED"
    assert report.connector_coverage.netlist_sha256 == _STALE_NETLIST
    assert report.connector_coverage.entries == ()
    assert any("Recreate connector coverage" in action for action in report.next_actions)


def test_evaluator_blocks_legacy_unbound_connector_coverage() -> None:
    unbound = ConnectorCoverageReport(
        status="INCOMPLETE",
        scope="Legacy synthetic connector inventory",
        entries=(ConnectorCoverageEntry(reference="J1", status="STALE"),),
    )
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic",
        netlist_sha256=_CURRENT_NETLIST,
        observed=NetlistContract(components={}, nets={}),
    )

    report = evaluate(
        "synthetic",
        coach,
        DesignLintPolicy(),
        connector_coverage=unbound,
    )

    assert report.status == "BLOCKED"
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "BLOCKED"
    assert report.connector_coverage.netlist_sha256 is None
    assert report.connector_coverage.entries == ()


def test_stale_interface_catalog_is_blocked_without_rebinding_its_identity() -> None:
    coverage = resolve_component_map_coverage(
        _request(
            ComponentMapCoverageInputs(
                connector_coverage=ConnectorCoverageReport(
                    status="COMPLETE",
                    scope="Synthetic interface scope",
                    inventory_review_basis="Synthetic independent review",
                    interface_catalog_sha256=_CURRENT_CATALOG,
                ),
                connector_return_distribution_coverage=ConnectorReturnDistributionCoverageReport(
                    status="COMPLETE",
                    map_sha256="e" * 64,
                    netlist_sha256=_CURRENT_NETLIST,
                    interface_catalog_sha256=_STALE_CATALOG,
                ),
            ),
        )
    )

    blocked = coverage.connector_return_distribution
    assert blocked.status == "BLOCKED"
    assert blocked.netlist_sha256 == _CURRENT_NETLIST
    assert blocked.interface_catalog_sha256 == _STALE_CATALOG
    assert blocked.entries == ()


@pytest.mark.parametrize(
    ("current_identity", "issue_text"),
    (
        (None, "identity is unavailable"),
        (
            InterfaceCatalogSourceIdentity(
                path=_CURRENT_CATALOG_PATH,
                sha256=_STALE_CATALOG,
            ),
            "current interface catalog",
        ),
        (
            InterfaceCatalogSourceIdentity(
                path=_STALE_CATALOG_PATH,
                sha256=_CURRENT_CATALOG,
            ),
            "current interface catalog",
        ),
    ),
)
def test_catalog_backed_connector_coverage_requires_exact_current_identity(
    current_identity: InterfaceCatalogSourceIdentity | None,
    issue_text: str,
) -> None:
    blocked = resolve_connector_coverage_binding(
        _catalog_bound_coverage(),
        _CURRENT_NETLIST,
        current_identity,
    )

    assert blocked is not None
    assert blocked.status == "BLOCKED"
    assert blocked.interface_catalog_path == _CURRENT_CATALOG_PATH
    assert blocked.interface_catalog_sha256 == _CURRENT_CATALOG
    assert blocked.entries == ()
    assert blocked.issue is not None and issue_text in blocked.issue


def test_current_catalog_backed_connector_coverage_is_admitted() -> None:
    coverage = _catalog_bound_coverage()

    resolved = resolve_connector_coverage_binding(
        coverage,
        _CURRENT_NETLIST,
        InterfaceCatalogSourceIdentity(
            path=_CURRENT_CATALOG_PATH,
            sha256=_CURRENT_CATALOG,
        ),
    )

    assert resolved is coverage


def test_evaluator_requires_catalog_identity_for_catalog_backed_coverage() -> None:
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic",
        netlist_sha256=_CURRENT_NETLIST,
        observed=NetlistContract(components={}, nets={}),
    )
    coverage = _catalog_bound_coverage()

    unbound = evaluate(
        "synthetic",
        coach,
        DesignLintPolicy(),
        connector_coverage=coverage,
    )
    assert unbound.connector_coverage is not None
    assert unbound.connector_coverage.status == "BLOCKED"
    assert unbound.connector_coverage.entries == ()

    bound = evaluate_request(
        DesignLintEvaluationRequest(
            project_id="synthetic",
            coach=coach,
            policy=DesignLintPolicy(),
            component_map_coverage=ComponentMapCoverageInputs(connector_coverage=coverage),
            current_interface_catalog_source_identity=InterfaceCatalogSourceIdentity(
                path=_CURRENT_CATALOG_PATH,
                sha256=_CURRENT_CATALOG,
            ),
        ),
    )
    assert bound.connector_coverage is not None
    assert bound.connector_coverage.status == "COMPLETE"
