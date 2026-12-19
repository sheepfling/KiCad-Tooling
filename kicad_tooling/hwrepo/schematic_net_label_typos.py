"""Review narrowly similar native net labels within one sheet scope."""

from collections import defaultdict

from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract
from .schematic_net_label_spelling import NET_LABEL_LETTERS, net_label_parts, net_label_typo_kind
from .schematic_net_label_typo_evidence import (
    NetLabelTypoCandidate,
    NetLabelTypoEvidence,
    NetLabelTypoSource,
)


def schematic_net_label_typo_candidates(observed: NetlistContract) -> tuple[Candidate, ...]:
    """Find one-letter substitutions and adjacent transpositions in a scope."""
    buckets: dict[tuple[str, int, int, str], list[tuple[str, str]]] = defaultdict(list)
    labels: dict[str, str] = {}
    exact: dict[tuple[str, str], str] = {}
    pairs: set[tuple[str, str]] = set()
    for name in sorted(observed.nets):
        parts = net_label_parts(name)
        if parts is None:
            continue
        scope, label = parts
        labels[name] = label
        for index, char in enumerate(label):
            if char not in NET_LABEL_LETTERS:
                continue
            key = (scope, len(label), index, label[:index] + "*" + label[index + 1 :])
            for previous, _ in buckets[key]:
                pairs.add((previous, name))
            buckets[key].append((name, label))
        for index in range(len(label) - 1):
            if label[index] in NET_LABEL_LETTERS and label[index + 1] in NET_LABEL_LETTERS:
                swapped = label[:index] + label[index + 1] + label[index] + label[index + 2 :]
                # Look up the exact swapped label through the same indexed scope.
                previous = exact.get((scope, swapped))
                if previous is not None:
                    pairs.add((previous, name))
        exact[scope, label] = name
    matches = tuple(
        (left, right, kind)
        for left, right in sorted(pairs)
        if (kind := net_label_typo_kind(labels[left], labels[right])) is not None
    )
    if not matches:
        return ()
    source = NetLabelTypoSource(observed)
    return tuple(
        NetLabelTypoCandidate.from_source_evidence(NetLabelTypoEvidence(source, left, right, kind))
        for left, right, kind in matches
    )
