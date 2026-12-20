"""Diode role metadata follows exact native pin numbers."""

import pytest

from kicad_tooling.hwrepo.component_diode_symbols import diode_terminal_numbers

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="power.mapped_series_path_mismatch"),
]


def test_diode_roles_preserve_pin_number_case() -> None:
    roles = diode_terminal_numbers("D1", "Device:D", ("A", "a"), {"d1.A": "A", "D1.a": "K"})
    assert roles is None
    roles = diode_terminal_numbers("D1", "Device:D", ("A", "B"), {"d1.A": "A", "D1.B": "K"})
    assert roles is not None
    assert (roles.anode, roles.cathode) == ("A", "B")
    assert diode_terminal_numbers("D1", "Device:D", ("A", "B"), {"D1.A": "A"}) is None


def test_diode_roles_reject_duplicate_reference_spellings() -> None:
    assert (
        diode_terminal_numbers(
            "D1", "Device:D", ("1", "2"), {"D1.1": "A", "d1.1": "A", "D1.2": "K"}
        )
        is None
    )
