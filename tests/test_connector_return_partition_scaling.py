"""Cross-connector return participation matches the pairwise definition."""

from itertools import product

import pytest

from kicad_tooling.hwrepo.connector_return_domain_variants import connector_return_domain_variants
from tests.design_lint_fixtures.connector_return_domains import connector_return_domains

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize("nets", tuple(product(("A", "B", "C"), repeat=3)))
def test_distinct_identity_return_participants_match_pairwise_oracle(
    nets: tuple[str, str, str],
) -> None:
    observed = connector_return_domains(return_nets=nets)
    expected = {
        f"J{index + 1}.1" for index, net in enumerate(nets) if any(net != peer for peer in nets)
    }
    actual = {
        pin
        for group in connector_return_domain_variants(observed)
        for pins in group.nets.values()
        for pin in pins
    }
    assert actual == expected
