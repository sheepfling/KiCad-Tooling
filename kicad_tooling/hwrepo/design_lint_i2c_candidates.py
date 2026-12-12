"""Translate I2C pull-up and address-map review observations."""

from __future__ import annotations

from .design_lint_i2c_address_candidate_evidence import (
    I2cAddressCandidate,
    I2cAddressCollisionEvidence,
    I2cAddressMismatchEvidence,
    I2cUnmappedAddressPinEvidence,
    I2cUnmappedResponderEvidence,
)
from .design_lint_i2c_peer_candidate_evidence import (
    I2cPeerReferenceCandidate,
    I2cPeerReferenceFindingEvidence,
)
from .design_lint_types import Candidate
from .i2c_address_inputs import I2cAddressCandidateInput
from .i2c_address_models import (
    I2cAddressCoverageReport,
    I2cAddressMap,
    I2cResponderAddressCoverageEntry,
)
from .i2c_address_pin_coverage import unmapped_i2c_address_pins
from .i2c_addressing import format_i2c_address, unmapped_i2c_responders
from .i2c_peer_reference_scan import I2cPeerReferenceScan, scan_i2c_peer_references
from .i2c_pullup_inputs import I2cPullupSnifferInput
from .i2c_pullup_models import I2cPullupHeuristicCoverage
from .netlist_contract_models import NetlistContract
from .peer_reference_candidate_suppression import (
    component_peer_return_reference_evidence,
    component_peer_review_covers_references,
)


def i2c_pullup_candidates(
    observed: NetlistContract,
    i2c_pullup_heuristic_coverage: I2cPullupHeuristicCoverage | None = None,
) -> tuple[Candidate, ...]:
    """Compatibility adapter for the explicitly typed I2C pull-up theme input."""
    from .design_lint_i2c_pullup_candidates import i2c_pullup_theme_candidates

    return i2c_pullup_theme_candidates(
        I2cPullupSnifferInput.from_legacy_arguments(observed, i2c_pullup_heuristic_coverage)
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
    observed: NetlistContract,
    i2c_address_map: I2cAddressMap | None,
) -> tuple[Candidate, ...]:
    """Prompt review of I2C responders absent from the project address map."""
    found: list[Candidate] = []
    for responder in unmapped_i2c_responders(observed, i2c_address_map):
        found.append(
            I2cAddressCandidate.from_source_evidence(
                source_evidence=I2cUnmappedResponderEvidence(
                    responder=responder,
                    address_map=i2c_address_map,
                ),
                subject=f"{responder.reference}: I2C address-map coverage",
                message=(
                    f"{responder.reference} has assigned native SDA/SCL pin functions but "
                    + (
                        "is not listed as a responder in the project address map. "
                        if i2c_address_map is not None
                        else "no project I2C address map is configured. "
                    )
                    + "Review whether it is a static or dynamic responder, or intentionally "
                    "outside address checking."
                ),
            )
        )
    return tuple(found)


def i2c_address_pin_coverage_candidates(
    inputs: I2cAddressCandidateInput,
) -> tuple[Candidate, ...]:
    """Prompt on bounded native address-like pins omitted from a mapped entry."""
    if inputs.address_map is None:
        return ()
    return tuple(
        I2cAddressCandidate.from_source_evidence(
            I2cUnmappedAddressPinEvidence(
                coverage=inputs.coverage,
                address_map=inputs.address_map,
                pin=pin,
            ),
            subject=f"{pin.reference}.{pin.pin.rsplit('.', 1)[1]}: address-pin map coverage",
            message=(
                f"{pin.pin} exports the bounded address-like function {pin.function!r} on "
                f"segment {pin.segment_id}, but is absent from the project address-bit map. "
                "Review the part pin role and map completeness; the function name alone does "
                "not establish that this pin straps the I2C address."
            ),
        )
        for pin in unmapped_i2c_address_pins(inputs.observed, inputs.address_map, inputs.coverage)
    )


def i2c_address_theme_candidates(
    inputs: I2cAddressCandidateInput,
) -> tuple[Candidate, ...]:
    """Preserve address-map findings followed by responder and pin coverage prompts."""
    return (
        *i2c_address_candidates(inputs.coverage),
        *i2c_responder_coverage_candidates(inputs.observed, inputs.address_map),
        *i2c_address_pin_coverage_candidates(inputs),
    )


def i2c_peer_reference_candidates(
    observed: NetlistContract,
    scan: I2cPeerReferenceScan | None = None,
    component_peer_findings: tuple[Candidate, ...] = (),
) -> tuple[Candidate, ...]:
    """Build split-reference prompts not already covered by component-peer review."""
    found: list[Candidate] = []
    reference_scan = scan or scan_i2c_peer_references(observed)
    component_peer_return_evidence = component_peer_return_reference_evidence(
        component_peer_findings
    )
    for bus in reference_scan.reviews:
        endpoints = tuple((item.reference, item.reference_pins) for item in bus.endpoints)
        if component_peer_review_covers_references(endpoints, component_peer_return_evidence):
            continue

        references = tuple(item.reference for item in bus.endpoints)
        found.append(
            I2cPeerReferenceCandidate.from_source_evidence(
                I2cPeerReferenceFindingEvidence(reference_scan, bus),
                subject=f"SDA {bus.sda_net} / SCL {bus.scl_net}: {', '.join(references)}",
                message=(
                    "Fitted ICs share the same native I2C SDA and SCL nets, and at least two "
                    "peers have explicit reference pins on separate nets. Review the approved reference or bond "
                    "policy; this heuristic does not require common grounding or prove a "
                    "physical return path."
                ),
            )
        )
    return tuple(found)
