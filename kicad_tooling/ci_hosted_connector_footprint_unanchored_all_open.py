"""Digest-pinned native fixtures for all-open unanchored connector aliases."""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType

from .ci_hosted_named_rail_fixtures import named_rail_fixture_lane
from .ci_hosted_support import HostedLog

_SOURCE_HASHES = MappingProxyType(
    {
        "fault": "fe07ab1c374d2b388b4e848c149f0d577011e3f060d9e56685ab3086b372c7f5",
        "control": "03b03a2e6af62741df3fc5fcba10a2440bbc2652a67606390a4f53e1b630d366",
    }
)


def connector_footprint_unanchored_all_open_fixture_lane(
    root: Path, *, version: str, image: str, log: HostedLog
) -> None:
    """Repeat exact KiCad exports and relint one alias fault/control pair."""
    named_rail_fixture_lane(
        root,
        version=version,
        image=image,
        log=log,
        protocol="connector",
        feature="footprint-unanchored-all-open-peer",
        rule_id="connector.footprint_peer_pin_all_open_unanchored",
        fixture_directory="connector-footprint-peer-unanchored-all-open-native",
        source_hashes=_SOURCE_HASHES,
        expected_nets={
            "fault": {
                "SYNTHETIC_NET_1": ("J1.1",),
                "SYNTHETIC_NET_2": ("J2.1",),
            },
            "control": {"SYNTHETIC_NET_1": ("J1.1", "J2.1")},
        },
        expected_subjects={
            "fault": ("Synthetic two-contact connector [Synthetic:Connector_2x1] pin 2",),
            "control": (),
        },
        stage_prefix_override="connector-footprint-unanchored-all-open-peer-fixture",
    )
