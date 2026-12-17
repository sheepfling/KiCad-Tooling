"""Ground-domain pin identities are case insensitive."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.grounding_models import GroundingAnalysis

pytestmark = [pytest.mark.design_lint, pytest.mark.return_path_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize(
    "domains",
    (
        ({"net": "RETURN", "pins": ("J1.7", "j1.7")},),
        (
            {"net": "RETURN", "pins": ("J1.7",)},
            {"net": "ISOLATED", "pins": ("j1.7",)},
        ),
    ),
)
def test_ground_pin_cannot_be_repeated_with_different_case(domains):
    with pytest.raises(ValidationError, match="Ground domains and their pins must be unique"):
        GroundingAnalysis(basis="Synthetic grounding review", domains=domains)


def test_distinct_ground_pins_and_domains_are_valid():
    analysis = GroundingAnalysis(
        basis="Synthetic grounding review",
        domains=(
            {"net": "RETURN", "pins": ("J1.7", "J2.7")},
            {"net": "ISOLATED", "pins": ("J1.9",)},
        ),
    )
    assert len(analysis.domains) == 2
