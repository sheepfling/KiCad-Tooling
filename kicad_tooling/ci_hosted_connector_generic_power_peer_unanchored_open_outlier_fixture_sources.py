"""Aggregate source manifests for unanchored generic power-peer fixtures."""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType

from . import (
    ci_hosted_connector_generic_power_input_open_outlier_unanchored_fixture_sources as input_fixtures,
)
from . import (
    ci_hosted_connector_generic_power_output_open_outlier_unanchored_fixture_sources as output_fixtures,
)


def fixture_sources(fixture_root: Path) -> dict[str, Path]:
    """Return both input and output unanchored peer fixture source sets."""
    return {
        **input_fixtures.fixture_sources(fixture_root),
        **output_fixtures.fixture_sources(fixture_root),
    }


SOURCE_HASHES = MappingProxyType(
    {
        **input_fixtures.SOURCE_HASHES,
        **output_fixtures.SOURCE_HASHES,
    }
)
