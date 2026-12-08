"""Digest-pinned native fixture contract for Ethernet MDC/MDIO same-net lint."""

from __future__ import annotations

from pathlib import Path

from .ci_hosted_bus_signal_pair_models import (
    BusSignalPairFixtureExpectation,
    ExpectedNetAssignment,
    ExpectedPinFunction,
    SameNetCaseExpectation,
)
from .ci_hosted_bus_signal_pair_same_net import bus_signal_pair_same_net_fixture_lane
from .ci_hosted_kicad10_images import KICAD_10_NATIVE_TOOLCHAINS
from .ci_hosted_support import HostedLog

ETHERNET_MANAGEMENT_SAME_NET_TOOLCHAINS = KICAD_10_NATIVE_TOOLCHAINS
ETHERNET_MANAGEMENT_SAME_NET_EXPECTATION = BusSignalPairFixtureExpectation(
    protocol="ethernet",
    pair_name="mdc-mdio",
    rule_id="bus.ethernet_management_same_net",
    fixture_directory="ethernet-management-same-net-native",
    pin_functions=(
        ExpectedPinFunction(reference="J1.1", function="StdA_SSTX+"),
        ExpectedPinFunction(reference="J1.2", function="StdA_SSTX-"),
        ExpectedPinFunction(reference="J1.3", function="StdA_SSRX+"),
        ExpectedPinFunction(reference="J1.4", function="StdA_SSRX-"),
        ExpectedPinFunction(reference="J1.5", function="GND"),
        ExpectedPinFunction(reference="U1.1", function="TDP"),
        ExpectedPinFunction(reference="U1.2", function="TDN"),
        ExpectedPinFunction(reference="U1.3", function="RDP"),
        ExpectedPinFunction(reference="U1.4", function="RDN"),
        ExpectedPinFunction(reference="U1.5", function="MDC"),
        ExpectedPinFunction(reference="U1.6", function="MDIO"),
    ),
    fault=SameNetCaseExpectation(
        source_sha256="3bec3638dd67da89494d189273f4ecc33e6de875a1f21192b23184275bab73a9",
        net_assignments=(
            ExpectedNetAssignment(name="PORT_TX_POS", pins=("J1.1",)),
            ExpectedNetAssignment(name="PORT_TX_NEG", pins=("J1.2",)),
            ExpectedNetAssignment(name="PORT_RX_POS", pins=("J1.3",)),
            ExpectedNetAssignment(name="PORT_RX_NEG", pins=("J1.4",)),
            ExpectedNetAssignment(name="GND", pins=("J1.5",)),
            ExpectedNetAssignment(name="ETH_TX_P", pins=("U1.1",)),
            ExpectedNetAssignment(name="ETH_TX_N", pins=("U1.2",)),
            ExpectedNetAssignment(name="ETH_RX_P", pins=("U1.3",)),
            ExpectedNetAssignment(name="ETH_RX_N", pins=("U1.4",)),
            ExpectedNetAssignment(name="ETH_MGMT", pins=("U1.5", "U1.6")),
        ),
        subjects=("U1: Ethernet MDC/MDIO share ETH_MGMT",),
    ),
    control=SameNetCaseExpectation(
        source_sha256="bff20907078332ff4462fc66f2e260546ce607dca073805b9126a478fcb07235",
        net_assignments=(
            ExpectedNetAssignment(name="PORT_TX_POS", pins=("J1.1",)),
            ExpectedNetAssignment(name="PORT_TX_NEG", pins=("J1.2",)),
            ExpectedNetAssignment(name="PORT_RX_POS", pins=("J1.3",)),
            ExpectedNetAssignment(name="PORT_RX_NEG", pins=("J1.4",)),
            ExpectedNetAssignment(name="GND", pins=("J1.5",)),
            ExpectedNetAssignment(name="ETH_TX_P", pins=("U1.1",)),
            ExpectedNetAssignment(name="ETH_TX_N", pins=("U1.2",)),
            ExpectedNetAssignment(name="ETH_RX_P", pins=("U1.3",)),
            ExpectedNetAssignment(name="ETH_RX_N", pins=("U1.4",)),
            ExpectedNetAssignment(name="ETH_MDC", pins=("U1.5",)),
            ExpectedNetAssignment(name="ETH_MDIO", pins=("U1.6",)),
        ),
        subjects=(),
    ),
)


def ethernet_management_same_net_fixture_lane(
    root: Path, *, version: str, image: str, log: HostedLog
) -> None:
    """Check repeatable native exports and the localized MDC/MDIO finding."""
    bus_signal_pair_same_net_fixture_lane(
        root,
        version=version,
        image=image,
        log=log,
        fixture=ETHERNET_MANAGEMENT_SAME_NET_EXPECTATION,
        event_prefix="ethernet-management-same-net-fixture",
    )
