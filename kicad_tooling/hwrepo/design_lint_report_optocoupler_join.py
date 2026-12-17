"""Validate retained optocoupler side-join findings against native evidence."""

from .component_optocoupler_isolation import RULE_ID
from .design_lint_connectivity_snapshot_models import DesignLintConnectivitySnapshot
from .design_lint_finding_models import DesignLintFinding


def validate_optocoupler_join_findings(
    snapshot: DesignLintConnectivitySnapshot | None, findings: tuple[DesignLintFinding, ...]
) -> None:
    seen: set[tuple[str, str]] = set()
    for finding in findings:
        if finding.rule_id != RULE_ID:
            continue
        evidence = finding.evidence
        if set(evidence) != {"reference", "symbol", "net", "led_pins", "transistor_pins"}:
            raise ValueError("Optocoupler join evidence has unexpected fields")
        refs, symbols, nets = evidence["reference"], evidence["symbol"], evidence["net"]
        led, transistor = evidence["led_pins"], evidence["transistor_pins"]
        if len(refs) != 1 or len(symbols) != 1 or len(nets) != 1 or not led or not transistor:
            raise ValueError("Optocoupler join requires a component, net and both sides")
        key = (refs[0], nets[0])
        if key in seen:
            raise ValueError("Optocoupler joins must have unique component nets")
        seen.add(key)
        if (
            tuple(sorted(set(led))) != led
            or tuple(sorted(set(transistor))) != transistor
            or not set(led) <= {f"{refs[0]}.1", f"{refs[0]}.2"}
            or not set(transistor) <= {f"{refs[0]}.3", f"{refs[0]}.4"}
        ):
            raise ValueError("Optocoupler join pins must match the supported sides")
        if snapshot is not None:
            for pin in (*led, *transistor):
                state = snapshot.pin_states.get(pin)
                if state is None or state.net != nets[0]:
                    raise ValueError("Optocoupler join must match native connectivity")
