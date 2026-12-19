"""Open return pins must not mask an independent assigned-return split."""

from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.component_return_pin_domains import component_return_pin_net_divergences
from tests.design_lint_fixtures.component_return_domains import component_return_pin_domains

RULE_ID = "component.repeated_return_pin_function"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.return_path_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


@pytest.mark.parametrize("split", (False, True))
def test_open_return_does_not_mask_assigned_split(split: bool) -> None:
    original = component_return_pin_domains()
    source = original.model_copy(
        update={
            "component_pin_numbers": {"U1": ("1", "2", "3")},
            "pin_functions": {**original.pin_functions, "U1.3": "VSS"},
            "nets": {"A": ("U1.1",), "B": ("U1.2",)} if split else {"A": ("U1.1", "U1.2")},
            "unconnected_nets": {"open": ("U1.3",)},
        }
    )
    candidates = component_return_pin_net_divergences(source)
    assert bool(candidates) == split
    if split:
        assert candidates[0].evidence["U1.1"] == ("A",)
        assert candidates[0].evidence["U1.2"] == ("B",)
        assert "U1.3" not in candidates[0].evidence


def test_evidence_rejects_explicitly_open_pin_even_if_assigned() -> None:
    source = component_return_pin_domains()
    evidence = component_return_pin_net_divergences(source)[0].source_evidence
    contradictory = source.model_copy(update={"unconnected_nets": {"open": ("u1.1",)}})
    assert component_return_pin_net_divergences(contradictory) == ()
    with pytest.raises(ValueError, match="native open pin"):
        replace(evidence, observed=contradictory)


@pytest.mark.parametrize(
    "changes",
    [
        {"pin_electrical_types": {"U1.1": "no_connect"}},
        {"component_pin_numbers": {"U1": ("1",)}},
        {"pin_functions": {"u1.1": "GND", "U1.2": "AGND"}},
    ],
)
def test_return_split_requires_reliable_native_assignments(changes: dict[str, object]) -> None:
    source = component_return_pin_domains()
    evidence = component_return_pin_net_divergences(source)[0].source_evidence
    altered = source.model_copy(update=changes)
    assert component_return_pin_net_divergences(altered) == ()
    with pytest.raises(ValueError):
        replace(evidence, observed=altered)


@pytest.mark.parametrize("reverse", (False, True))
def test_ambiguous_component_symbols_cannot_establish_return_evidence(reverse: bool) -> None:
    source = component_return_pin_domains()
    evidence = component_return_pin_net_divergences(source)[0].source_evidence
    entries = (("U1", "Lint:MultiReturnComponent"), ("u1", "Lint:Other"))
    altered = source.model_copy(
        update={"component_symbols": dict(reversed(entries) if reverse else entries)}
    )
    assert component_return_pin_net_divergences(altered) == ()
    with pytest.raises(ValueError, match="current symbol"):
        replace(evidence, observed=altered)


@pytest.mark.parametrize("reverse", (False, True))
@pytest.mark.parametrize("other_type", ("power_in", "no_connect"))
def test_ambiguous_electrical_types_cannot_establish_return_evidence(
    reverse: bool, other_type: str
) -> None:
    source = component_return_pin_domains()
    evidence = component_return_pin_net_divergences(source)[0].source_evidence
    entries = (("U1.1", "passive"), ("u1.1", other_type))
    altered = source.model_copy(
        update={"pin_electrical_types": dict(reversed(entries) if reverse else entries)}
    )
    assert component_return_pin_net_divergences(altered) == ()
    with pytest.raises(ValueError, match="reliable native pin assignments"):
        replace(evidence, observed=altered)
