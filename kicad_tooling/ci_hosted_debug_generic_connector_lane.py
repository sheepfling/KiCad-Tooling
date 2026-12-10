"""Digest-pinned native acceptance for generic SWD/JTAG connector review."""

from __future__ import annotations

from pathlib import Path

from .ci_hosted_debug_generic_connector_cases import (
    DEBUG_GENERIC_CONNECTOR_SOURCE_HASHES,
    debug_generic_connector_fixture_sources,
)
from .ci_hosted_generic_connector_fixture_lane import generic_connector_fixture_lane
from .ci_hosted_support import HostedLog

RULE_ID = "bus.debug_generic_connector_pair_review"


def debug_generic_connector_fixture_lane(
    root: Path,
    *,
    project: str,
    image: str,
    log: HostedLog,
) -> None:
    """Export both tooling-owned debug schematics twice with an exact KiCad image."""
    generic_connector_fixture_lane(
        root,
        project=project,
        image=image,
        log=log,
        protocol="debug",
        rule_id=RULE_ID,
        source_hashes=DEBUG_GENERIC_CONNECTOR_SOURCE_HASHES,
        fixture_sources=debug_generic_connector_fixture_sources(),
        expected_subject="J1: generic pins match JTAG/SWD debug signal nets",
        role_evidence=(
            ("SWDIO", "SWDIO_net", "SWDIO_generic_connector_pins", "U1.1", "J1.1"),
            ("SWCLK", "SWCLK_net", "SWCLK_generic_connector_pins", "U1.2", "J1.2"),
        ),
    )
