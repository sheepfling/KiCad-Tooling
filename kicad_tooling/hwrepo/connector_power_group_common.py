"""Check common role/domain nets in explicitly reviewed connector groups."""

from collections import defaultdict

from .connector_coverage_models import ConnectorMappedPinEvidence


def common_group_power_issues(
    group: str, pins: tuple[ConnectorMappedPinEvidence, ...]
) -> tuple[tuple[str, str], ...]:
    """Return affected references and diagnostics for split or unassigned domains."""
    groups: dict[tuple[str, str], list[ConnectorMappedPinEvidence]] = defaultdict(list)
    issues: list[tuple[str, str]] = []
    for pin in pins:
        if pin.role not in {"supply", "return"}:
            continue
        reference = pin.component_pin.rpartition(".")[0]
        if not pin.voltage_domain or len(pin.nets) != 1:
            issues.append(
                (
                    reference,
                    (
                        f"Power comparison group {group}: {pin.component_pin} "
                        "requires a power domain and one native net"
                    ),
                )
            )
            continue
        groups[pin.role, pin.voltage_domain].append(pin)
    if not groups and not issues:
        issues.extend(
            (ref, f"Power comparison group {group} requires mapped power roles")
            for ref in sorted({p.component_pin.rpartition(".")[0] for p in pins})
        )
    shared_references: set[str] = set()
    for members in groups.values():
        references = {pin.component_pin.rpartition(".")[0] for pin in members}
        if len(references) >= 2:
            shared_references.update(references)
    if groups:
        for reference in sorted(
            {pin.component_pin.rpartition(".")[0] for pin in pins} - shared_references
        ):
            issues.append(
                (
                    reference,
                    f"Power comparison group {group} requires a shared role and domain across connectors",
                )
            )
    for (role, domain), members in sorted(groups.items()):
        nets = {pin.nets[0] for pin in members}
        if len(nets) <= 1:
            continue
        message = (
            f"Power comparison group {group}: {role} domain {domain} spans native nets "
            f"{', '.join(sorted(nets))} at "
            f"{', '.join(sorted(pin.component_pin for pin in members))}"
        )
        issues.extend(
            (ref, message)
            for ref in sorted({pin.component_pin.rpartition(".")[0] for pin in members})
        )
    return tuple(issues)
