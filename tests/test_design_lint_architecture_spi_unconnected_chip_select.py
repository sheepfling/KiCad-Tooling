"""Guard the focused SPI chip-select lint owner."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo import spi_unconnected_chip_select
from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.architecture,
]


def test_spi_unconnected_chip_select_rule_uses_its_focused_owner() -> None:
    owner = (
        "kicad_tooling/hwrepo/spi_unconnected_chip_select.py#"
        "unconnected_spi_chip_select_function_pins"
    )
    rule = next(
        item for item in rule_catalog().rules if item.rule_id == "bus.spi_unconnected_chip_select"
    )

    assert line_count(HWREPO / "spi_unconnected_chip_select.py") < IMPLEMENTATION_MAX_LINES
    assert rule.theme == "interfaces"
    assert rule.implementation_owner == owner
    assert owner in rule.implementation_refs
    assert (
        spi_unconnected_chip_select.unconnected_spi_chip_select_function_pins.__module__.endswith(
            "spi_unconnected_chip_select"
        )
    )
