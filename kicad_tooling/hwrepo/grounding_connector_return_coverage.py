"""Require reviewed connector return contacts to enter the grounding contract."""

from __future__ import annotations

from pathlib import Path

from .analysis_state_models import AnalysisNotApplicable, AnalysisPending
from .connector_coverage_models import ConnectorCoverageReport
from .connector_coverage_source import connector_coverage_from_project
from .discovery import ProjectConfig
from .electrical import grounding_checks
from .electrical_report_models import ElectricalCheck
from .grounding_models import GroundingAnalysis
from .grounding_return_pin_coverage import recognized_ground_return_pins
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract


def source_bound_grounding_checks(
    root: Path,
    config: ProjectConfig,
    requirement: GroundingAnalysis | AnalysisNotApplicable | AnalysisPending,
    observed: NetlistContract | None,
    *,
    netlist_sha256: Digest | None,
    project_manifest_sha256: Digest,
) -> tuple[ElectricalCheck, ...]:
    """Run grounding and its optional source-bound connector-role coverage."""
    if not isinstance(requirement, GroundingAnalysis):
        status = "NOT_CONFIGURED" if isinstance(requirement, AnalysisPending) else "NOT_APPLICABLE"
        return (ElectricalCheck(id="grounding", status=status, detail=requirement.reason),)
    if observed is None:
        return (
            ElectricalCheck(
                id="grounding",
                status="FAIL",
                detail="No current source-bound netlist; inspect netlist-evidence.json.",
            ),
        )
    checks = grounding_checks(requirement, observed)
    if requirement.connector_return_scope is None:
        return checks
    return (
        *checks,
        source_bound_grounding_connector_return_coverage_check(
            root,
            config,
            requirement,
            observed,
            netlist_sha256=netlist_sha256,
            project_manifest_sha256=project_manifest_sha256,
        ),
    )


def source_bound_grounding_connector_return_coverage_check(
    root: Path,
    config: ProjectConfig,
    spec: GroundingAnalysis,
    observed: NetlistContract | None,
    *,
    netlist_sha256: Digest | None,
    project_manifest_sha256: Digest | None,
) -> ElectricalCheck:
    """Bind connector return-role coverage to current native and project sources."""
    if spec.connector_return_scope is None:
        return ElectricalCheck(
            id="grounding/connector-return-coverage",
            status="NOT_CONFIGURED",
            detail="Connector return-role coverage is not enabled by the grounding contract.",
        )
    if observed is None or netlist_sha256 is None or project_manifest_sha256 is None:
        return ElectricalCheck(
            id="grounding/connector-return-coverage",
            status="FAIL",
            detail="No current source-bound netlist and project manifest for connector return coverage.",
        )
    try:
        coverage = connector_coverage_from_project(
            root,
            config,
            observed,
            netlist_sha256=netlist_sha256,
            project_manifest_sha256=project_manifest_sha256,
        )
    except (OSError, ValueError, TypeError) as exc:
        return ElectricalCheck(
            id="grounding/connector-return-coverage",
            status="FAIL",
            detail=f"Could not capture source-bound connector return coverage: {exc}",
        )
    if (
        coverage.netlist_sha256 != netlist_sha256
        or coverage.project_manifest_sha256 != project_manifest_sha256
    ):
        return ElectricalCheck(
            id="grounding/connector-return-coverage",
            status="FAIL",
            detail=(
                "Connector return coverage source identities do not match the captured native "
                "netlist and project manifest."
            ),
        )
    return grounding_connector_return_coverage_check(spec, coverage, observed)


def grounding_connector_return_coverage_check(
    spec: GroundingAnalysis,
    connector_coverage: ConnectorCoverageReport,
    observed: NetlistContract,
) -> ElectricalCheck:
    """Require reviewed return-role contacts in a current connector map to be grounded."""
    check_id = "grounding/connector-return-coverage"
    if spec.connector_return_scope is None:
        return ElectricalCheck(
            id=check_id,
            status="NOT_CONFIGURED",
            detail="Connector return-role coverage is not enabled by the grounding contract.",
        )
    if (
        connector_coverage.netlist_sha256 is None
        or connector_coverage.project_manifest_sha256 is None
    ):
        return ElectricalCheck(
            id=check_id,
            status="FAIL",
            detail="Connector return coverage lacks its native netlist or project-manifest digest.",
        )
    source_parts = [
        f"netlist sha256={connector_coverage.netlist_sha256}",
        f"project manifest sha256={connector_coverage.project_manifest_sha256}",
    ]
    if (
        connector_coverage.interface_catalog_path is None
        or connector_coverage.interface_catalog_sha256 is None
    ):
        return ElectricalCheck(
            id=check_id,
            status="FAIL",
            detail=(
                "Connector return-role coverage requires a source-bound interface catalog; "
                + "; ".join(source_parts)
                + "."
            ),
        )
    source_parts.append(
        "interface catalog "
        f"{connector_coverage.interface_catalog_path} "
        f"sha256={connector_coverage.interface_catalog_sha256}"
    )
    source_identity = "; ".join(source_parts) + "."
    if connector_coverage.status != "COMPLETE":
        issue = (
            f"; issue={connector_coverage.issue}" if connector_coverage.issue is not None else ""
        )
        return ElectricalCheck(
            id=check_id,
            status="FAIL",
            detail=(
                "Connector inventory and interface-role review must be complete before grounding "
                f"coverage can pass; status={connector_coverage.status}{issue}; {source_identity}"
            ),
        )

    return_pins = tuple(
        sorted(
            {
                mapped.component_pin
                for entry in connector_coverage.entries
                if entry.status == "COVERED"
                for mapped in entry.mapped_pins
                if mapped.role == "return"
            },
            key=lambda value: (value.casefold(), value),
        )
    )
    domain_pins = {pin.casefold() for domain in spec.domains for pin in domain.pins}
    native_returns = {item.pin.casefold() for item in recognized_ground_return_pins(observed)}
    reviewed_exceptions = {
        pin.casefold()
        for pin in spec.reviewed_return_pin_exceptions
        if pin.casefold() in native_returns
    }
    missing = tuple(
        pin for pin in return_pins if pin.casefold() not in domain_pins | reviewed_exceptions
    )
    if missing:
        return ElectricalCheck(
            id=check_id,
            status="FAIL",
            detail=(
                "Source-reviewed connector return-role pins without a ground domain or valid exact "
                f"native-return exception={list(missing)}; {source_identity}"
            ),
        )
    return ElectricalCheck(
        id=check_id,
        status="PASS",
        detail=(
            f"All {len(return_pins)} source-reviewed connector return-role pins have a ground "
            f"domain or valid exact native-return exception; {source_identity}"
        ),
    )
