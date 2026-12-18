"""Distinct geometric via allocation for reviewed return endpoints."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbViaObservation
from kicad_tooling.hwrepo.pcb_return_path_models import PcbReturnPathsAnalysis
from kicad_tooling.hwrepo.pcb_return_via_allocation import pcb_return_via_allocation
from kicad_tooling.hwrepo.pcb_return_via_models import PcbReturnViaLimits
from tests.design_lint_fixtures.pcb_return_paths import checks_for, domain, pad, snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


def test_allocation_requires_disjoint_centers_and_can_reassign() -> None:
    via = PcbViaObservation(
        id="d" * 64,
        net="0V_PWM",
        x_nm=0,
        y_nm=0,
        start_layer="F.Cu",
        end_layer="B.Cu",
        diameter_nm=800_000,
        drill_nm=300_000,
        kind="through",
        multiplicity=1,
    )
    other = via.model_copy(update={"id": "e" * 64, "x_nm": 5})
    pads = (pad("J1.7", positions_nm=((2, 0),)), pad("J2.7", positions_nm=((0, 0),)))
    evidence = snapshot(pads, vias=(via, other))
    endpoints = ("J1.7", "J2.7")
    assert pcb_return_via_allocation("test", evidence, endpoints, [via], 3, 1).status == "FAIL"
    result = pcb_return_via_allocation("test", evidence, endpoints, [via, other], 3, 1)
    assert result.status == "PASS"
    assert "J1.7 -> (5, 0)" in result.detail
    assert "J2.7 -> (0, 0)" in result.detail
    coincident = other.model_copy(update={"x_nm": 0})
    assert (
        pcb_return_via_allocation("test", evidence, endpoints, [via, coincident], 3, 1).status
        == "FAIL"
    )
    assert pcb_return_via_allocation("test", evidence, ("J9.1",), [via], 3, 1).status == "NOT_RUN"


def test_distinct_allocation_requires_local_count() -> None:
    with pytest.raises(ValidationError, match="requires a minimum endpoint via count"):
        PcbReturnViaLimits(basis="Synthetic", require_distinct_endpoint_via_allocation=True)


def test_allocation_reports_local_bottleneck_with_sufficient_total() -> None:
    via = PcbViaObservation(
        id="d" * 64,
        net="0V_PWM",
        x_nm=0,
        y_nm=0,
        start_layer="F.Cu",
        end_layer="B.Cu",
        diameter_nm=800_000,
        drill_nm=300_000,
        kind="through",
        multiplicity=1,
    )
    vias = [via, via.model_copy(update={"id": "e" * 64, "x_nm": 20})]
    evidence = snapshot((pad("J1.7"), pad("J2.7")), vias=tuple(vias))
    result = pcb_return_via_allocation("test", evidence, ("J1.7", "J2.7"), vias, 1, 1)
    assert result.status == "FAIL"
    assert "2 slots across J1.7, J2.7 can reach only 1 distinct centers" in result.detail


def test_local_counts_cannot_reuse_one_connected_via_when_allocation_required() -> None:
    via = PcbViaObservation(
        id="d" * 64,
        net="0V_PWM",
        x_nm=0,
        y_nm=0,
        start_layer="F.Cu",
        end_layer="B.Cu",
        diameter_nm=800_000,
        drill_nm=300_000,
        kind="through",
        multiplicity=1,
    )
    group = ("J1.7", "J2.7")
    evidence = snapshot(
        tuple(pad(p, connected=group, connected_vias=(via.id,)) for p in group), vias=(via,)
    )
    limits = PcbReturnViaLimits(
        basis="Synthetic",
        maximum_endpoint_distance_nm=100,
        minimum_endpoint_via_count=1,
        require_distinct_endpoint_via_allocation=True,
    )
    spec = PcbReturnPathsAnalysis(
        basis="Synthetic", domains=(domain().model_copy(update={"via_limits": limits}),)
    )
    checks = checks_for(spec, evidence)
    assert checks["pcb-return-paths/pwm-return/vias/endpoint-via-count/J1.7"].status == "PASS"
    assert checks["pcb-return-paths/pwm-return/vias/endpoint-via-count/J2.7"].status == "PASS"
    assert (
        checks["pcb-return-paths/pwm-return/vias/distinct-endpoint-via-allocation"].status == "FAIL"
    )
