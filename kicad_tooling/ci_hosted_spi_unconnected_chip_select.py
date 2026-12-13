"""Digest-pinned native fixtures for an open SPI chip-select pin."""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType

from .ci_hosted_named_rail_fixtures import named_rail_fixture_lane
from .ci_hosted_spi_native import SPI_NATIVE_TOOLCHAINS
from .ci_hosted_support import HostedLog

_SOURCE_HASHES = MappingProxyType(
    {
        "control": "8263c0a0fe3c82bd40cb0dd4def3027f00d4cd58655826a736f8698e8c3ceddb",
        "fault": "bcde539461f1e70b57ad104d9aef1b5e852d133989ca7da01a35ef7dab5d4268",
    }
)


def spi_unconnected_chip_select_fixture_lane(
    root: Path, *, version: str, image: str, log: HostedLog
) -> None:
    """Repeat exact native exports and evaluate the SPI chip-select rule."""
    if (version, image) not in SPI_NATIVE_TOOLCHAINS:
        raise ValueError(f"SPI open-chip-select fixtures do not cover KiCad {version}")
    named_rail_fixture_lane(
        root,
        version=version,
        image=image,
        log=log,
        protocol="spi",
        feature="unconnected-chip-select",
        rule_id="bus.spi_unconnected_chip_select",
        fixture_directory="spi-unconnected-chip-select-native",
        source_hashes=_SOURCE_HASHES,
        expected_nets={
            "control": {"SPI_MOSI": ("U1.2",), "SPI_NSS": ("U1.1",)},
            "fault": {"SPI_MOSI": ("U1.2",)},
        },
        expected_subjects={"control": (), "fault": ("U1.1: NSS",)},
        expected_pin_functions={"U1.1": "NSS", "U1.2": "MOSI"},
        stage_prefix_override="spi-unconnected-chip-select-fixture",
    )
