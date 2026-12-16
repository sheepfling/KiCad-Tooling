"""Validate retained power-input singleton findings against connectivity snapshots."""

from __future__ import annotations

from .component_power_singleton import RULE_ID
from .design_lint_connectivity_snapshot_models import DesignLintConnectivitySnapshot
from .design_lint_finding_models import DesignLintFinding


def validate_power_singleton_findings(
    snapshot: DesignLintConnectivitySnapshot | None, findings: tuple[DesignLintFinding, ...]
) -> None:
    """Check the retained pin, net, type and peer membership when available."""
    seen: set[str] = set()
    for finding in findings:
        if finding.rule_id != RULE_ID:
            continue
        evidence = finding.evidence
        if set(evidence) != {"pin", "net", "nonphysical_peers"}:
            raise ValueError("Power-input singleton evidence has unexpected fields")
        pins, nets, peers = evidence["pin"], evidence["net"], evidence["nonphysical_peers"]
        if len(pins) != 1 or len(nets) != 1 or pins[0] in seen:
            raise ValueError("Power-input singleton findings require unique pins and nets")
        pin = pins[0]
        seen.add(pin)
        if tuple(sorted(set(peers))) != peers or pin in peers:
            raise ValueError("Power-input singleton peers must be unique and sorted")
        if snapshot is None:
            continue
        state = snapshot.pin_states.get(pin)
        if state is None or state.net != nets[0] or state.peers != peers:
            raise ValueError("Power-input singleton must match native connectivity")
        metadata = snapshot.pin_metadata.get(pin)
        if metadata is not None and (
            metadata.electrical_type is None or metadata.electrical_type.casefold() != "power_in"
        ):
            raise ValueError("Power-input singleton must match native power-input metadata")
