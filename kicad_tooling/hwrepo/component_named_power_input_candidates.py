"""Canonical candidate renderer for named component power-input peers."""

from __future__ import annotations

from typing import TypeAlias, assert_never

from .design_lint_component_peer_candidate_evidence import (
    NamedPowerInputAllOpenEvidence,
    NamedPowerInputDivergenceEvidence,
    NamedPowerInputOpenEvidence,
    PowerInputPeerCandidate,
)

NamedPowerInputEvidence: TypeAlias = (
    NamedPowerInputDivergenceEvidence | NamedPowerInputOpenEvidence | NamedPowerInputAllOpenEvidence
)


def named_power_input_peer_candidate(
    source: NamedPowerInputEvidence,
) -> PowerInputPeerCandidate:
    """Build the established review candidate from one named power-input scan row."""
    outlier = source.outlier
    peer_identity = (
        outlier.peer_identity if outlier.peer_identity_basis == "part_id" else outlier.symbol
    )
    match source:
        case NamedPowerInputDivergenceEvidence():
            suffix = "named power-input peer assignments differ"
            message = (
                "Comparable fitted non-connector components use the same explicit, "
                "unrecognized native power_in pin function but assign it to different nets. "
                "Review whether the separate domains are intentional or a connection is "
                "missing; matching peer metadata does not establish that the nets must be "
                "common."
            )
        case NamedPowerInputOpenEvidence():
            suffix = "power-input peer assignment is open"
            message = (
                "Comparable fitted non-connector components use this same, unrecognized native "
                "power_in pin function, but at least one peer has no net assignment. Review "
                "whether the open pin is intentionally unused or a supply connection is "
                "missing; matching part metadata is a review clue and does not establish that "
                "peer pins must share a net."
            )
        case NamedPowerInputAllOpenEvidence():
            suffix = "named power-input peer pin is open on every fitted peer"
            message = (
                "Comparable fitted non-connector components use the same explicit, "
                "unrecognized native power_in function, but every peer pin is open. "
                "Review the approved part requirements for an intentionally unused "
                "pin or a missing connection; matching peer metadata does not establish "
                "that the pin must be connected."
            )
        case _ as unreachable:
            assert_never(unreachable)
    return PowerInputPeerCandidate.from_source_evidence(
        source,
        subject=(f"{peer_identity} pin {outlier.pin_number} ({outlier.pin_function}): {suffix}"),
        message=message,
    )
