"""Digest-pinned native acceptance for generic connector I2C pair coverage."""

from __future__ import annotations

from pathlib import Path

from .ci_hosted_generic_connector_pair_lane import generic_connector_pair_fixture_lane
from .ci_hosted_i2c_generic_connector_cases import (
    I2C_GENERIC_CONNECTOR_SOURCE_HASHES,
    i2c_generic_connector_fixture_sources,
)
from .ci_hosted_support import HostedLog

_RULE_ID = "bus.i2c_generic_connector_pair_review"


def i2c_generic_connector_fixture_lane(
    root: Path,
    *,
    project: str,
    image: str,
    log: HostedLog,
) -> None:
    """Export each synthetic I2C connector fixture twice with its exact KiCad image."""
    generic_connector_pair_fixture_lane(
        root,
        protocol="i2c",
        project=project,
        image=image,
        log=log,
        rule_id=_RULE_ID,
        fixture_sources=i2c_generic_connector_fixture_sources(),
        expected_source_hashes=I2C_GENERIC_CONNECTOR_SOURCE_HASHES,
        expected_fault_subject="J1: generic pins match SDA/SCL bus nets",
    )
