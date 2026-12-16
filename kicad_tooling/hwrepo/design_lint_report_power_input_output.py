"""Validate retained same-net power input/output findings."""

from __future__ import annotations

from .component_power_input_output import RULE_ID
from .design_lint_connectivity_snapshot_models import DesignLintConnectivitySnapshot
from .design_lint_finding_models import DesignLintFinding


def validate_power_input_output_findings(
    snapshot: DesignLintConnectivitySnapshot | None, findings: tuple[DesignLintFinding, ...]
) -> None:
    """Check exact input/output membership against retained native connectivity."""
    seen: set[tuple[str, str]] = set()
    for finding in findings:
        if finding.rule_id != RULE_ID:
            continue
        evidence = finding.evidence
        if set(evidence) != {"reference", "symbol", "net", "inputs", "outputs"}:
            raise ValueError("Power input/output evidence has unexpected fields")
        refs, symbols, nets = evidence["reference"], evidence["symbol"], evidence["net"]
        inputs, outputs = evidence["inputs"], evidence["outputs"]
        if len(refs) != 1 or len(symbols) != 1 or len(nets) != 1 or not inputs or not outputs:
            raise ValueError("Power input/output evidence requires a component, net and both roles")
        key = (refs[0], nets[0])
        if key in seen:
            raise ValueError("Power input/output findings must have unique component nets")
        seen.add(key)
        if (
            tuple(sorted(set(inputs))) != inputs
            or tuple(sorted(set(outputs))) != outputs
            or set(inputs) & set(outputs)
            or any(pin.rpartition(".")[0] != refs[0] for pin in (*inputs, *outputs))
        ):
            raise ValueError("Power input/output pins must be distinct and belong to the component")
        if snapshot is None:
            continue
        for pins, kind in ((inputs, "power_in"), (outputs, "power_out")):
            for pin in pins:
                state = snapshot.pin_states.get(pin)
                metadata = snapshot.pin_metadata.get(pin)
                if state is None or state.net != nets[0]:
                    raise ValueError("Power input/output must match native connectivity")
                if metadata is not None and metadata.electrical_type != kind:
                    raise ValueError("Power input/output must match native pin types")
