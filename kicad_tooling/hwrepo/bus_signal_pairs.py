"""Bus signal pairs for deterministic KiCad bus analysis."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Literal, cast

from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import netlist_exact_pin_net_index
from .signal_pair_models import (
    ComplementaryPinFunctionAlias,
    ComplementaryPinFunctionAliasMap,
    complementary_pin_function_alias_map_sha256,
)

_COMPLEMENTARY_FUNCTIONS: Mapping[str, tuple[str, str]] = MappingProxyType(
    {
        "canh": ("CAN", "positive"),
        "canhigh": ("CAN", "positive"),
        "canl": ("CAN", "negative"),
        "canlow": ("CAN", "negative"),
        "d+": ("USB data", "positive"),
        "dp": ("USB data", "positive"),
        "dplus": ("USB data", "positive"),
        # DP1/DM1 are single-port aliases here. The USB peer-reference review
        # keeps DPn/DMn port groups in its own typed topology model.
        "dp1": ("USB data", "positive"),
        "ud+": ("USB data", "positive"),
        "usbd+": ("USB data", "positive"),
        "usbdp": ("USB data", "positive"),
        "usbdplus": ("USB data", "positive"),
        "d-": ("USB data", "negative"),
        "dm": ("USB data", "negative"),
        "dminus": ("USB data", "negative"),
        "dm1": ("USB data", "negative"),
        "ud-": ("USB data", "negative"),
        "usbd-": ("USB data", "negative"),
        "usbdm": ("USB data", "negative"),
        "usbdminus": ("USB data", "negative"),
        "tx+": ("TX", "positive"),
        "txp": ("TX", "positive"),
        "txplus": ("TX", "positive"),
        "tx-": ("TX", "negative"),
        "txn": ("TX", "negative"),
        "txminus": ("TX", "negative"),
        "rx+": ("RX", "positive"),
        "rxp": ("RX", "positive"),
        "rxplus": ("RX", "positive"),
        "rx-": ("RX", "negative"),
        "rxn": ("RX", "negative"),
        "rxminus": ("RX", "negative"),
        "td+": ("Ethernet TX", "positive"),
        "tdp": ("Ethernet TX", "positive"),
        "td-": ("Ethernet TX", "negative"),
        "tdn": ("Ethernet TX", "negative"),
        "rd+": ("Ethernet RX", "positive"),
        "rdp": ("Ethernet RX", "positive"),
        "rd-": ("Ethernet RX", "negative"),
        "rdn": ("Ethernet RX", "negative"),
        "sstx+": ("USB SuperSpeed TX", "positive"),
        "sstx-": ("USB SuperSpeed TX", "negative"),
        "stdasstx+": ("USB SuperSpeed TX", "positive"),
        "stdasstx-": ("USB SuperSpeed TX", "negative"),
        "stdbsstx+": ("USB SuperSpeed TX", "positive"),
        "stdbsstx-": ("USB SuperSpeed TX", "negative"),
        "ssrx+": ("USB SuperSpeed RX", "positive"),
        "ssrx-": ("USB SuperSpeed RX", "negative"),
        "stdassrx+": ("USB SuperSpeed RX", "positive"),
        "stdassrx-": ("USB SuperSpeed RX", "negative"),
        "stdbssrx+": ("USB SuperSpeed RX", "positive"),
        "stdbssrx-": ("USB SuperSpeed RX", "negative"),
    }
)

_USB_C_SUPERSPEED_LANE_FUNCTION = re.compile(r"(?:(?:stda|stdb))?ss(tx|rx)([12])([+-])")
_USB_IC_SUPERSPEED_LANE_FUNCTION = re.compile(r"(tx|rx)([12])([pn+\-])")

ComplementaryPairSide = Literal["positive", "negative"]
ComplementarySideAssignments = Mapping[ComplementaryPairSide, tuple[str, ...]]
_PAIR_SIDES: tuple[ComplementaryPairSide, ComplementaryPairSide] = ("positive", "negative")


def _freeze_side_assignments(
    assignments: ComplementarySideAssignments,
) -> ComplementarySideAssignments:
    if set(assignments) != set(_PAIR_SIDES):
        raise ValueError("Complementary assignments must include positive and negative sides")
    return MappingProxyType({side: tuple(assignments[side]) for side in _PAIR_SIDES})


@dataclass(frozen=True, slots=True)
class ComplementaryLineGap:
    reference: str
    family: str
    reason: str
    pins: ComplementarySideAssignments
    nets: ComplementarySideAssignments
    alias_symbol: str | None = None
    alias_basis: str | None = None
    alias_sha256: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "pins", _freeze_side_assignments(self.pins))
        object.__setattr__(self, "nets", _freeze_side_assignments(self.nets))

    @property
    def positive_pins(self) -> tuple[str, ...]:
        """Return positive-side pins without exposing the compatibility mapping."""
        return self.pins["positive"]

    @property
    def negative_pins(self) -> tuple[str, ...]:
        """Return negative-side pins without exposing the compatibility mapping."""
        return self.pins["negative"]

    @property
    def positive_nets(self) -> tuple[str, ...]:
        """Return positive-side nets without exposing the compatibility mapping."""
        return self.nets["positive"]

    @property
    def negative_nets(self) -> tuple[str, ...]:
        """Return negative-side nets without exposing the compatibility mapping."""
        return self.nets["negative"]


@dataclass(frozen=True, slots=True)
class ComplementaryPinFunctionAliasResolution:
    by_symbol: Mapping[str, tuple[ComplementaryPinFunctionAlias, ...]]
    issues: tuple[str, ...] = ()
    authored_map_sha256: Digest | None = None
    netlist_sha256: Digest | None = None
    observed: NetlistContract | None = field(default=None, repr=False, compare=False)

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "by_symbol",
            MappingProxyType(
                {symbol: tuple(aliases) for symbol, aliases in self.by_symbol.items()}
            ),
        )
        object.__setattr__(self, "issues", tuple(self.issues))

    def require_source(
        self,
        observed: NetlistContract,
        netlist_sha256: Digest | None,
    ) -> None:
        """Reject reuse against another captured netlist or source digest."""
        if self.observed is not None and self.observed != observed:
            raise ValueError("Complementary alias resolution must match its observed netlist")
        if netlist_sha256 is not None and self.netlist_sha256 != netlist_sha256:
            raise ValueError(
                "Complementary alias resolution must match the candidate netlist source"
            )

    def require_current_map(self, specification: ComplementaryPinFunctionAliasMap | None) -> None:
        """Reject a resolution produced from a different authored alias map."""
        if self.authored_map_sha256 != complementary_pin_function_alias_map_sha256(specification):
            raise ValueError(
                "Complementary alias resolution must match the current authored alias map"
            )


def _complementary_function_key(function: str) -> str:
    return re.sub(r"[\s_./]", "", function.casefold()).replace("−", "-")


def complementary_pin_function_key(function: str) -> str:
    """Normalize a pin-function or net-label alias for bounded pair matching."""
    return _complementary_function_key(function)


def ethernet_data_pair_function_role(function: str) -> tuple[str, str] | None:
    """Return the TX/RX direction and side for bounded Ethernet pin functions."""
    role = _COMPLEMENTARY_FUNCTIONS.get(_complementary_function_key(function))
    if role is None or role[0] not in {"Ethernet TX", "Ethernet RX"}:
        return None
    return role[0].removeprefix("Ethernet "), role[1]


def ethernet_management_function_role(function: str) -> str | None:
    """Return the role for exact Ethernet MDC/MDIO function names."""
    return {"mdc": "clock", "mdio": "data"}.get(_complementary_function_key(function))


def _complementary_alias_sha256(alias: ComplementaryPinFunctionAlias) -> str:
    payload = {
        "symbol": alias.symbol,
        "family": alias.family,
        "positive_functions": sorted(
            {_complementary_function_key(item) for item in alias.positive_functions}
        ),
        "negative_functions": sorted(
            {_complementary_function_key(item) for item in alias.negative_functions}
        ),
        "basis": alias.basis,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def resolve_complementary_pin_function_aliases(
    observed: NetlistContract,
    specification: ComplementaryPinFunctionAliasMap | None,
    *,
    netlist_sha256: Digest | None = None,
) -> ComplementaryPinFunctionAliasResolution:
    """Resolve opt-in aliases only against the exact native symbol and pin functions."""
    if specification is None:
        return ComplementaryPinFunctionAliasResolution(
            by_symbol={}, observed=observed, netlist_sha256=netlist_sha256
        )

    symbols = set(observed.component_symbols.values())
    functions_by_symbol: dict[str, set[str]] = {}
    for pin, function in observed.pin_functions.items():
        reference, separator, _number = pin.rpartition(".")
        if not separator:
            continue
        symbol = observed.component_symbols.get(reference)
        if symbol is not None:
            functions_by_symbol.setdefault(symbol, set()).add(_complementary_function_key(function))

    resolved: dict[str, list[ComplementaryPinFunctionAlias]] = {}
    issues: list[str] = []
    for alias in specification.entries:
        if alias.symbol not in symbols:
            issues.append(
                f"Complementary pin-function alias for {alias.symbol!r} has no exact native symbol instance."
            )
            continue
        builtin_aliases = sorted(
            {
                _complementary_function_key(function)
                for function in (*alias.positive_functions, *alias.negative_functions)
                if _complementary_function_key(function) in _COMPLEMENTARY_FUNCTIONS
            }
        )
        if builtin_aliases:
            issues.append(
                f"Complementary pin-function alias for {alias.symbol!r} repeats built-in function alias(es): "
                f"{', '.join(builtin_aliases)}."
            )
            continue
        expected = {
            _complementary_function_key(function)
            for function in (*alias.positive_functions, *alias.negative_functions)
        }
        if not expected & functions_by_symbol.get(alias.symbol, set()):
            issues.append(
                f"Complementary pin-function alias for {alias.symbol!r} is stale: none of its configured "
                "functions occur in the native symbol pin inventory."
            )
            continue
        resolved.setdefault(alias.symbol, []).append(alias)
    return ComplementaryPinFunctionAliasResolution(
        by_symbol={symbol: tuple(entries) for symbol, entries in resolved.items()},
        issues=tuple(issues),
        authored_map_sha256=complementary_pin_function_alias_map_sha256(specification),
        netlist_sha256=netlist_sha256,
        observed=observed,
    )


def usb_data_function_side(function: str) -> str | None:
    """Return the bounded USB 2.0 D+/D- side for a native pin-function alias."""
    identity = usb_data_function_identity(function)
    return identity[1] if identity is not None else None


def usb_data_function_identity(function: str) -> tuple[str | None, str] | None:
    """Return the USB data-port group and side for a bounded pin-function alias.

    Unnumbered D+/D- aliases have no port group. Numbered DPn/DMn and USBnD+/-
    aliases retain their port number so multiport hubs are not flattened into
    one ambiguous pair.
    """
    normalized = _complementary_function_key(function)
    numbered = re.fullmatch(r"(?:usb)?d([pm])([1-9][0-9]*)", normalized)
    if numbered is not None:
        return numbered.group(2), "positive" if numbered.group(1) == "p" else "negative"
    prefixed_numbered = re.fullmatch(r"usb([1-9][0-9]*)d([pm+-])", normalized)
    if prefixed_numbered is not None:
        side = "positive" if prefixed_numbered.group(2) in {"p", "+"} else "negative"
        return prefixed_numbered.group(1), side
    family_side = _COMPLEMENTARY_FUNCTIONS.get(normalized)
    if family_side is None or family_side[0] != "USB data":
        return None
    return None, family_side[1]


def usb_signal_family_and_side(function: str) -> tuple[str, str] | None:
    """Return the bounded USB 2.0 or SuperSpeed family and pair side."""
    data_identity = usb_data_function_identity(function)
    if data_identity is not None:
        port, side = data_identity
        family = "USB 2.0 data" if port is None else f"USB 2.0 data port {port}"
        return family, side

    return usb_superspeed_function_identity(function)


def usb_superspeed_function_identity(
    function: str,
) -> (
    tuple[
        Literal["USB SuperSpeed TX", "USB SuperSpeed RX"],
        Literal["positive", "negative"],
    ]
    | None
):
    """Return the bounded USB SuperSpeed pair family and polarity for a pin alias."""
    family_side = _COMPLEMENTARY_FUNCTIONS.get(_complementary_function_key(function))
    if family_side is None or not family_side[0].startswith("USB SuperSpeed "):
        return None
    return cast(
        tuple[
            Literal["USB SuperSpeed TX", "USB SuperSpeed RX"],
            Literal["positive", "negative"],
        ],
        family_side,
    )


def usb_c_superspeed_lane_function_role(function: str) -> tuple[str, str] | None:
    """Return the exact USB-C SuperSpeed direction/lane and polarity.

    Only explicit lane 1/2 forms are recognized. The optional Standard-A/B
    prefix matches connector symbol function names; other indexed differential
    names remain outside this USB-C-specific alias set.
    """
    match = _USB_C_SUPERSPEED_LANE_FUNCTION.fullmatch(_complementary_function_key(function))
    if match is None:
        return None
    direction, lane, polarity = match.groups()
    side = "positive" if polarity == "+" else "negative"
    return f"USB SuperSpeed {direction.upper()} lane {lane}", side


def usb_ic_superspeed_lane_function_role(function: str) -> tuple[str, str] | None:
    """Return an exact TX/RX lane 1/2 IC pin alias and polarity."""
    match = _USB_IC_SUPERSPEED_LANE_FUNCTION.fullmatch(_complementary_function_key(function))
    if match is None:
        return None
    direction, lane, polarity = match.groups()
    side = "positive" if polarity in {"p", "+"} else "negative"
    return f"USB SuperSpeed {direction.upper()} lane {lane}", side


def complementary_signal_gaps(
    observed: NetlistContract,
    alias_resolution: ComplementaryPinFunctionAliasResolution | None = None,
    *,
    netlist_sha256: Digest | None = None,
) -> tuple[ComplementaryLineGap, ...]:
    """Review built-in and project-scoped complementary pairs in native netlist assignments."""
    if alias_resolution is not None:
        alias_resolution.require_source(observed, netlist_sha256)
    aliases_by_symbol: Mapping[str, tuple[ComplementaryPinFunctionAlias, ...]] = (
        {} if alias_resolution is None else alias_resolution.by_symbol
    )
    pin_nets = netlist_exact_pin_net_index(observed)

    groups: dict[tuple[str, str], dict[ComplementaryPairSide, list[str]]] = {}
    group_aliases: dict[tuple[str, str], ComplementaryPinFunctionAlias] = {}
    dnp_references = {reference.casefold() for reference in observed.dnp_components}
    for pin, function in observed.pin_functions.items():
        reference, separator, _number = pin.rpartition(".")
        if not separator or reference.casefold() in dnp_references:
            continue
        symbol = observed.component_symbols.get(reference)
        compact = _complementary_function_key(function)
        role = usb_c_superspeed_lane_function_role(function) or _COMPLEMENTARY_FUNCTIONS.get(
            compact
        )
        alias_entry = None
        if role is None and symbol is not None:
            for candidate in aliases_by_symbol.get(symbol, ()):
                if compact in {
                    _complementary_function_key(item) for item in candidate.positive_functions
                }:
                    role = (candidate.family, "positive")
                    alias_entry = candidate
                    break
                if compact in {
                    _complementary_function_key(item) for item in candidate.negative_functions
                }:
                    role = (candidate.family, "negative")
                    alias_entry = candidate
                    break
        if role is None:
            continue
        family, role_side = role
        side = cast(ComplementaryPairSide, role_side)
        group_key = (reference, family)
        groups.setdefault(group_key, {"positive": [], "negative": []})[side].append(pin)
        if alias_entry is not None:
            group_aliases[group_key] = alias_entry

    findings: list[ComplementaryLineGap] = []
    for (reference, family), roles in sorted(groups.items()):
        pin_side_assignments: ComplementarySideAssignments = {
            side: tuple(sorted(roles[side])) for side in _PAIR_SIDES
        }
        net_side_assignments: ComplementarySideAssignments = {
            side: tuple(
                net for pin in pin_side_assignments[side] for net in sorted(pin_nets.get(pin, ()))
            )
            for side in _PAIR_SIDES
        }
        if not pin_side_assignments["positive"] or not pin_side_assignments["negative"]:
            reason = "one recognized pair side is absent from the pin-function inventory"
        elif (
            len(pin_side_assignments["positive"]) != 1 or len(pin_side_assignments["negative"]) != 1
        ):
            reason = "the component instance maps multiple pins to one pair side"
        elif any(
            len(pin_nets.get(pin, ())) != 1
            for side in pin_side_assignments.values()
            for pin in side
        ):
            reason = "one or both pair pins lack a unique schematic net assignment"
        else:
            positive_net = next(iter(pin_nets[pin_side_assignments["positive"][0]]))
            negative_net = next(iter(pin_nets[pin_side_assignments["negative"][0]]))
            if positive_net == negative_net:
                reason = "both pair functions share one schematic net"
            else:
                continue
        findings.append(
            ComplementaryLineGap(
                reference=reference,
                family=family,
                reason=reason,
                pins=pin_side_assignments,
                nets=net_side_assignments,
                alias_symbol=(
                    group_aliases[(reference, family)].symbol
                    if (reference, family) in group_aliases
                    else None
                ),
                alias_basis=(
                    group_aliases[(reference, family)].basis
                    if (reference, family) in group_aliases
                    else None
                ),
                alias_sha256=(
                    _complementary_alias_sha256(group_aliases[(reference, family)])
                    if (reference, family) in group_aliases
                    else None
                ),
            )
        )
    return tuple(findings)
