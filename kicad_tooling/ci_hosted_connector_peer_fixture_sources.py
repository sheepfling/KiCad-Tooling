"""Aggregate digest-pinned synthetic connector peer fixture families."""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType

from . import (
    ci_hosted_connector_generic_power_input_all_open_fixture_sources as generic_power_input,
)
from . import (
    ci_hosted_connector_generic_power_input_all_open_unanchored_fixture_sources as generic_power_input_unanchored,
)
from . import (
    ci_hosted_connector_generic_power_input_open_outlier_fixture_sources as power_input_open_outlier,
)
from . import (
    ci_hosted_connector_generic_power_output_all_open_fixture_sources as generic_power_output_all_open,
)
from . import (
    ci_hosted_connector_generic_power_output_all_open_unanchored_fixture_sources as generic_power_output_all_open_unanchored,
)
from . import (
    ci_hosted_connector_generic_power_output_open_outlier_fixture_sources as power_output_open_outlier,
)
from . import (
    ci_hosted_connector_peer_metadata_open_without_anchor_fixture_sources as open_metadata_without_anchor,
)
from . import ci_hosted_connector_peer_pin_function_fixture_sources as function_metadata
from . import ci_hosted_connector_peer_pin_inventory_variance_fixture_sources as inventory_variance
from . import ci_hosted_connector_peer_pin_metadata_open_part_id_fixture_sources as open_metadata


def connector_peer_fixture_sources(fixture_root: Path) -> dict[str, Path]:
    """Return the synthetic connector peer function and open-metadata fixtures."""
    return {
        **function_metadata.connector_peer_pin_function_fixture_sources(fixture_root),
        **generic_power_input.fixture_sources(fixture_root),
        **generic_power_input_unanchored.fixture_sources(fixture_root),
        **generic_power_output_all_open.fixture_sources(fixture_root),
        **generic_power_output_all_open_unanchored.fixture_sources(fixture_root),
        **power_input_open_outlier.fixture_sources(fixture_root),
        **power_output_open_outlier.fixture_sources(fixture_root),
        **inventory_variance.fixture_sources(fixture_root),
        **open_metadata.connector_peer_pin_metadata_open_part_id_fixture_sources(fixture_root),
        **open_metadata_without_anchor.fixture_sources(fixture_root),
    }


CONNECTOR_PEER_FIXTURE_SOURCE_HASHES = MappingProxyType(
    {
        **function_metadata.CONNECTOR_PEER_PIN_FUNCTION_FIXTURE_SOURCE_HASHES,
        **generic_power_input.SOURCE_HASHES,
        **generic_power_input_unanchored.SOURCE_HASHES,
        **generic_power_output_all_open.SOURCE_HASHES,
        **generic_power_output_all_open_unanchored.SOURCE_HASHES,
        **power_input_open_outlier.SOURCE_HASHES,
        **power_output_open_outlier.SOURCE_HASHES,
        **inventory_variance.SOURCE_HASHES,
        **open_metadata.CONNECTOR_PEER_PIN_METADATA_OPEN_PART_ID_SOURCE_HASHES,
        **open_metadata_without_anchor.SOURCE_HASHES,
    }
)
