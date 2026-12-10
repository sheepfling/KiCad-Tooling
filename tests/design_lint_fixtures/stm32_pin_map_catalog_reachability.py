"""Synthetic STM32 mismatch case for catalog-wide reachability."""

from __future__ import annotations

import hashlib
from pathlib import Path

from kicad_tooling.hwrepo.design_lint import candidates
from kicad_tooling.hwrepo.stm32_pin_map import parse_cubemx_ioc, stm32_pin_map_mismatches
from kicad_tooling.hwrepo.stm32_pin_map_models import Stm32PinMapCoverageReport
from tests.stm32_pin_map_support import sample_map, sample_netlist


def stm32_pin_map_rule_ids() -> set[str]:
    """Emit the mapped STM32 pin mismatch finding from a synthetic IOC source."""
    ioc = (
        (Path(__file__).resolve().parents[1] / "fixtures/design_lint/stm32-pin-map/valid.ioc")
        .read_bytes()
        .replace(b"PB6.Signal=I2C1_SCL", b"PB6.Signal=I2C1_SDA")
    )
    pin_map = sample_map()
    netlist = sample_netlist()
    ioc_sha256 = hashlib.sha256(ioc).hexdigest()
    coverage = Stm32PinMapCoverageReport(
        status="COMPLETE",
        mode="review",
        map_sha256="b" * 64,
        netlist_sha256="a" * 64,
        ioc_source_hashes={pin_map.ioc_path: ioc_sha256},
        mapped_pin_count=len(pin_map.pins),
        excluded_pin_count=len(pin_map.exclusions),
        mismatches=stm32_pin_map_mismatches(
            pin_map,
            netlist,
            parse_cubemx_ioc(ioc),
            ioc_sha256=ioc_sha256,
            map_sha256="b" * 64,
            netlist_sha256="a" * 64,
        ),
    )
    return {
        item.rule_id
        for item in candidates(netlist, stm32_pin_map_coverage=coverage, netlist_sha256="a" * 64)
    }
