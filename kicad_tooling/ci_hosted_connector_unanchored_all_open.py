"""Digest-pinned native fixtures for all-open generic connector peer pins."""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType

from .ci_hosted_named_rail_fixtures import named_rail_fixture_lane
from .ci_hosted_support import HostedLog

_SOURCE_HASHES = MappingProxyType(
    {
        "fault": "c047c29330010964bebfd5a5ad4182971d0fff0314c96467eb7fb4bf9c4c5973",
        "control": "6660f5f747291fcfb0684cf0228b65b5ec39f1c018f0f66ed9b2470383d10b67",
    }
)


def connector_unanchored_all_open_fixture_lane(
    root: Path, *, version: str, image: str, log: HostedLog
) -> None:
    """Repeat exact KiCad exports and relint the unanchored peer fault/control."""
    named_rail_fixture_lane(
        root,
        version=version,
        image=image,
        log=log,
        protocol="connector",
        feature="unanchored-all-open-peer",
        rule_id="connector.generic_peer_pin_all_open_unanchored",
        fixture_directory="generic-peer-pin-all-open-unanchored-native",
        source_hashes=_SOURCE_HASHES,
        expected_nets={
            "fault": {"PORT_A": ("J1.1",), "PORT_B": ("J2.1",)},
            "control": {
                "PORT_A": ("J1.1",),
                "PORT_B": ("J2.1",),
                "GND": ("J1.2", "J2.2"),
            },
        },
        expected_subjects={
            "fault": (
                (
                    "Lint:PeerPowerPort pin 2: generic peer contact is open everywhere "
                    "without a shared anchor"
                ),
            ),
            "control": (),
        },
        stage_prefix_override="connector-unanchored-all-open-peer-fixture",
    )
