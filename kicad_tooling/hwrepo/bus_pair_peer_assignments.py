"""Shared exact-net comparison for complementary bus pin pairs."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BusPairAssignment:
    """One source component's explicit complementary pin assignments."""

    reference: str
    first_pin: str
    first_role: str
    first_net: str
    second_pin: str
    second_role: str
    second_net: str


@dataclass(frozen=True, slots=True)
class BusPairAssignmentDivergence:
    """Peers that share one named side and split the complementary side."""

    shared_role: str
    shared_net: str
    complementary_role: str
    complementary_nets: tuple[str, ...]
    participants: tuple[str, ...]


def shared_line_assignment_divergences(
    assignments: tuple[BusPairAssignment, ...],
) -> tuple[BusPairAssignmentDivergence, ...]:
    """Find exact shared-line groups with multiple complementary net names."""
    groups: dict[tuple[str, str], list[BusPairAssignment]] = defaultdict(list)
    for assignment in assignments:
        groups[(assignment.first_role, assignment.first_net)].append(assignment)
        groups[(assignment.second_role, assignment.second_net)].append(assignment)

    divergences: list[BusPairAssignmentDivergence] = []
    for (shared_role, shared_net), peers in sorted(groups.items()):
        if len(peers) < 2:
            continue
        complementary_roles = {
            item.second_role if item.first_role == shared_role else item.first_role
            for item in peers
        }
        if len(complementary_roles) != 1:
            continue
        complementary_role = next(iter(complementary_roles))
        complementary_nets = tuple(
            sorted(
                {
                    item.second_net if item.first_role == shared_role else item.first_net
                    for item in peers
                },
                key=lambda item: (item.casefold(), item),
            )
        )
        if len(complementary_nets) < 2:
            continue
        participants = tuple(
            sorted(
                (
                    f"{item.reference}:{item.first_pin}={item.first_role}/{item.first_net};"
                    f"{item.second_pin}={item.second_role}/{item.second_net}"
                    for item in peers
                ),
                key=lambda item: (item.casefold(), item),
            )
        )
        divergences.append(
            BusPairAssignmentDivergence(
                shared_role=shared_role,
                shared_net=shared_net,
                complementary_role=complementary_role,
                complementary_nets=complementary_nets,
                participants=participants,
            )
        )
    return tuple(divergences)
