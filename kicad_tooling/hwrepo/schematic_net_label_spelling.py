"""Bounded spelling comparisons for native net labels."""

from string import ascii_letters

from .netlist_pins import is_native_unconnected_net_name

NET_LABEL_LETTERS = frozenset(ascii_letters)


def net_label_parts(name: str) -> tuple[str, str] | None:
    scope, separator, label = name.rpartition("/")
    if (
        len(label) < 5
        or label.casefold().startswith("net-(")
        or is_native_unconnected_net_name(label)
    ):
        return None
    return scope + separator, label


def net_label_typo_kind(left: str, right: str) -> str | None:
    if len(left) != len(right):
        return None
    differences = [i for i, (a, b) in enumerate(zip(left, right, strict=True)) if a != b]
    if left.casefold() == right.casefold():
        return None
    if len(differences) == 1:
        index = differences[0]
        if left[index] in NET_LABEL_LETTERS and right[index] in NET_LABEL_LETTERS:
            return "alphabetic substitution"
    if len(differences) == 2:
        first, second = differences
        if (
            second == first + 1
            and left[first] in NET_LABEL_LETTERS
            and left[second] in NET_LABEL_LETTERS
            and left[first] == right[second]
            and left[second] == right[first]
        ):
            return "adjacent transposition"
    return None
