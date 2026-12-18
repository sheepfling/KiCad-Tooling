"""Restrict reviewed via populations to one exact native net."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.models import PcbNetTieObservation
from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbViaObservation
from kicad_tooling.hwrepo.pcb_return_path_models import (
    PcbReturnBondRequirement,
    PcbReturnPathsAnalysis,
)
from kicad_tooling.hwrepo.pcb_return_via_models import PcbReturnViaLimits
from tests.design_lint_fixtures.pcb_return_paths import (
    NET_TIE,
    checks_for,
    domain,
    endpoint,
    pad,
    snapshot,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


def test_via_net_scope_excludes_other_connected_net() -> None:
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
    other = via.model_copy(update={"id": "e" * 64, "net": "OTHER", "x_nm": 10})
    first = ("J1.7", "NT1.1")
    second = ("J2.7", "NT1.2")
    evidence = snapshot(
        tuple(
            pad(
                p,
                connected=first,
                connected_vias=(via.id,),
                footprint=NET_TIE if p.startswith("NT") else "Synthetic:DB9",
            )
            for p in first
        )
        + tuple(
            pad(
                p,
                net="OTHER",
                connected=second,
                connected_vias=(other.id,),
                footprint=NET_TIE if p.startswith("NT") else "Synthetic:DB9",
            )
            for p in second
        ),
        vias=(via, other),
        ties=(
            PcbNetTieObservation(
                reference="NT1", footprint=NET_TIE, dnp=False, pad_groups=(("NT1.1", "NT1.2"),)
            ),
        ),
    )
    for net, minimum, expected in (
        (None, 2, "PASS"),
        ("0v_pwm", 2, "FAIL"),
        ("OTHER", 1, "PASS"),
        ("MISSING", 1, "FAIL"),
    ):
        limits = PcbReturnViaLimits(basis="Synthetic net scope", net=net, minimum_count=minimum)
        spec = PcbReturnPathsAnalysis(
            basis="Synthetic",
            domains=(
                domain(
                    topology="bonded",
                    endpoints=(endpoint("J1.7"), endpoint("J2.7", "OTHER")),
                    bonds=(
                        PcbReturnBondRequirement(
                            reference="NT1", footprint=NET_TIE, pad_groups=(("NT1.1", "NT1.2"),)
                        ),
                    ),
                ).model_copy(update={"via_limits": limits}),
            ),
        )
        assert (
            checks_for(spec, evidence)["pcb-return-paths/pwm-return/vias/minimum-count"].status
            == expected
        )
        inventory = checks_for(spec, evidence).get("pcb-return-paths/pwm-return/vias/net-inventory")
        assert (inventory is not None) == (net == "MISSING")
        if inventory is not None:
            assert inventory.status == "FAIL"


def test_bonded_domain_can_require_each_endpoint_own_net() -> None:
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
    first, second = ("J1.7", "NT1.1"), ("J2.7", "NT1.2")
    evidence = snapshot(
        tuple(
            pad(
                p,
                connected=first,
                connected_vias=(via.id,),
                footprint=NET_TIE if p.startswith("NT") else "Synthetic:DB9",
            )
            for p in first
        )
        + tuple(
            pad(
                p,
                net="OTHER",
                connected=second,
                footprint=NET_TIE if p.startswith("NT") else "Synthetic:DB9",
            )
            for p in second
        ),
        vias=(via,),
        ties=(
            PcbNetTieObservation(
                reference="NT1", footprint=NET_TIE, dnp=False, pad_groups=(("NT1.1", "NT1.2"),)
            ),
        ),
    )
    limits = PcbReturnViaLimits(
        basis="Synthetic",
        maximum_endpoint_distance_nm=10,
        minimum_endpoint_via_count=1,
        require_same_net_endpoint_vias=True,
        require_distinct_endpoint_via_allocation=True,
    )
    spec = PcbReturnPathsAnalysis(
        basis="Synthetic",
        domains=(
            domain(
                topology="bonded",
                endpoints=(endpoint("J1.7"), endpoint("J2.7", "OTHER")),
                bonds=(
                    PcbReturnBondRequirement(
                        reference="NT1", footprint=NET_TIE, pad_groups=(("NT1.1", "NT1.2"),)
                    ),
                ),
            ).model_copy(update={"via_limits": limits}),
        ),
    )
    checks = checks_for(spec, evidence)
    prefix = "pcb-return-paths/pwm-return/vias"
    assert checks[f"{prefix}/endpoint-via-count/J1.7"].status == "PASS"
    assert checks[f"{prefix}/endpoint-via-count/J2.7"].status == "FAIL"
    assert checks[f"{prefix}/distinct-endpoint-via-allocation"].status == "FAIL"
    with pytest.raises(ValidationError, match="require a maximum endpoint distance"):
        PcbReturnViaLimits(basis="Synthetic", require_same_net_endpoint_vias=True)
