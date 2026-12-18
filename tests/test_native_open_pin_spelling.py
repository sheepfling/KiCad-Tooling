"""Check spelling evidence for explicitly open native pins."""

import pytest

from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.netlist_pin_assignments import ambiguous_native_pin_spellings

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.return_path_lint]


def test_open_pin_spelling_conflicts_with_symbol_metadata() -> None:
    observed = NetlistContract(
        components={},
        nets={},
        unconnected_nets={"NC": ("j1.1", "J2.1")},
        pin_functions={"J1.1": "GND", "J2.1": "GND"},
    )
    assert ambiguous_native_pin_spellings(observed) == frozenset({"j1.1"})
