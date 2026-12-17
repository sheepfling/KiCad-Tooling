"""Required ground connections need fitted components."""

import pytest

from kicad_tooling.hwrepo.electrical import grounding_checks
from tests.test_electrical_return_contracts import isolated_ground_inputs

pytestmark = [pytest.mark.design_lint, pytest.mark.return_path_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize("reference, expected", (("J1", "FAIL"), ("j1", "FAIL"), ("R9", "PASS")))
def test_ground_domain_requires_fitted_components(reference, expected):
    spec, observed = isolated_ground_inputs()
    observed = observed.model_copy(update={"dnp_components": (reference,)})
    checks = {check.id: check for check in grounding_checks(spec, observed)}
    assert checks["grounding/GND"].status == expected
    assert checks["grounding/AGND"].status == "PASS"
    if expected == "FAIL":
        assert "DNP components=['J1']" in checks["grounding/GND"].detail
