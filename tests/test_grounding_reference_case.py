"""Grounding matches reference identities consistently across capitalization."""

import pytest

from kicad_tooling.hwrepo.electrical import grounding_checks
from kicad_tooling.hwrepo.grounding_models import GroundDomain, GroundingAnalysis
from tests.test_electrical_return_contracts import isolated_ground_inputs

pytestmark = [pytest.mark.design_lint, pytest.mark.return_path_lint, pytest.mark.evidence_lint]


def test_grounding_accepts_case_variation_in_reference():
    spec, observed = isolated_ground_inputs()
    spec = GroundingAnalysis(
        basis="Synthetic case control",
        domains=(GroundDomain(net="GND", pins=("u1.2", "j1.2")), spec.domains[1]),
    )
    assert all(check.status == "PASS" for check in grounding_checks(spec, observed))


def test_case_variation_does_not_hide_ambiguous_net():
    spec, observed = isolated_ground_inputs()
    observed = observed.model_copy(update={"nets": {**observed.nets, "OTHER": ("j1.2",)}})
    checks = {check.id: check for check in grounding_checks(spec, observed)}
    assert checks["grounding/GND"].status == "FAIL"


def test_exempt_component_case_is_consistent():
    spec, observed = isolated_ground_inputs()
    spec = spec.model_copy(update={"exempt_components": {"j1": "Contradictory exemption"}})
    checks = {check.id: check for check in grounding_checks(spec, observed)}
    assert checks["grounding/component-coverage"].status == "FAIL"
