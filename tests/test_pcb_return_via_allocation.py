"""Distinct geometric via allocation for reviewed return endpoints."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbViaObservation
from kicad_tooling.hwrepo.pcb_return_path_models import PcbReturnPathsAnalysis
from kicad_tooling.hwrepo.pcb_return_via_allocation import pcb_return_via_allocation
from kicad_tooling.hwrepo.pcb_return_via_models import PcbReturnViaLimits
from tests.design_lint_fixtures.pcb_return_paths import checks_for, domain, endpoint, pad, snapshot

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


def test_via_net_filter_is_case_sensitive() -> None:
    via = PcbViaObservation(
        id="d" * 64,
        net="0v_pwm",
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
        tuple(pad(p, "0v_pwm", connected=group, connected_vias=(via.id,)) for p in group),
        vias=(via,),
    )
    limits = PcbReturnViaLimits(basis="Synthetic", net="0V_PWM", minimum_count=1)
    spec = PcbReturnPathsAnalysis(
        basis="Synthetic",
        domains=(
            domain(endpoints=tuple(endpoint(p, "0v_pwm") for p in group)).model_copy(
                update={"via_limits": limits}
            ),
        ),
    )
    result = checks_for(spec, evidence)
    assert result["pcb-return-paths/pwm-return/vias/net-inventory"].status == "FAIL"


def test_per_endpoint_count_overrides_apply_to_matching() -> None:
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
    vias = [via.model_copy(update={"id": f"{i + 1:064x}", "x_nm": i}) for i in range(3)]
    group = ("J1.7", "J2.7")
    evidence = snapshot(
        tuple(pad(p, connected=group, connected_vias=tuple(v.id for v in vias)) for p in group),
        vias=tuple(vias),
    )
    limits = PcbReturnViaLimits(
        basis="Synthetic",
        maximum_endpoint_distance_nm=5,
        minimum_endpoint_via_count=1,
        endpoint_via_count_overrides={"j1.7": 3},
        require_distinct_endpoint_via_allocation=True,
    )
    spec = PcbReturnPathsAnalysis(
        basis="Synthetic", domains=(domain().model_copy(update={"via_limits": limits}),)
    )
    checks = checks_for(spec, evidence)
    prefix = "pcb-return-paths/pwm-return/vias"
    assert checks[f"{prefix}/endpoint-via-count/J1.7"].status == "PASS"
    assert checks[f"{prefix}/endpoint-via-count/J2.7"].status == "PASS"
    assert checks[f"{prefix}/distinct-endpoint-via-allocation"].status == "FAIL"
    result = pcb_return_via_allocation("test", evidence, group, vias, 5, 1, {"j1.7": 2})
    assert result.status == "PASS"
    with pytest.raises(ValidationError, match="must name reviewed domain pads"):
        domain().model_validate(
            {
                **domain().model_dump(),
                "via_limits": {**limits.model_dump(), "endpoint_via_count_overrides": {"J9.1": 2}},
            }
        )


def test_per_endpoint_radius_overrides_apply_to_matching() -> None:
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
    other = via.model_copy(update={"id": "e" * 64, "x_nm": 20})
    group = ("J1.7", "J2.7")
    evidence = snapshot(
        tuple(
            pad(
                p,
                connected=group,
                connected_vias=(via.id, other.id),
                positions_nm=((0 if p == "J1.7" else 10, 0),),
            )
            for p in group
        ),
        vias=(via, other),
    )
    limits = PcbReturnViaLimits(
        basis="Synthetic",
        maximum_endpoint_distance_nm=5,
        minimum_endpoint_via_count=1,
        endpoint_distance_overrides_nm={"J2.7": 10},
        require_distinct_endpoint_via_allocation=True,
    )
    spec = PcbReturnPathsAnalysis(
        basis="Synthetic", domains=(domain().model_copy(update={"via_limits": limits}),)
    )
    checks = checks_for(spec, evidence)
    prefix = "pcb-return-paths/pwm-return/vias"
    assert checks[f"{prefix}/endpoint-distance/J2.7"].status == "PASS"
    assert checks[f"{prefix}/distinct-endpoint-via-allocation"].status == "PASS"
    without_override = pcb_return_via_allocation("test", evidence, group, [via, other], 5, 1)
    assert without_override.status == "FAIL"
    with pytest.raises(ValidationError, match="require a default maximum distance"):
        PcbReturnViaLimits(basis="Synthetic", endpoint_distance_overrides_nm={"J1.7": 10})


def test_allocation_report_bounds_center_list() -> None:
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
    vias = [via.model_copy(update={"id": f"{i + 1:064x}", "x_nm": i}) for i in range(12)]
    evidence = snapshot((pad("J1.7"),), vias=tuple(vias))
    result = pcb_return_via_allocation("test", evidence, ("J1.7",), vias, 20, 12)
    assert result.status == "PASS"
    assert "2 more" in result.detail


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
