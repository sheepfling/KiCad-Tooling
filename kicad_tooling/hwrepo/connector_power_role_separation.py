"""Check reviewed connector supply and return separation on native nets."""

from collections import defaultdict

from .connector_coverage_models import ConnectorMappedPinEvidence


def separate_power_role_issues(pins: tuple[ConnectorMappedPinEvidence, ...]) -> tuple[str, ...]:
    """Require assigned supply and return roles on distinct schematic nets."""
    roles: dict[str, dict[str, list[str]]] = defaultdict(lambda: {"supply": [], "return": []})
    issues: list[str] = []
    for role in ("supply", "return"):
        if not any(pin.role == role for pin in pins):
            issues.append(f"Power separation requires at least one mapped {role} role")
    for pin in pins:
        if pin.role not in {"supply", "return"}:
            continue
        if len(pin.nets) != 1:
            issues.append(
                f"{pin.component_pin} mapped {pin.role} requires one native net for separation"
            )
            continue
        roles[pin.nets[0]][pin.role].append(pin.component_pin)
    for net, members in sorted(roles.items()):
        if members["supply"] and members["return"]:
            issues.append(
                f"Mapped supply {', '.join(sorted(members['supply']))} and return "
                f"{', '.join(sorted(members['return']))} share native net {net}"
            )
    return tuple(issues)
