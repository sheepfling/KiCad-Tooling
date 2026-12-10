"""STM32 coverage retains immutable, serialized CubeMX source identity."""

from __future__ import annotations

from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo.source_state_models import SerializedPathDigestInventory
from kicad_tooling.hwrepo.stm32_pin_map_models import Stm32PinMapCoverageReport

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint, pytest.mark.evidence_lint]


def test_stm32_coverage_freezes_and_serializes_ioc_source_hashes() -> None:
    source_hashes = {"firmware/controller.ioc": "a" * 64}
    coverage = Stm32PinMapCoverageReport(
        status="COMPLETE",
        map_sha256="b" * 64,
        netlist_sha256="c" * 64,
        ioc_source_hashes=source_hashes,
    )

    source_hashes["firmware/controller.ioc"] = "d" * 64
    expected = {"firmware/controller.ioc": "a" * 64}
    assert coverage.ioc_source_hashes == expected
    with pytest.raises(TypeError):
        coverage.ioc_source_hashes["firmware/other.ioc"] = "e" * 64  # type: ignore[index]

    serialized = coverage.model_dump(mode="json")
    assert (
        get_type_hints(Stm32PinMapCoverageReport, include_extras=True)["ioc_source_hashes"]
        == SerializedPathDigestInventory
    )
    assert serialized["ioc_source_hashes"] == expected
    restored = Stm32PinMapCoverageReport.model_validate_json(coverage.model_dump_json())
    assert restored.ioc_source_hashes == expected
