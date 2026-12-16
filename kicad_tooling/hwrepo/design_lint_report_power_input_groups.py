"""Validate saved power-input-only net findings against native connectivity."""

from __future__ import annotations

from .component_power_input_groups import RULE_ID
from .design_lint_connectivity_snapshot_models import DesignLintConnectivitySnapshot
from .design_lint_finding_models import DesignLintFinding


def validate_power_input_group_findings(
    snapshot: DesignLintConnectivitySnapshot | None, findings: tuple[DesignLintFinding, ...]
) -> None:
    """Require each retained group to match its complete native net membership."""
    seen: set[str] = set()
    for finding in findings:
        if finding.rule_id != RULE_ID:
            continue
        evidence = finding.evidence
        if set(evidence) != {"net", "inputs", "nonphysical_peers"}:
            raise ValueError("Power-input group evidence has unexpected fields")
        nets, inputs, peers = evidence["net"], evidence["inputs"], evidence["nonphysical_peers"]
        if len(nets) != 1 or nets[0] in seen or len(inputs) < 2:
            raise ValueError("Power-input groups require unique nets and at least two inputs")
        seen.add(nets[0])
        if (
            tuple(sorted(set(inputs))) != inputs
            or tuple(sorted(set(peers))) != peers
            or set(inputs) & set(peers)
        ):
            raise ValueError("Power-input group members must be unique and sorted")
        if snapshot is None:
            continue
        members = set(inputs) | set(peers)
        actual = {pin for pin, state in snapshot.pin_states.items() if state.net == nets[0]}
        if members != actual:
            raise ValueError("Power-input group must match native net membership")
        for pin in inputs:
            metadata = snapshot.pin_metadata.get(pin)
            if metadata is not None and (
                metadata.electrical_type is None
                or metadata.electrical_type.casefold() != "power_in"
            ):
                raise ValueError("Power-input group must match native input metadata")
