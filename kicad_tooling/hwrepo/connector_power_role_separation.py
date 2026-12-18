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


def common_power_role_issues(
    pins: tuple[ConnectorMappedPinEvidence, ...], *, supply: bool, return_: bool
) -> tuple[str, ...]:
    """Require each requested role to occupy one native net within a connector."""
    issues: list[str] = []
    for role, required in (("supply", supply), ("return", return_)):
        if not required:
            continue
        members = tuple(pin for pin in pins if pin.role == role)
        if not members:
            issues.append(f"Common {role} policy requires a mapped {role} role")
            continue
        if any(len(pin.nets) != 1 for pin in members):
            issues.append(f"Common {role} policy requires one native net for each mapped contact")
            continue
        nets = {pin.nets[0] for pin in members}
        if len(nets) != 1:
            issues.append(
                f"Mapped {role} contacts {', '.join(sorted(pin.component_pin for pin in members))} "
                f"span native nets {', '.join(sorted(nets))}; one common net is required"
            )
    return tuple(issues)


def common_power_domain_issues(pins: tuple[ConnectorMappedPinEvidence, ...]) -> tuple[str, ...]:
    """Require each reviewed role/domain pair to share a net within the connector."""
    groups: dict[tuple[str, str], list[ConnectorMappedPinEvidence]] = defaultdict(list)
    issues: list[str] = []
    if not any(pin.role in {"supply", "return"} for pin in pins):
        issues.append("Common power domains require mapped supply or return roles")
    for pin in pins:
        if pin.role not in {"supply", "return"}:
            continue
        if not pin.voltage_domain or len(pin.nets) != 1:
            issues.append(f"{pin.component_pin} requires a power domain and one native net")
            continue
        groups[pin.role, pin.voltage_domain].append(pin)
    for (role, domain), members in sorted(groups.items()):
        nets = {pin.nets[0] for pin in members}
        if len(nets) > 1:
            issues.append(
                f"Mapped {role} domain {domain} contacts "
                f"{', '.join(sorted(pin.component_pin for pin in members))} span native nets "
                f"{', '.join(sorted(nets))}; one common net is required"
            )
    return tuple(issues)


def separate_power_domain_issues(pins: tuple[ConnectorMappedPinEvidence, ...]) -> tuple[str, ...]:
    """Reject shared native nets across explicitly separated mapped power domains."""
    groups: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    issues: list[str] = []
    if not any(pin.role in {"supply", "return"} for pin in pins):
        issues.append("Separate power domains require mapped supply or return roles")
    for pin in pins:
        if pin.role not in {"supply", "return"}:
            continue
        if not pin.voltage_domain or len(pin.nets) != 1:
            issues.append(f"{pin.component_pin} requires a power domain and one native net")
            continue
        groups[pin.nets[0]][pin.voltage_domain].append(pin.component_pin)
    for net, domains in sorted(groups.items()):
        if len(domains) > 1:
            issues.append(
                f"Native net {net} joins reviewed power domains {', '.join(sorted(domains))} "
                f"at {', '.join(sorted(pin for members in domains.values() for pin in members))}"
            )
    return tuple(issues)
