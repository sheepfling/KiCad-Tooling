"""Digest-pinned native acceptance for generic I3C connector review."""

from __future__ import annotations

from pathlib import Path

from .ci_hosted_generic_connector_fixture_lane import generic_connector_fixture_lane
from .ci_hosted_i3c_generic_connector_cases import (
    I3C_GENERIC_CONNECTOR_SOURCE_HASHES,
    i3c_generic_connector_fixture_sources,
)
from .ci_hosted_support import HostedLog

RULE_ID = "bus.i3c_generic_connector_pair_review"


def i3c_generic_connector_fixture_lane(
    root: Path,
    *,
    project: str,
    image: str,
    log: HostedLog,
) -> None:
    """Export both tooling-owned I3C schematics twice with an exact KiCad image."""
    generic_connector_fixture_lane(
        root,
        project=project,
        image=image,
        log=log,
        protocol="i3c",
        rule_id=RULE_ID,
        source_hashes=I3C_GENERIC_CONNECTOR_SOURCE_HASHES,
        fixture_sources=i3c_generic_connector_fixture_sources(),
        expected_subject="J1: generic pins match I3C SDA/SCL bus nets",
        role_evidence=(
            ("I3C_SDA", "I3C_SDA_net", "I3C_SDA_generic_connector_pins", "U1.1", "J1.1"),
            ("I3C_SCL", "I3C_SCL_net", "I3C_SCL_generic_connector_pins", "U1.2", "J1.2"),
        ),
    )
