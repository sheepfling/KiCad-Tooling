"""Review narrowly similar native net labels within one sheet scope."""

from collections import defaultdict
from string import ascii_letters

from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract
from .netlist_pins import is_native_unconnected_net_name

_LETTERS = frozenset(ascii_letters)


def _label_parts(name: str) -> tuple[str, str] | None:
    scope, _, label = name.rpartition("/")
    if (
        len(label) < 5
        or label.casefold().startswith("net-(")
        or is_native_unconnected_net_name(label)
    ):
        return None
    return scope, label


def _typo_kind(left: str, right: str) -> str | None:
    differences = [i for i, (a, b) in enumerate(zip(left, right, strict=True)) if a != b]
    if left.casefold() == right.casefold():
        return None
    if len(differences) == 1:
        index = differences[0]
        if left[index] in _LETTERS and right[index] in _LETTERS:
            return "alphabetic substitution"
    if len(differences) == 2:
        first, second = differences
        if (
            second == first + 1
            and left[first] in _LETTERS
            and left[second] in _LETTERS
            and left[first] == right[second]
            and left[second] == right[first]
        ):
            return "adjacent transposition"
    return None


def schematic_net_label_typo_candidates(observed: NetlistContract) -> tuple[Candidate, ...]:
    """Find one-letter substitutions and adjacent transpositions in a scope."""
    buckets: dict[tuple[str, int, int, str], list[tuple[str, str]]] = defaultdict(list)
    labels: dict[str, str] = {}
    exact: dict[tuple[str, str], str] = {}
    pairs: set[tuple[str, str]] = set()
    for name in sorted(observed.nets):
        parts = _label_parts(name)
        if parts is None:
            continue
        scope, label = parts
        labels[name] = label
        for index, char in enumerate(label):
            if char not in _LETTERS:
                continue
            key = (scope, len(label), index, label[:index] + "*" + label[index + 1 :])
            for previous, _ in buckets[key]:
                pairs.add((previous, name))
            buckets[key].append((name, label))
        for index in range(len(label) - 1):
            if label[index] in _LETTERS and label[index + 1] in _LETTERS:
                swapped = label[:index] + label[index + 1] + label[index] + label[index + 2 :]
                # Look up the exact swapped label through the same indexed scope.
                previous = exact.get((scope, swapped))
                if previous is not None:
                    pairs.add((previous, name))
        exact[scope, label] = name
    findings: list[Candidate] = []
    for left, right in sorted(pairs):
        kind = _typo_kind(labels[left], labels[right])
        if kind is not None:
            findings.append(
                Candidate(
                    rule_id="schematic.net_label_typo",
                    subject=f"net label spelling: {left} / {right}",
                    message=(
                        f"These native net labels differ by an {kind}. Review whether the "
                        "separate nets are intentional. No connection is inferred."
                    ),
                    evidence={
                        f"net:{name}": tuple(sorted(observed.nets[name])) for name in (left, right)
                    },
                )
            )
    return tuple(findings)
