"""Translate I2C pull-up and address-map review observations."""

from __future__ import annotations

from .design_lint_i2c_address_candidate_evidence import (
    I2cAddressCandidate,
    I2cAddressCollisionEvidence,
    I2cAddressMismatchEvidence,
    I2cUnmappedResponderEvidence,
)
from .design_lint_i2c_peer_candidate_evidence import (
    I2cPeerReferenceCandidate,
    I2cPeerReferenceFindingEvidence,
)
from .design_lint_types import Candidate
from .electrical_contract_source_binding import ElectricalContractSourceIdentity
from .i2c_address_inputs import I2cAddressCandidateInput
from .i2c_address_models import (
    I2cAddressCoverageReport,
    I2cResponderAddressCoverageEntry,
)
from .i2c_addressing import format_i2c_address
from .i2c_peer_reference_models import (
    I2cPeerReferenceCandidateSource,
    I2cPeerReferenceCoverageReport,
)
from .i2c_peer_reference_scan import (
    I2cPeerEndpoint,
    I2cPeerReferenceBus,
    I2cPeerReferenceReview,
    I2cPeerReferenceScan,
    scan_i2c_peer_references,
)
from .i2c_pullup_inputs import I2cPullupSnifferInput
from .i2c_pullup_models import I2cPullupHeuristicCoverage
from .netlist_contract_models import NetlistContract
from .peer_reference_assignments import PeerReferencePinAssignment


def i2c_pullup_candidates(
    observed: NetlistContract,
    i2c_pullup_heuristic_coverage: I2cPullupHeuristicCoverage | None = None,
    *,
    electrical_contract_source_identity: ElectricalContractSourceIdentity | None = None,
) -> tuple[Candidate, ...]:
    """Compatibility adapter for the explicitly typed I2C pull-up theme input."""
    from .design_lint_i2c_pullup_candidates import i2c_pullup_theme_candidates

    return i2c_pullup_theme_candidates(
        I2cPullupSnifferInput.from_legacy_arguments(
            observed,
            i2c_pullup_heuristic_coverage,
            electrical_contract_source_identity=electrical_contract_source_identity,
        )
    )


def i2c_address_candidates(
    i2c_address_coverage: I2cAddressCoverageReport | None,
) -> tuple[Candidate, ...]:
    """Build I2C address mismatch and collision prompts from declared coverage."""
    found: list[Candidate] = []
    if i2c_address_coverage is not None and i2c_address_coverage.status in {
        "COMPLETE",
        "INCOMPLETE",
    }:
        for entry in i2c_address_coverage.entries:
            if (
                entry.status == "COMPLETE"
                and entry.mode == "strapped"
                and entry.expected_address != entry.observed_address
            ):
                found.append(
                    I2cAddressCandidate.from_source_evidence(
                        source_evidence=I2cAddressMismatchEvidence(
                            coverage=i2c_address_coverage,
                            entry=entry,
                        ),
                        subject=(
                            f"{entry.reference} on {entry.segment_id}: "
                            f"{format_i2c_address(entry.observed_address)}"
                        ),
                        message=(
                            "Source-bound address-pin nets resolve to a different static I2C "
                            "address than the project map declares. Review the strap wiring, "
                            "device profile, or approved address."
                        ),
                    )
                )
        address_groups: dict[tuple[str, int], list[I2cResponderAddressCoverageEntry]] = {}
        for entry in i2c_address_coverage.entries:
            if entry.status == "COMPLETE" and entry.observed_address is not None:
                address_groups.setdefault((entry.segment_id, entry.observed_address), []).append(
                    entry
                )
        for (segment_id, address), entries in sorted(address_groups.items()):
            if len(entries) < 2:
                continue
            references = tuple(sorted(entry.reference for entry in entries))
            found.append(
                I2cAddressCandidate.from_source_evidence(
                    source_evidence=I2cAddressCollisionEvidence(
                        coverage=i2c_address_coverage,
                        entries=tuple(entries),
                    ),
                    subject=f"{segment_id}: {', '.join(references)} at {format_i2c_address(address)}",
                    message=(
                        "Multiple fitted responders on this declared I2C segment resolve to the "
                        "same static address. Review the address map or any mux isolation not "
                        "represented by the declared segment."
                    ),
                )
            )
    return tuple(found)


def i2c_responder_coverage_candidates(
    coverage: I2cAddressCoverageReport,
) -> tuple[Candidate, ...]:
    """Project unmapped-responder prompts from the retained source inventory."""
    found: list[Candidate] = []
    responder_coverage = coverage.unmapped_responder_coverage
    if responder_coverage.status != "COMPLETE":
        return ()
    for responder in responder_coverage.responders:
        found.append(
            I2cAddressCandidate.from_source_evidence(
                source_evidence=I2cUnmappedResponderEvidence(
                    responder=responder,
                    coverage=responder_coverage,
                ),
                subject=f"{responder.reference}: I2C address-map coverage",
                message=(
                    f"{responder.reference} has assigned native SDA/SCL pin functions but "
                    + (
                        "is not listed as a responder in the project address map. "
                        if responder_coverage.address_map_sha256 is not None
                        else "no project I2C address map is configured. "
                    )
                    + "Review whether it is a static or dynamic responder, or intentionally "
                    "outside address checking."
                ),
            )
        )
    return tuple(found)


