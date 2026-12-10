"""Identity checks for nested STM32 pin-map coverage evidence."""

from __future__ import annotations

from .stm32_pin_map_models import Stm32PinMapCoverageReport


def stm32_pin_map_coverage_row_identity_issue(
    coverage: Stm32PinMapCoverageReport,
) -> str | None:
    """Return why nested findings disagree with their containing coverage record."""
    if any(item.netlist_sha256 != coverage.netlist_sha256 for item in coverage.unmapped_devices):
        return "STM32 unmapped-device evidence does not match its coverage report netlist identity"

    if any(
        item.map_sha256 != coverage.map_sha256
        or item.netlist_sha256 != coverage.netlist_sha256
        or coverage.ioc_source_hashes.get(item.ioc_path) != item.ioc_sha256
        for item in coverage.mismatches
    ):
        return "STM32 mismatch evidence does not match its coverage report source identity"

    return None
