"""Validate retained relay diode orientation evidence."""

from .component_relay_diode_orientation import RULE_ID
from .design_lint_connectivity_snapshot_models import DesignLintConnectivitySnapshot
from .design_lint_finding_models import DesignLintFinding


def validate_relay_diode_findings(
    snapshot: DesignLintConnectivitySnapshot | None, findings: tuple[DesignLintFinding, ...]
) -> None:
    seen: set[tuple[str, str]] = set()
    for finding in findings:
        if finding.rule_id != RULE_ID:
            continue
        evidence = finding.evidence
        fields = ("relay", "diode", "anode", "cathode", "anode_net", "cathode_net")
        if set(evidence) != set(fields) or any(len(evidence[key]) != 1 for key in fields):
            raise ValueError("Relay diode evidence is incomplete")
        relay, diode, anode, cathode, anet, knet = (evidence[key][0] for key in fields)
        if (relay, diode) in seen:
            raise ValueError("Relay diode findings must have unique pairs")
        seen.add((relay, diode))
        if (
            anode == cathode
            or anode.rpartition(".")[0] != diode
            or cathode.rpartition(".")[0] != diode
            or anet == knet
        ):
            raise ValueError("Relay diode terminals must be distinct and belong to the diode")
        if snapshot is not None:
            coil = [snapshot.pin_states.get(f"{relay}.{pin}") for pin in ("A1", "A2")]
            if any(state is None for state in coil) or {
                state.net for state in coil if state is not None
            } != {anet, knet}:
                raise ValueError("Relay coil must match diode connectivity")
            for pin, net, role in ((anode, anet, "a"), (cathode, knet, "k")):
                state = snapshot.pin_states.get(pin)
                metadata = snapshot.pin_metadata.get(pin)
                if state is None or state.net != net:
                    raise ValueError("Relay diode must match native connectivity")
                if metadata is not None and (metadata.function or "").casefold() != role:
                    raise ValueError("Relay diode must match native terminal roles")
