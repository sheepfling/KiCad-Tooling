"""Probe envelope thresholds retain exact decimal boundary values."""

import pytest

from kicad_tooling.hwrepo.test_access import pcb_probe_envelope_checks
from tests.test_test_access import probe_access_requirement, probe_access_snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize("aperture", (8999, 9000, 9001))
def test_decimal_probe_boundary_does_not_round_up_a_nanometer(aperture: int) -> None:
    spec = probe_access_requirement(approach_side="front")
    decision = spec.decisions[0]
    assert decision.mode == "required"
    endpoint = decision.endpoints[0]
    assert endpoint.probe_envelope is not None
    envelope = endpoint.probe_envelope.model_copy(
        update={"tip_diameter_mm": 0.001, "clearance_mm": 0.004}
    )
    decision = decision.model_copy(
        update={"endpoints": (endpoint.model_copy(update={"probe_envelope": envelope}),)}
    )
    spec = spec.model_copy(update={"decisions": (decision, *spec.decisions[1:])})
    snapshot = probe_access_snapshot(4500, None, include_back=False, aperture_diameter_nm=aperture)
    row = next(
        item
        for item in pcb_probe_envelope_checks(spec, snapshot)
        if item.id == "test-access/pcb-probe-envelope/reset-access"
    )
    assert row.status == ("PASS" if aperture >= 9000 else "FAIL")
