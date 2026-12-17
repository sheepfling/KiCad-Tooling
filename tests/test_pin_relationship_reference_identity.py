"""Reference identity and fitted-state controls for pin relationships."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.electrical import pin_relationship_checks
from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)
from tests.test_electrical_return_contracts import isolated_ground_inputs

pytestmark = [pytest.mark.design_lint, pytest.mark.return_path_lint, pytest.mark.evidence_lint]


def _spec(pins=("u1.2", "j1.2")):
    return PinConnectivityAnalysis(
        basis="Synthetic pinout",
        rules=(
            PinRelationshipRule(
                id="return", basis="Synthetic return", topology="common_net", pins=pins, net="GND"
            ),
        ),
    )


def test_reference_case_matches_native():
    _, observed = isolated_ground_inputs()
    assert pin_relationship_checks(_spec(), observed)[0].status == "PASS"


def test_dnp_pin_does_not_satisfy_required_connection():
    _, observed = isolated_ground_inputs()
    observed = observed.model_copy(update={"dnp_components": ("J1",)})
    result = pin_relationship_checks(_spec(), observed)[0]
    assert result.status == "FAIL"
    assert "DNP pins=['j1.2']" in result.detail


def test_case_variant_cannot_count_as_two_pins():
    with pytest.raises(ValidationError, match="pins must be unique"):
        _spec(("J1.2", "j1.2"))
