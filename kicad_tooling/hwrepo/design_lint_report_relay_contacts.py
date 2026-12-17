"""Validate retained relay contact join evidence."""

from .component_relay_contacts import RULE_ID
from .design_lint_connectivity_snapshot_models import DesignLintConnectivitySnapshot
from .design_lint_finding_models import DesignLintFinding


def validate_relay_contact_findings(
    snapshot: DesignLintConnectivitySnapshot | None, findings: tuple[DesignLintFinding, ...]
) -> None:
    seen: set[str] = set()
    for finding in findings:
        if finding.rule_id != RULE_ID:
            continue
        evidence = finding.evidence
        if set(evidence) != {"reference", "symbol", "net", "common_pin", "switched_pins"}:
            raise ValueError("Relay contact evidence has unexpected fields")
        refs, symbols, nets = evidence["reference"], evidence["symbol"], evidence["net"]
        common, switched = evidence["common_pin"], evidence["switched_pins"]
        if (
            len(refs) != 1
            or len(symbols) != 1
            or len(nets) != 1
            or len(common) != 1
            or not switched
        ):
            raise ValueError("Relay contact evidence is incomplete")
        if refs[0] in seen:
            raise ValueError("Relay contact findings must have unique components")
        seen.add(refs[0])
        if (
            symbols[0].casefold() != "relay:relay_spdt"
            or common != (f"{refs[0]}.11",)
            or tuple(sorted(set(switched))) != switched
            or not set(switched) <= {f"{refs[0]}.12", f"{refs[0]}.14"}
        ):
            raise ValueError("Relay contact pins must match supported terminals")
        if snapshot is not None:
            for pin in (*common, *switched):
                state = snapshot.pin_states.get(pin)
                if state is None or state.net != nets[0]:
                    raise ValueError("Relay contact join must match native connectivity")
