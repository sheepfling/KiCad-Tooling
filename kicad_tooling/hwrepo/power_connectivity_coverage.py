"""Source-bound coverage of mapped connector supplies in power contracts."""

from __future__ import annotations

from pathlib import Path

from .connector_coverage import source_matched_connector_pin_evidence
from .connector_coverage_models import ConnectorCoverageReport
from .design_lint_connector_coverage import connector_coverage_from_project
from .electrical_report_models import BoundElectricalInputs, ElectricalCheck
from .netlist_contract_models import NetlistContract
from .power_connectivity_models import PowerConnectivityAnalysis
from .project_models import ProjectConfig

_CHECK_ID = "power-connectivity/connector-coverage"


def source_bound_power_connectivity_connector_coverage_check(
    root: Path,
    config: ProjectConfig,
    requirement: PowerConnectivityAnalysis,
    observed: NetlistContract,
    bound_inputs: BoundElectricalInputs,
) -> ElectricalCheck:
    """Compare project-mapped connector supplies with authored power endpoints."""
    try:
        coverage = connector_coverage_from_project(root, config, observed)
    except (OSError, ValueError, TypeError) as exc:
        return ElectricalCheck(
            id=_CHECK_ID,
            status="NOT_RUN",
            detail=f"Could not evaluate source-bound connector power coverage: {exc}",
        )
    return power_connectivity_connector_coverage_check(
        requirement, observed, coverage, bound_inputs
    )


def power_connectivity_connector_coverage_check(
    requirement: PowerConnectivityAnalysis,
    observed: NetlistContract,
    coverage: ConnectorCoverageReport,
    bound_inputs: BoundElectricalInputs,
) -> ElectricalCheck:
    """Require every mapped, connected connector supply pin in the power map."""
    if coverage.status != "COMPLETE":
        return ElectricalCheck(
            id=_CHECK_ID,
            status="NOT_CONFIGURED",
            detail=(
                "Connector power coverage is incomplete: "
                f"connector inventory status is {coverage.status}; resolve its reported "
                "coverage gaps before treating the power source/load map as complete."
            ),
        )

    has_interface_map = any(entry.interface_id is not None for entry in coverage.entries)
    if has_interface_map:
        catalog_path = coverage.interface_catalog_path
        catalog_digest = coverage.interface_catalog_sha256
        if (
            catalog_path is None
            or catalog_digest is None
            or bound_inputs.all_sha256.get(catalog_path) != catalog_digest
        ):
            return ElectricalCheck(
                id=_CHECK_ID,
                status="NOT_RUN",
                detail=(
                    "The connector interface catalog is absent from or differs from the "
                    "electrical input binding; power endpoint coverage is not source-bound."
                ),
            )

    current_pins = source_matched_connector_pin_evidence(observed, coverage)
    expected: dict[str, str] = {}
    explicitly_unconnected: list[str] = []
    unresolved: list[str] = []
    for entry in coverage.entries:
        if entry.status == "NOT_APPLICABLE":
            continue
        if entry.status != "COVERED":
            unresolved.append(f"{entry.reference} ({entry.status})")
            continue
        for pin in entry.mapped_pins:
            if pin.role != "supply":
                continue
            if current_pins.get(pin.component_pin) != pin:
                unresolved.append(f"{pin.component_pin} (stale or unmatched pin evidence)")
            elif pin.unconnected_reason is not None and not pin.nets:
                explicitly_unconnected.append(pin.component_pin)
            elif len(pin.nets) == 1:
                expected[pin.component_pin] = pin.nets[0]
            else:
                unresolved.append(f"{pin.component_pin} (no unique net or open-pin reason)")

    if unresolved:
        return ElectricalCheck(
            id=_CHECK_ID,
            status="NOT_CONFIGURED",
            detail=(
                "Mapped connector power coverage cannot be compared with the authored power "
                f"map: {sorted(unresolved)}. This is a requirements-coverage gap, not an "
                "inferred electrical defect."
            ),
        )

    declared: dict[str, str] = {}
    for rail in requirement.rails:
        endpoints = [endpoint for group in rail.source_groups for endpoint in group.endpoints]
        endpoints.extend(endpoint for load in rail.loads for endpoint in load.endpoints)
        for endpoint in endpoints:
            for pin in endpoint.pins:
                declared[pin.casefold()] = rail.net

    missing = sorted(pin for pin in expected if pin.casefold() not in declared)
    net_mismatches = sorted(
        f"{pin}: connector map={net}, power contract={declared[pin.casefold()]}"
        for pin, net in expected.items()
        if pin.casefold() in declared and declared[pin.casefold()] != net
    )
    if missing or net_mismatches:
        return ElectricalCheck(
            id=_CHECK_ID,
            status="NOT_CONFIGURED",
            detail=(
                "Power source/load requirements omit or disagree with mapped connector supply "
                f"contacts: missing={missing}; net mismatches={net_mismatches}. Add each "
                "source-matched supply contact to the intended source or load group. This is "
                "a requirements-coverage gap, not an inferred electrical defect."
            ),
        )

    return ElectricalCheck(
        id=_CHECK_ID,
        status="PASS",
        detail=(
            f"The power contract covers all {len(expected)} source-matched connected "
            "connector supply contacts by exact pin and net; "
            f"{len(explicitly_unconnected)} mapped supply contacts have explicit "
            "unconnected reasons. Source versus load role, rail relationships, and any "
            "required commoning remain project-authored."
        ),
    )
