"""Suppress duplicate split-reference prompts already covered by component review."""

from __future__ import annotations

from collections.abc import Sequence

from .design_lint_types import Candidate
from .peer_reference_assignments import PeerReferencePinAssignment


def component_peer_review_covers_references(
    endpoints: Sequence[tuple[str, tuple[PeerReferencePinAssignment, ...]]],
    findings: Sequence[Candidate],
) -> bool:
    """Return whether component-peer findings cover each endpoint's split return evidence."""
    assignments: dict[str, set[str]] = {}
    for finding in findings:
        if (
            finding.rule_id != "component.peer_power_pin_assignment_divergence"
            or finding.evidence.get("peer_role") != ("ground/return",)
        ):
            continue
        for pin, nets in finding.evidence.items():
            if "." in pin and len(nets) == 1:
                assignments.setdefault(pin.casefold(), set()).add(nets[0].casefold())

    covered: dict[str, set[str]] = {}
    for reference, pins in endpoints:
        for pin in pins:
            if pin.net.casefold() in assignments.get(pin.pin.casefold(), set()):
                covered.setdefault(reference.casefold(), set()).add(pin.net.casefold())
    return (
        len(covered) == len(endpoints)
        and len({net for nets in covered.values() for net in nets}) > 1
    )
