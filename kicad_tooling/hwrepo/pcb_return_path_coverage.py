"""Compare mapped connector return roles with PCB path contract endpoints."""

from __future__ import annotations

from pathlib import Path

from .connector_coverage import source_matched_connector_pin_evidence
from .connector_coverage_models import ConnectorCoverageReport
from .design_lint_connector_coverage import connector_coverage_from_project
from .electrical_report_models import BoundElectricalInputs, ElectricalCheck
from .netlist_contract_models import NetlistContract
from .pcb_return_path_models import PcbReturnPathsAnalysis
from .project_models import ProjectConfig


def source_bound_pcb_return_path_connector_coverage_check(
    root: Path,
    config: ProjectConfig,
    requirement: PcbReturnPathsAnalysis,
    observed: NetlistContract,
    bound_inputs: BoundElectricalInputs,
) -> ElectricalCheck:
    """Load the current interface map and compare it with bound return requirements."""
    try:
        coverage = connector_coverage_from_project(root, config, observed)
    except (OSError, ValueError, TypeError) as exc:
        return ElectricalCheck(
            id="pcb-return-paths/connector-coverage",
            status="NOT_RUN",
            detail=f"Could not evaluate source-bound connector return coverage: {exc}",
        )
    return pcb_return_path_connector_coverage_check(requirement, observed, coverage, bound_inputs)


def pcb_return_path_connector_coverage_check(
    requirement: PcbReturnPathsAnalysis,
    observed: NetlistContract,
    coverage: ConnectorCoverageReport,
    bound_inputs: BoundElectricalInputs,
) -> ElectricalCheck:
    """Require every current connected mapped return pin to have a PCB disposition."""
    if coverage.status != "COMPLETE":
        return ElectricalCheck(
            id="pcb-return-paths/connector-coverage",
            status="NOT_CONFIGURED",
            detail=(
                "Connector return-path coverage is incomplete: "
                f"connector inventory status is {coverage.status}; resolve its reported "
                "coverage gaps before treating the PCB return contract as complete."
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
                id="pcb-return-paths/connector-coverage",
                status="NOT_RUN",
                detail=(
                    "The connector interface catalog is absent from or differs from the "
                    "electrical input binding; return endpoint coverage is not source-bound."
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
            if pin.role != "return":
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
            id="pcb-return-paths/connector-coverage",
            status="NOT_CONFIGURED",
            detail=(
                "Mapped connector return coverage cannot be compared with the PCB contract: "
                f"{sorted(unresolved)}. This is a requirements-coverage gap, not an inferred "
                "electrical defect."
            ),
        )

    declared = {
        endpoint.pad.casefold(): endpoint.net
        for domain in requirement.domains
        for endpoint in domain.endpoints
    }
    missing = sorted(pin for pin in expected if pin.casefold() not in declared)
    net_mismatches = sorted(
        f"{pin}: connector map={net}, PCB contract={declared[pin.casefold()]}"
        for pin, net in expected.items()
        if pin.casefold() in declared and declared[pin.casefold()] != net
    )
    if missing or net_mismatches:
        return ElectricalCheck(
            id="pcb-return-paths/connector-coverage",
            status="NOT_CONFIGURED",
            detail=(
                "PCB return-path requirements omit or disagree with mapped connector return "
                f"contacts: missing={missing}; net mismatches={net_mismatches}. Add each "
                "source-matched return contact to its intended direct, bonded, or isolated "
                "domain. This is a requirements-coverage gap, not a finding that separate "
                "returns must be common."
            ),
        )

    return ElectricalCheck(
        id="pcb-return-paths/connector-coverage",
        status="PASS",
        detail=(
            f"The PCB return contract covers all {len(expected)} source-matched connected "
            "connector return contacts by exact pad and net; "
            f"{len(explicitly_unconnected)} mapped return contacts have explicit "
            "unconnected reasons. Each return retains its authored domain; no common-net "
            "requirement is inferred."
        ),
    )
