"""Validate retained shared power-output evidence."""

from .component_power_output_groups import RULE_ID
from .design_lint_connectivity_snapshot_models import DesignLintConnectivitySnapshot
from .design_lint_finding_models import DesignLintFinding


def validate_shared_power_outputs(
    snapshot: DesignLintConnectivitySnapshot | None, findings: tuple[DesignLintFinding, ...]
) -> None:
    """Require distinct fitted components and matching native output assignments."""
    seen: set[str] = set()
    for finding in findings:
        if finding.rule_id != RULE_ID:
            continue
        evidence = finding.evidence
        if set(evidence) != {"net", "outputs"} or len(evidence["net"]) != 1:
            raise ValueError("Shared power output evidence requires one net")
        net, pins = evidence["net"][0], evidence["outputs"]
        if (
            net in seen
            or tuple(sorted(set(pins))) != pins
            or len({pin.rpartition(".")[0].casefold() for pin in pins}) < 2
        ):
            raise ValueError("Shared power outputs must be unique and span distinct components")
        seen.add(net)
        if snapshot is None:
            continue
        for pin in pins:
            state, metadata = snapshot.pin_states.get(pin), snapshot.pin_metadata.get(pin)
            if (
                state is None
                or state.net != net
                or metadata is None
                or metadata.electrical_type != "power_out"
            ):
                raise ValueError("Shared power outputs must match native connectivity and types")
