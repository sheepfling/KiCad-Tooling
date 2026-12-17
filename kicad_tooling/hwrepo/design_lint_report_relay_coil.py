"""Validate retained relay coil review evidence."""

from .component_relay_suppression import RULE_ID
from .design_lint_connectivity_snapshot_models import DesignLintConnectivitySnapshot
from .design_lint_finding_models import DesignLintFinding


def validate_relay_coil_findings(
    snapshot: DesignLintConnectivitySnapshot | None, findings: tuple[DesignLintFinding, ...]
) -> None:
    seen: set[str] = set()
    for finding in findings:
        if finding.rule_id != RULE_ID:
            continue
        evidence = finding.evidence
        if set(evidence) != {"reference", "symbol", "coil_pins", "coil_nets"}:
            raise ValueError("Relay coil evidence has unexpected fields")
        refs, symbols = evidence["reference"], evidence["symbol"]
        pins, nets = evidence["coil_pins"], evidence["coil_nets"]
        if len(refs) != 1 or len(symbols) != 1 or len(pins) != 2 or len(nets) != 2:
            raise ValueError("Relay coil evidence is incomplete")
        if refs[0] in seen:
            raise ValueError("Relay coil findings must have unique components")
        seen.add(refs[0])
        if (
            symbols[0].casefold() != "relay:relay_spdt"
            or pins != (f"{refs[0]}.A1", f"{refs[0]}.A2")
            or nets[0] == nets[1]
        ):
            raise ValueError("Relay coil evidence must identify distinct supported terminals")
        if snapshot is not None:
            for pin, net in zip(pins, nets, strict=True):
                state = snapshot.pin_states.get(pin)
                if state is None or state.net != net:
                    raise ValueError("Relay coil must match native connectivity")
