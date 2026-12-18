"""Ground domains require exact component pin identifiers."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.grounding_models import GroundDomain

pytestmark = [pytest.mark.design_lint, pytest.mark.return_path_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize("pin", ("J1", "J1.7.9"))
def test_ground_domain_rejects_non_pin_references(pin: str) -> None:
    with pytest.raises(ValidationError, match="exact reference.pin"):
        GroundDomain(net="RETURN", pins=(pin,))


def test_ground_domain_accepts_alphanumeric_pin_numbers() -> None:
    assert GroundDomain(net="RETURN", pins=("J1.A1", "J1.B12")).pins == ("J1.A1", "J1.B12")
