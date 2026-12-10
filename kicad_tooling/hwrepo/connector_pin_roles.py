"""Canonical role classification for native connector pin functions."""

from __future__ import annotations

import re
from collections.abc import Mapping
from types import MappingProxyType
from typing import Literal, TypeAlias, cast

RETURN_FUNCTIONS = frozenset(
    {
        "0v",
        "gnd",
        "gnda",
        "gndd",
        "gndp",
        "ground",
        "agnd",
        "dgnd",
        "pgnd",
        "analogground",
        "digitalground",
        "powerground",
        "signalgnd",
        "signalground",
        "vss",
        "vssa",
        "vssd",
        "vssp",
        "rtn",
        "return",
    }
)
SHIELD_FUNCTIONS = frozenset({"shield", "chassis", "earth", "frame", "fg"})

PowerFunctionKey: TypeAlias = Literal[
    "pwr",
    "vin",
    "vcc",
    "vdd",
    "vbus",
    "supply",
    "vccio",
    "vddio",
    "5v",
    "3v3",
    "1v8",
    "2v5",
    "12v",
    "24v",
]

_POWER_FUNCTIONS: Mapping[str, PowerFunctionKey] = MappingProxyType(
    cast(
        Mapping[str, PowerFunctionKey],
        {
            "pwr": "pwr",
            "power": "pwr",
            "vin": "vin",
            "vcc": "vcc",
            "vdd": "vdd",
            "vbus": "vbus",
            "supply": "supply",
            "vsupply": "supply",
            "vccio": "vccio",
            "vddio": "vddio",
            "5v": "5v",
            "3v3": "3v3",
            "3.3v": "3v3",
            "1v8": "1v8",
            "1.8v": "1v8",
            "2v5": "2v5",
            "2.5v": "2v5",
            "12v": "12v",
            "24v": "24v",
        },
    )
)

_CONNECTOR_POWER_ROLE_MODIFIERS = frozenset(
    {
        "detect",
        "en",
        "enable",
        "feedback",
        "monitor",
        "n",
        "pg",
        "neg",
        "negative",
        "minus",
        "sense",
        "status",
        "switch",
        "switched",
    }
)


def is_return_function(function: str) -> bool:
    """Recognize return names while excluding contacts explicitly marked as shield."""
    compact = re.sub(r"[\s_./-]+", "", function).casefold()
    if re.sub(r"\d+$", "", compact) in RETURN_FUNCTIONS:
        return True

    tokens = tuple(
        re.sub(r"\d+$", "", token).casefold()
        for token in re.findall(r"[A-Z0-9]+", function, re.IGNORECASE)
    )
    if any(token in SHIELD_FUNCTIONS for token in tokens):
        return False
    return any(token in RETURN_FUNCTIONS for token in tokens)


def is_shield_function(function: str) -> bool:
    """Recognize native pin functions that identify a chassis or shield contact."""
    compact = re.sub(r"[\s_./-]+", "", function).casefold()
    return re.sub(r"\d+$", "", compact) in SHIELD_FUNCTIONS


def power_function_key(function: str) -> PowerFunctionKey | None:
    """Return a narrow supply-pin category, preserving rail identity."""
    compact = re.sub(r"[\s_/]+", "", function).casefold()
    if compact.startswith("-"):
        return None
    compact = compact.removeprefix("+")
    return _POWER_FUNCTIONS.get(compact)


def connector_power_function_key(function: str) -> PowerFunctionKey | None:
    """Return an unambiguous connector power category for a native pin function."""
    exact = power_function_key(function)
    if exact is not None:
        return exact
    tokens = tuple(token.casefold() for token in re.split(r"[\s_/]+", function.strip()) if token)
    categories: tuple[PowerFunctionKey, ...] = tuple(
        key for token in tokens if (key := power_function_key(token)) is not None
    )
    if not categories or is_return_function(function):
        return None
    if any(
        re.sub(r"\d+$", "", token) in (SHIELD_FUNCTIONS | _CONNECTOR_POWER_ROLE_MODIFIERS)
        or token.startswith("-")
        for token in tokens
    ):
        return None
    if len(set(categories)) != 1:
        return None
    return categories[0]


def is_named_supply_function(function: str) -> bool:
    """Recognize native pin functions that name a power-supply contact."""
    compact = re.sub(r"[\s_/]+", "", function).casefold()
    compact = compact.removeprefix("+").removeprefix("-")
    return compact in _POWER_FUNCTIONS
