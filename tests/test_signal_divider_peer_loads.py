"""Additional active tap peers invalidate the single-receiver divider model."""

import pytest

from kicad_tooling.hwrepo.models import ComponentContract
from kicad_tooling.hwrepo.signal_dividers import scan_signal_divider_map
from tests.design_lint_fixtures.signal_divider import signal_divider_map, signal_divider_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.design_lint_rule(rule_id="interface.signal_divider_input_range_mismatch"),
]


@pytest.mark.parametrize(
    ("kind", "dnp", "expected"),
    (
        ("input", False, "INCOMPLETE"),
        (None, False, "INCOMPLETE"),
        ("passive", False, "COMPLETE"),
        ("input", True, "COMPLETE"),
    ),
)
def test_additional_tap_peer_requires_its_own_loading_evidence(
    kind: str | None, dnp: bool, expected: str
) -> None:
    source = signal_divider_netlist()
    source = source.model_copy(
        update={
            "components": {
                **source.components,
                "U2": ComponentContract(value="Synthetic", footprint="Synthetic:Peer"),
            },
            "component_symbols": {**source.component_symbols, "U2": "Synthetic:Peer"},
            "component_pin_numbers": {**source.component_pin_numbers, "U2": ("1",)},
            "pin_electrical_types": {
                **source.pin_electrical_types,
                **({} if kind is None else {"U2.1": kind}),
            },
            "nets": {**source.nets, "ADC_IN": (*source.nets["ADC_IN"], "U2.1")},
            "dnp_components": ("U2",) if dnp else (),
        }
    )
    entry = scan_signal_divider_map(signal_divider_map(), source, "a" * 64).entries[0]
    assert entry.status == expected
    if expected == "INCOMPLETE":
        assert entry.calculated_input_minimum_v is None
        assert any("u2.1" in issue for issue in entry.issues)