def i2c_address_theme_candidates(
    inputs: I2cAddressCandidateInput,
) -> tuple[Candidate, ...]:
    """Preserve address-map findings followed by unmapped-responder prompts."""
    return (
        *i2c_address_candidates(inputs.coverage),
        *i2c_responder_coverage_candidates(inputs.coverage),
    )


def i2c_peer_reference_candidates(
    observed: NetlistContract,
    scan: I2cPeerReferenceScan | None = None,
    component_peer_findings: tuple[Candidate, ...] = (),
) -> tuple[I2cPeerReferenceCandidate, ...]:
    """Build split-reference prompts not already covered by component-peer review."""
    reference_scan = scan or scan_i2c_peer_references(observed)
    return _i2c_peer_reference_candidates_from_scan(reference_scan, component_peer_findings)


def i2c_peer_reference_candidates_from_coverage(
    coverage: I2cPeerReferenceCoverageReport,
) -> tuple[I2cPeerReferenceCandidate, ...]:
    """Rebuild I2C candidates from exact report-retained source rows."""
    if coverage.candidate_sources is None:
        raise ValueError("I2C peer-reference candidate source rows are not available")
    scan = I2cPeerReferenceScan(
        recognized_endpoint_count=coverage.recognized_endpoint_count,
        buses=tuple(_i2c_bus_from_source(source) for source in coverage.candidate_sources),
    )
    return _i2c_peer_reference_candidates_from_scan(scan, ())


def _i2c_peer_reference_candidates_from_scan(
    reference_scan: I2cPeerReferenceScan,
    component_peer_findings: tuple[Candidate, ...],
) -> tuple[I2cPeerReferenceCandidate, ...]:
    """Project I2C review buses, applying component-peer duplicate coverage."""
    found: list[I2cPeerReferenceCandidate] = []
    component_reference_assignments: dict[str, set[str]] = {}
    for finding in component_peer_findings:
        if (
            finding.rule_id != "component.peer_power_pin_assignment_divergence"
            or finding.evidence.get("peer_role") != ("ground/return",)
        ):
            continue
        for pin, nets in finding.evidence.items():
            if "." not in pin or len(nets) != 1:
                continue
            component_reference_assignments.setdefault(pin.casefold(), set()).add(
                nets[0].casefold()
            )

    for bus in reference_scan.reviews:
        covered_references: dict[str, set[str]] = {}
        for endpoint in bus.endpoints:
            for pin in endpoint.reference_pins:
                if pin.net.casefold() in component_reference_assignments.get(
                    pin.pin.casefold(), set()
                ):
                    covered_references.setdefault(endpoint.reference.casefold(), set()).add(
                        pin.net.casefold()
                    )
        if (
            len(covered_references) == len(bus.endpoints)
            and len({net for nets in covered_references.values() for net in nets}) > 1
        ):
            continue

        found.append(_i2c_peer_reference_candidate(reference_scan, bus))
    return tuple(found)


def _i2c_peer_reference_candidate(
    scan: I2cPeerReferenceScan,
    bus: I2cPeerReferenceReview,
) -> I2cPeerReferenceCandidate:
    """Project one I2C review with its exact source scan and stable wording."""
    participants = tuple(item.reference for item in bus.endpoints)
    return I2cPeerReferenceCandidate.from_source_evidence(
        I2cPeerReferenceFindingEvidence(scan, bus),
        subject=f"SDA {bus.sda_net} / SCL {bus.scl_net}: {', '.join(participants)}",
        message=(
            "Fitted ICs share the same native I2C SDA and SCL nets, and at least two "
            "peers have explicit reference pins on separate nets. Review the approved "
            "reference or bond policy; this heuristic does not require common grounding "
            "or prove a physical return path."
        ),
    )


def _i2c_bus_from_source(source: I2cPeerReferenceCandidateSource) -> I2cPeerReferenceBus:
    """Restore one validated source row as the native I2C scan representation."""
    return I2cPeerReferenceBus(
        sda_net=source.sda_net,
        scl_net=source.scl_net,
        endpoints=tuple(
            I2cPeerEndpoint(
                reference=endpoint.reference,
                sda_pin=endpoint.sda_pin,
                scl_pin=endpoint.scl_pin,
                sda_net=endpoint.sda_net,
                scl_net=endpoint.scl_net,
                reference_net=endpoint.reference_net,
                reference_pins=tuple(
                    PeerReferencePinAssignment(
                        pin=pin.pin,
                        function=pin.function,
                        electrical_type=pin.electrical_type,
                        net=pin.net,
                    )
                    for pin in endpoint.reference_pins
                ),
            )
            for endpoint in source.endpoints
        ),
        incomplete_references=source.incomplete_references,
        disposition=source.disposition,
    )
