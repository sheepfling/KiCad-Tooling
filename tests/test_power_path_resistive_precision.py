"""Preserve native resistance precision in power-path bypass review."""

import pytest

from kicad_tooling.hwrepo.power_paths import power_path_mismatches
from tests.test_power_path_resistive_chains import chain_map, chain_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize(
    ("second_value", "finding"),
    (
        ("0R49999999999999999999", True),
        ("0R5", True),
        ("0R50000000000000000001", False),
    ),
)
def test_power_path_chain_uses_native_decimal_values(second_value, finding):
    observed = chain_netlist(second_value)
    assert bool(power_path_mismatches(chain_map(), observed)) is finding


def test_unknown_chain_is_reviewed_only_when_known_subtotal_allows_it():
    observed = chain_netlist("unknown")
    first = observed.components["R9"].model_copy(update={"value": "2R"})
    observed = observed.model_copy(update={"components": {**observed.components, "R9": first}})
    assert not power_path_mismatches(chain_map(), observed)
