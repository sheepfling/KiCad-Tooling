"""Capture and replay retained I3C, Ethernet, and netlist-only USB sources."""

from __future__ import annotations

from .connector_coverage_models import ConnectorCoverageReport
from .design_lint_bus_named_rail_candidates import bus_named_rail_candidates
from .design_lint_ethernet_candidates import ethernet_candidates
from .design_lint_ethernet_inputs import EthernetCandidateInputs
from .design_lint_finding_identity import candidate_fingerprint
from .design_lint_two_wire_signal_candidates import two_wire_signal_candidates
from .design_lint_types import Candidate
from .design_lint_usb_netlist_candidates import (
    USB_NETLIST_RULE_IDS,
    UsbNetlistCandidateInputs,
    usb_netlist_candidates,
)
from .model_primitives import Digest
from .netlist_candidate_report_source_models import NetlistCandidateReportSourceScan
from .netlist_contract_models import NetlistContract

I3C_CANDIDATE_RULE_IDS = frozenset(
    {
        "bus.i3c_generic_connector_pair_review",
        "bus.i3c_sda_scl_same_net",
        "bus.i3c_signal_on_named_rail",
        "bus.i3c_unconnected_pin",
    }
)
ETHERNET_CANDIDATE_RULE_IDS = frozenset(
    {
        "bus.ethernet_data_label_mismatch",
        "bus.ethernet_data_unconnected_pin",
        "bus.ethernet_generic_connector_pair_review",
        "bus.ethernet_management_label_mismatch",
        "bus.ethernet_management_signal_on_named_rail",
        "bus.ethernet_management_unconnected_pin",
        "bus.ethernet_signal_on_named_rail",
    }
)
USB_NAMED_RAIL_CANDIDATE_RULE_IDS = frozenset({"bus.usb_signal_on_named_rail"})
SHARED_NAMED_RAIL_CANDIDATE_RULE_IDS = (
    frozenset(
        {
            "bus.ethernet_management_signal_on_named_rail",
            "bus.ethernet_signal_on_named_rail",
        }
    )
    | USB_NAMED_RAIL_CANDIDATE_RULE_IDS
)
PROTOCOL_CANDIDATE_RULE_IDS = (
    I3C_CANDIDATE_RULE_IDS
    | ETHERNET_CANDIDATE_RULE_IDS
    | USB_NAMED_RAIL_CANDIDATE_RULE_IDS
    | USB_NETLIST_RULE_IDS
)


def protocol_candidates_from_report_source(
    source_scan: NetlistCandidateReportSourceScan,
    connector_coverage: ConnectorCoverageReport | None,
) -> tuple[Candidate, ...]:
    """Replay the current I3C, Ethernet, USB named-rail, and USB data cohorts."""
    i3c_candidates = i3c_candidates_from_report_source(source_scan, connector_coverage)
    reviewed_references = (
        connector_coverage.reviewed_connector_references if connector_coverage is not None else ()
    )
    ethernet_candidates_from_source = ethernet_candidates(
        EthernetCandidateInputs(
            observed=source_scan.observed_netlist,
            reviewed_connector_references=reviewed_references,
            connector_coverage=connector_coverage,
        )
    )
    shared_named_rail_candidates = bus_named_rail_candidates(source_scan.observed_netlist)
    usb_candidates = usb_netlist_candidates(
        UsbNetlistCandidateInputs(
            observed=source_scan.observed_netlist,
            netlist_sha256=source_scan.netlist_sha256,
        )
    )
    return tuple(
        sorted(
            (
                *i3c_candidates,
                *(
                    candidate
                    for candidate in ethernet_candidates_from_source
                    if candidate.rule_id in ETHERNET_CANDIDATE_RULE_IDS
                ),
                *(
                    candidate
                    for candidate in shared_named_rail_candidates
                    if candidate.rule_id in SHARED_NAMED_RAIL_CANDIDATE_RULE_IDS
                ),
                *(
                    candidate
                    for candidate in usb_candidates
                    if candidate.rule_id in USB_NETLIST_RULE_IDS
                ),
            ),
            key=lambda candidate: (candidate.rule_id, candidate.subject),
        )
    )


def i3c_candidates_from_report_source(
    source_scan: NetlistCandidateReportSourceScan,
    connector_coverage: ConnectorCoverageReport | None,
) -> tuple[Candidate, ...]:
    """Replay the schema-57 I3C cohort for backward-compatible report reads."""
    reviewed_references = (
        connector_coverage.reviewed_connector_references if connector_coverage is not None else ()
    )
    return tuple(
        candidate
        for candidate in two_wire_signal_candidates(
            source_scan.observed_netlist,
            reviewed_references,
            connector_coverage,
        )
        if candidate.rule_id in I3C_CANDIDATE_RULE_IDS
    )


def capture_protocol_candidate_report_source_scan(
    candidates: tuple[Candidate, ...],
    observed_netlist: NetlistContract | None,
    connector_coverage: ConnectorCoverageReport | None,
    netlist_sha256: Digest | None,
) -> NetlistCandidateReportSourceScan | None:
    """Retain source input whenever netlist analysis ran, including empty results."""
    if observed_netlist is None:
        return None

    source_scan = NetlistCandidateReportSourceScan(
        netlist_sha256=netlist_sha256,
        observed_netlist=observed_netlist,
    )
    expected = protocol_candidates_from_report_source(source_scan, connector_coverage)
    actual = tuple(
        candidate for candidate in candidates if candidate.rule_id in PROTOCOL_CANDIDATE_RULE_IDS
    )
    if tuple(map(candidate_fingerprint, actual)) != tuple(map(candidate_fingerprint, expected)):
        raise ValueError("Protocol source scan must match the live candidate owners")
    return source_scan
