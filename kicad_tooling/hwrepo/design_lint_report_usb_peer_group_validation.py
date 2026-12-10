"""Bind saved USB peer findings to the retained map, netlist, and connector scope."""

from __future__ import annotations

from dataclasses import dataclass

from .connector_coverage_models import ConnectorCoverageReport
from .design_lint_finding_models import DesignLintFinding
from .design_lint_mapped_topology_models import DesignLintMappedCheckRun
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .design_lint_report_status_validation import ReportSchemaVersion, report_schema_is_at_least
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_usb_data_path_inputs import UsbDataPathCandidateInputs
from .design_lint_usb_peer_report_replay import (
    UsbPeerReportReplayInputs,
    replay_usb_peer_report_inputs,
)
from .model_primitives import Digest
from .netlist_candidate_report_source_models import NetlistCandidateReportSourceScan
from .usb_peer_reference_coverage import usb_peer_reference_coverage_for_mode
from .usb_peer_reference_models import UsbPeerReferenceCoverageReport

USB_PEER_GROUP_RULE_IDS: frozenset[DesignLintRuleId] = frozenset(
    {
        "bus.usb_peer_reference_review",
        "bus.usb_peer_data_pair_crossed",
        "bus.usb_generic_connector_phy_pair_review",
        "bus.usb_unmapped_multi_pin_topology",
    }
)


@dataclass(frozen=True, slots=True)
class UsbPeerGroupReportValidationInput:
    """Persisted report sources and USB findings entering complete-route replay."""

    findings: tuple[DesignLintFinding, ...]
    peer_coverage: UsbPeerReferenceCoverageReport | None
    mapped_check_runs: tuple[DesignLintMappedCheckRun, ...]
    connector_coverage: ConnectorCoverageReport | None
    protocol_source_scan: NetlistCandidateReportSourceScan | None
    report_netlist_sha256: Digest | None
    schema_version: ReportSchemaVersion
    findings_complete: bool


def validate_usb_peer_group_report_sources(
    inputs: UsbPeerGroupReportValidationInput,
) -> None:
    """Replay every USB peer-family finding from the report's canonical source rows."""
    if not report_schema_is_at_least(inputs.schema_version, 58):
        return

    peer_findings = tuple(
        finding for finding in inputs.findings if finding.rule_id in USB_PEER_GROUP_RULE_IDS
    )
    if not inputs.findings_complete and not peer_findings:
        return

    protocol_source = inputs.protocol_source_scan
    if protocol_source is None:
        if peer_findings or (inputs.findings_complete and inputs.report_netlist_sha256 is not None):
            raise ValueError("Design-lint schema v58 requires USB peer replay netlist sources")
        return
    if protocol_source.netlist_sha256 != inputs.report_netlist_sha256:
        raise ValueError("USB peer replay netlist must match the report source identity")

    usb_runs = tuple(
        item for item in inputs.mapped_check_runs if item.rule_id == "bus.usb_data_path_mismatch"
    )
    if len(usb_runs) != 1:
        raise ValueError("USB peer replay requires one mapped USB data-path execution record")
    usb_data_path = _usb_data_path_inputs(
        usb_runs[0],
        protocol_source,
        inputs.report_netlist_sha256,
    )

    reviewed_references = (
        ()
        if inputs.connector_coverage is None
        else inputs.connector_coverage.reviewed_connector_references
    )
    replay = replay_usb_peer_report_inputs(
        UsbPeerReportReplayInputs(
            observed_netlist=protocol_source.observed_netlist,
            netlist_sha256=inputs.report_netlist_sha256,
            usb_data_path=usb_data_path,
            reviewed_connector_references=reviewed_references,
        )
    )

    coverage = inputs.peer_coverage
    if coverage is None:
        if inputs.findings_complete and inputs.report_netlist_sha256 is not None:
            raise ValueError("Design-lint schema v58 requires USB peer connector-scope coverage")
    else:
        if coverage.netlist_sha256 != inputs.report_netlist_sha256:
            raise ValueError("USB peer coverage must match the report source identity")
        if coverage.usb_data_path_map_sha256 != usb_data_path.map_sha256:
            raise ValueError("USB peer coverage must match the retained authored USB data-path map")
        expected_coverage = usb_peer_reference_coverage_for_mode(
            replay.scan,
            coverage.mode,
            coverage.netlist_sha256,
            usb_data_path.authored_map,
        )
        if expected_coverage != coverage:
            raise ValueError(
                "USB peer coverage must match the retained map and reviewed connector scope"
            )

    if inputs.findings_complete:
        validate_report_candidate_projection(
            inputs.findings,
            replay.candidates,
            USB_PEER_GROUP_RULE_IDS,
            "USB peer findings must match retained netlist, map, and connector scope",
        )


def _usb_data_path_inputs(
    run: DesignLintMappedCheckRun,
    protocol_source: NetlistCandidateReportSourceScan,
    report_netlist_sha256: Digest | None,
) -> UsbDataPathCandidateInputs:
    if run.status == "NOT_CONFIGURED":
        return UsbDataPathCandidateInputs(authored_map=None)
    source = run.usb_data_path_candidate_source_scan
    if source is None:
        raise ValueError("Design-lint schema v58 requires the authored USB peer map source")
    if source.map_sha256 != run.map_sha256:
        raise ValueError("USB peer map source must match the mapped execution digest")
    if source.netlist_sha256 != report_netlist_sha256:
        raise ValueError("USB peer map source must match the report netlist identity")
    if source.observed_netlist != protocol_source.observed_netlist:
        raise ValueError("USB peer map and connector scope must use the retained protocol netlist")
    return UsbDataPathCandidateInputs(
        authored_map=source.authored_map,
        map_sha256=source.map_sha256,
    )
