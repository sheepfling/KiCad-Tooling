"""Validate retained supply-input and signal-driver evidence."""

from .component_power_signal_driver import RULE_ID
from .design_lint_connectivity_snapshot_models import DesignLintConnectivitySnapshot
from .design_lint_finding_models import DesignLintFinding


def validate_supply_signal_drivers(
    snapshot: DesignLintConnectivitySnapshot | None, findings: tuple[DesignLintFinding, ...]
) -> None:
    seen: set[str] = set()
    for finding in findings:
        if finding.rule_id != RULE_ID:
            continue
        evidence = finding.evidence
        if set(evidence) != {"net", "supply_inputs", "signal_drivers"} or len(evidence["net"]) != 1:
            raise ValueError("Supply signal driver evidence requires one net")
        net = evidence["net"][0]
        inputs, drivers = evidence["supply_inputs"], evidence["signal_drivers"]
        if (
            net in seen
            or not inputs
            or not drivers
            or tuple(sorted(set(inputs))) != inputs
            or tuple(sorted(set(drivers))) != drivers
            or set(inputs) & set(drivers)
            or not any(
                a.rpartition(".")[0] != b.rpartition(".")[0] for a in inputs for b in drivers
            )
        ):
            raise ValueError("Supply signal driver evidence requires distinct ordered pins")
        seen.add(net)
        if snapshot is None:
            continue
        for pins, types in (
            (inputs, {"power_in"}),
            (drivers, {"output", "tri_state", "open_collector", "open_emitter"}),
        ):
            for pin in pins:
                state, metadata = snapshot.pin_states.get(pin), snapshot.pin_metadata.get(pin)
                if (
                    state is None
                    or state.net != net
                    or metadata is None
                    or metadata.electrical_type not in types
                ):
                    raise ValueError(
                        "Supply signal driver must match native connectivity and types"
                    )
