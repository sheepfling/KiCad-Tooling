"""Check explicitly grouped connector power domains across connector references."""

from collections import defaultdict
from types import MappingProxyType

from .connector_coverage_models import (
    ConnectorCoverageEntry,
    ConnectorCoverageReport,
    ConnectorInterfaceReview,
    ConnectorMappedPinEvidenceByComponentPin,
)
from .connector_power_group_common import common_group_power_issues
from .connector_power_group_members import power_group_membership_issue
from .connector_power_role_separation import separate_power_role_issues
from .connector_review_identity import duplicate_connector_review_references


def check_power_domain_groups(
    entries: tuple[ConnectorCoverageEntry, ...], reviews: tuple[ConnectorInterfaceReview, ...]
) -> tuple[ConnectorCoverageEntry, ...]:
    """Mark conflicting reviewed group members incomplete without changing their maps."""
    by_ref = {review.reference.casefold(): review for review in reviews}
    groups: dict[str, list[ConnectorCoverageEntry]] = defaultdict(list)
    for entry in entries:
        review = by_ref.get(entry.reference.casefold())
        if review and review.power_domain_comparison_group:
            groups[review.power_domain_comparison_group].append(entry)
    issues: dict[str, list[str]] = defaultdict(list)
    duplicates = duplicate_connector_review_references(reviews)
    ambiguous_groups = {
        review.power_domain_comparison_group
        for review in reviews
        if review.reference.casefold() in duplicates and review.power_domain_comparison_group
    }
    for group, members in sorted(groups.items()):
        if group in ambiguous_groups:
            for member in members:
                issues[member.reference].append(
                    f"Power comparison group {group} contains a duplicate connector review"
                )
            continue
        membership_issue = power_group_membership_issue(members)
        if membership_issue:
            for member in members:
                issues[member.reference].append(membership_issue)
            continue
        if any(member.status != "COVERED" for member in members):
            for member in members:
                if member.status == "COVERED":
                    issues[member.reference].append(
                        f"Power comparison group {group} requires complete coverage of every member"
                    )
            continue
        if len({member.reference.casefold() for member in members}) < 2:
            for member in members:
                issues[member.reference].append(
                    f"Power comparison group {group} requires at least two distinct connectors"
                )
            continue
        policies = {
            (
                member.require_group_common_power_domains,
                member.require_separate_power_domains,
                member.require_group_separate_power_roles,
            )
            for member in members
        }
        if len(policies) != 1:
            for member in members:
                issues[member.reference].append(
                    f"Power comparison group {group} requires consistent group policies"
                )
            continue
        for member in members:
            if not any(pin.role in {"supply", "return"} for pin in member.mapped_pins):
                issues[member.reference].append(
                    f"Power comparison group {group} requires mapped power roles on each connector"
                )
        pins = tuple(pin for member in members for pin in member.mapped_pins)
        if any(member.require_group_common_power_domains for member in members):
            for reference, message in common_group_power_issues(group, pins):
                issues[reference].append(message)
        if any(member.require_group_separate_power_roles for member in members):
            for message in separate_power_role_issues(pins):
                for member in members:
                    issues[member.reference].append(f"Power comparison group {group}: {message}")
        if not any(member.require_separate_power_domains for member in members):
            continue
        nets: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
        for member in members:
            for pin in member.mapped_pins:
                if pin.role in {"supply", "return"} and pin.voltage_domain and len(pin.nets) == 1:
                    nets[pin.nets[0]][pin.voltage_domain].append(pin.component_pin)
        for net, domains in sorted(nets.items()):
            if len(domains) < 2:
                continue
            for pins in domains.values():
                for pin in pins:
                    reference = pin.rpartition(".")[0]
                    issues[reference].append(
                        f"Power comparison group {group}: native net {net} joins reviewed domains "
                        f"{', '.join(sorted(domains))} at "
                        f"{', '.join(sorted(p for values in domains.values() for p in values))}"
                    )
    return tuple(
        entry.model_copy(
            update={
                "status": "INCOMPLETE",
                "issues": (*entry.issues, *dict.fromkeys(issues[entry.reference])),
            }
        )
        if entry.reference in issues
        else entry
        for entry in entries
    )


def current_power_group_evidence(
    coverage: ConnectorCoverageReport, evidence: ConnectorMappedPinEvidenceByComponentPin
) -> ConnectorMappedPinEvidenceByComponentPin:
    """Discard grouped mappings if any member is stale or the current nets conflict."""
    groups: dict[str, list[ConnectorCoverageEntry]] = defaultdict(list)
    for entry in coverage.entries:
        if entry.power_domain_comparison_group:
            groups[entry.power_domain_comparison_group].append(entry)
    rejected: set[str] = set()
    for group, members in groups.items():
        pins = tuple(pin for member in members for pin in member.mapped_pins)
        stale = len({member.reference.casefold() for member in members}) < 2 or any(
            member.status != "COVERED"
            or not member.mapped_pins
            or any(evidence.get(pin.component_pin) != pin for pin in member.mapped_pins)
            for member in members
        )
        domains: dict[str, set[str]] = defaultdict(set)
        for pin in pins:
            if pin.role in {"supply", "return"} and pin.voltage_domain and len(pin.nets) == 1:
                domains[pin.nets[0]].add(pin.voltage_domain)
        policy_mismatch = (
            len(
                {
                    (
                        m.require_group_common_power_domains,
                        m.require_separate_power_domains,
                        m.require_group_separate_power_roles,
                    )
                    for m in members
                }
            )
            != 1
        )
        missing_roles = any(
            not any(p.role in {"supply", "return"} for p in m.mapped_pins) for m in members
        )
        separation_conflict = any(m.require_separate_power_domains for m in members) and any(
            len(values) > 1 for values in domains.values()
        )
        common_conflict = any(m.require_group_common_power_domains for m in members) and bool(
            common_group_power_issues(group, pins)
        )
        role_conflict = any(m.require_group_separate_power_roles for m in members) and bool(
            separate_power_role_issues(pins)
        )
        if (
            role_conflict
            or stale
            or policy_mismatch
            or missing_roles
            or separation_conflict
            or common_conflict
            or power_group_membership_issue(members) is not None
        ):
            rejected.update(pin.component_pin for pin in pins)
    return MappingProxyType({pin: item for pin, item in evidence.items() if pin not in rejected})
