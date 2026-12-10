"""Typed request boundary and source identity for component-map coverage."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.connector_coverage_models import (
    ConnectorCoverageReport,
)
from kicad_tooling.hwrepo.design_lint_report_connector_coverage_validation import (
    ConnectorCoverageSourceValidationInput,
    validate_connector_coverage_source,
)
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.external_protection_models import (
    ExternalProtectionCoverageEntry,
    ExternalProtectionCoverageReport,
)
from kicad_tooling.hwrepo.i2c_address_models import I2cAddressCoverageReport

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
    pytest.mark.architecture,
]

_CURRENT_NETLIST = "a" * 64
_CURRENT_CATALOG = "c" * 64
_CURRENT_MANIFEST = "e" * 64
_STALE_MANIFEST = "f" * 64


def _validate_connector_report_source(
    coverage: ConnectorCoverageReport,
    *,
    project_manifest_sha256: str | None = None,
    require_project_manifest_identity: bool = False,
) -> None:
    validate_connector_coverage_source(
        ConnectorCoverageSourceValidationInput(
            netlist_sha256=_CURRENT_NETLIST,
            connector_coverage=coverage,
            project_manifest_sha256=project_manifest_sha256,
            require_project_manifest_identity=require_project_manifest_identity,
        )
    )


def test_report_validation_binds_connector_reviews_to_the_project_manifest() -> None:
    current = ConnectorCoverageReport(
        status="INCOMPLETE",
        scope="Synthetic connector inventory",
        netlist_sha256=_CURRENT_NETLIST,
        project_manifest_sha256=_CURRENT_MANIFEST,
    )
    _validate_connector_report_source(
        current,
        project_manifest_sha256=_CURRENT_MANIFEST,
        require_project_manifest_identity=True,
    )

    stale = current.model_copy(update={"project_manifest_sha256": _STALE_MANIFEST})
    with pytest.raises(ValueError, match="must match this report's project manifest"):
        _validate_connector_report_source(
            stale,
            project_manifest_sha256=_CURRENT_MANIFEST,
            require_project_manifest_identity=True,
        )

    unbound = current.model_copy(update={"project_manifest_sha256": None})
    with pytest.raises(ValueError, match="must match this report's project manifest"):
        _validate_connector_report_source(
            unbound,
            project_manifest_sha256=_CURRENT_MANIFEST,
            require_project_manifest_identity=True,
        )


def test_schema_12_requires_manifest_identity_for_project_connector_coverage() -> None:
    legacy_coverage = ConnectorCoverageReport(
        status="BLOCKED",
        scope="Legacy synthetic connector inventory",
        issue="Synthetic blocked record",
    )
    legacy = DesignLintReport.model_validate(
        {
            "schema_version": "11",
            "status": "BLOCKED",
            "project_id": "synthetic",
            "project_manifest_sha256": _CURRENT_MANIFEST,
            "policy_path": "projects/synthetic/tests/contract.json",
            "policy_sha256": _CURRENT_CATALOG,
            "connector_coverage": legacy_coverage,
        }
    )
    assert legacy.connector_coverage is not None
    assert legacy.connector_coverage.project_manifest_sha256 is None

    with pytest.raises(ValueError, match="must match this report's project manifest"):
        DesignLintReport.model_validate(
            {
                "schema_version": "12",
                "status": "BLOCKED",
                "project_id": "synthetic",
                "project_manifest_sha256": _CURRENT_MANIFEST,
                "policy_path": "projects/synthetic/tests/contract.json",
                "policy_sha256": _CURRENT_CATALOG,
                "connector_coverage": legacy_coverage,
            }
        )


def test_schema_12_preserves_connector_manifest_identity_in_aggregate_report() -> None:
    source_bound_coverage = ConnectorCoverageReport(
        status="COMPLETE",
        scope="Synthetic project connector review",
        netlist_sha256=_CURRENT_NETLIST,
        project_manifest_sha256=_CURRENT_MANIFEST,
        inventory_review_basis="Synthetic independent inventory review",
    )
    with pytest.raises(ValueError, match="requires a project manifest digest"):
        DesignLintReport(
            schema_version="12",
            status="REVIEW",
            project_id="synthetic",
            netlist_sha256=_CURRENT_NETLIST,
            connector_coverage=source_bound_coverage,
        )

    direct_coverage = ConnectorCoverageReport(
        status="COMPLETE",
        scope="Synthetic direct evaluator review",
        netlist_sha256=_CURRENT_NETLIST,
        inventory_review_basis="Synthetic independent inventory review",
    )
    direct_report = DesignLintReport(
        schema_version="12",
        status="REVIEW",
        project_id="synthetic",
        netlist_sha256=_CURRENT_NETLIST,
        connector_coverage=direct_coverage,
    )
    assert direct_report.connector_coverage == direct_coverage

    identified_report = DesignLintReport(
        schema_version="12",
        status="REVIEW",
        project_id="synthetic",
        netlist_sha256=_CURRENT_NETLIST,
        project_manifest_sha256=_CURRENT_MANIFEST,
        policy_path="projects/synthetic/tests/contract.json",
        policy_sha256=_CURRENT_CATALOG,
        connector_coverage=source_bound_coverage,
    )
    assert identified_report.connector_coverage == source_bound_coverage


def test_schema_12_retains_component_and_external_map_identity_requirements() -> None:
    with pytest.raises(ValueError, match="must bind its authored map hash in schema 10"):
        DesignLintReport.model_validate(
            {
                "schema_version": "12",
                "status": "BLOCKED",
                "project_id": "synthetic",
                "netlist_sha256": _CURRENT_NETLIST,
                "issues": ("Synthetic blocked evidence",),
                "i2c_address_coverage": I2cAddressCoverageReport(
                    status="COMPLETE",
                    netlist_sha256=_CURRENT_NETLIST,
                ),
            }
        )

    missing_external_map_identity = ExternalProtectionCoverageReport(
        status="UNDECLARED",
        netlist_sha256=_CURRENT_NETLIST,
        entries=(
            ExternalProtectionCoverageEntry(
                connector_reference="J1",
                connector_pin="J1.1",
                status="UNDECLARED",
            ),
        ),
    )
    with pytest.raises(ValueError, match="record whether an authored map was configured"):
        DesignLintReport.model_validate(
            {
                "schema_version": "12",
                "status": "BLOCKED",
                "project_id": "synthetic",
                "netlist_sha256": _CURRENT_NETLIST,
                "issues": ("Synthetic blocked evidence",),
                "external_protection_coverage": missing_external_map_identity,
            }
        )


def test_report_validation_rejects_active_unbound_connector_coverage() -> None:
    unbound = ConnectorCoverageReport(status="INCOMPLETE", scope="Legacy inventory")

    with pytest.raises(ValueError, match="must be bound to this report's native netlist"):
        _validate_connector_report_source(unbound)
