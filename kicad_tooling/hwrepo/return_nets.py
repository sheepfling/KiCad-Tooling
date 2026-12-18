"""Conservative review hints for separately numbered schematic return nets."""

from __future__ import annotations

import re

from .netlist_contract_models import NetlistContract
from .return_net_models import ReturnNetGroup

_RETURN_WORDS = r"0V|GND[A-Z]?|AGND|DGND|PGND|AVSS|DVSS|VSS[A-Z]?|RTN|RETURN|GROUND|RET"
_INDEXED_NET = re.compile(r"^(?P<stem>.*?\D)[\s_./-]*(?P<index>[0-9]+)$")
_INDEX_BEFORE_RETURN = re.compile(
    rf"^(?P<stem>.+?)(?P<separator>[\s_./-]*)(?P<index>[0-9]+)"
    rf"[\s_./-]+(?P<return>{_RETURN_WORDS})$",
    re.IGNORECASE,
)
_RETURN_TOKEN = re.compile(rf"(?<![A-Z0-9])(?:{_RETURN_WORDS})(?![A-Z0-9])", re.IGNORECASE)


def is_return_like_net_name(name: str) -> bool:
    """Recognize return-like net labels for review context, not pin-role inference."""
    return _RETURN_TOKEN.search(name) is not None


def _indexed_return(name: str) -> tuple[str, str] | None:
    # These digits identify the protocol, not a numbered return domain.
    if re.fullmatch(rf"RS[\s_-]?(?:232|422|485)[\s_./-]+(?:{_RETURN_WORDS})", name, re.IGNORECASE):
        return None
    match = _INDEXED_NET.fullmatch(name)
    if match is not None:
        stem = match.group("stem").rstrip(" _./-")
        if stem and _RETURN_TOKEN.search(stem) is not None:
            return stem, match.group("index").lstrip("0") or "0"
    match = _INDEX_BEFORE_RETURN.fullmatch(name)
    if match is None:
        return None
    stem = match.group("stem").rstrip(" _./-")
    if (
        re.fullmatch(r"[A-Z][A-Z0-9]*", stem, re.IGNORECASE) is None
        or _RETURN_TOKEN.fullmatch(stem) is not None
    ):
        return None
    return f"{stem}_{match.group('return')}", match.group("index").lstrip("0") or "0"


def return_net_groups(observed: NetlistContract) -> tuple[ReturnNetGroup, ...]:
    """Find numbered sibling returns for review, without inferring electrical intent."""
    grouped: dict[str, list[tuple[str, str, str]]] = {}
    for name in sorted(observed.nets):
        indexed = _indexed_return(name)
        if indexed is None:
            continue
        stem, index = indexed
        key = re.sub(r"[\s_./-]+", "", stem).casefold()
        grouped.setdefault(key, []).append((name, index, stem))
    return tuple(
        ReturnNetGroup(
            stem=entries[0][2],
            nets={name: observed.nets[name] for name, _, _ in entries},
        )
        for _, entries in sorted(grouped.items())
        if len({index for _, index, _ in entries}) > 1
    )


def return_label_groups_without_pin_roles(observed: NetlistContract) -> tuple[ReturnNetGroup, ...]:
    """Find multiple return-like labels whose mapped pins have no named return role."""
    numbered_net_names = {name for group in return_net_groups(observed) for name in group.nets}
    candidates = {
        name: tuple(sorted(pins))
        for name, pins in sorted(observed.nets.items())
        if pins
        and _RETURN_TOKEN.search(name) is not None
        and name not in numbered_net_names
        and not any(_RETURN_TOKEN.search(observed.pin_functions.get(pin, "")) for pin in pins)
    }
    if len(candidates) < 2:
        return ()

    return (
        ReturnNetGroup(
            stem="return-like net labels without explicit pin roles",
            nets=candidates,
        ),
    )
