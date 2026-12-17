"""Extra native terminals cannot establish capacitor polarity."""

import pytest

from kicad_tooling.hwrepo.component_polarized_capacitor_orientation import (
    polarized_capacitors_on_reversed_named_rails,
)
from tests.design_lint_fixtures.polarized_capacitor import netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="component.polarized_capacitor_reversed_on_named_rails"),
]


def test_uninventoried_terminal_cannot_establish_reversed_polarity() -> None:
    source = netlist()
    contradictory = source.model_copy(update={"nets": {**source.nets, "OTHER": ("C1.3",)}})
    assert not polarized_capacitors_on_reversed_named_rails(contradictory)
    assert len(polarized_capacitors_on_reversed_named_rails(source)) == 1
