"""Synthetic geometry limits for reviewed PCB return vias."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.models import PcbViaObservation
from kicad_tooling.hwrepo.pcb_connectivity_observations import PcbViaLayerWidth
from kicad_tooling.hwrepo.pcb_return_path_models import PcbReturnPathsAnalysis
from kicad_tooling.hwrepo.pcb_return_via_models import PcbReturnViaLimits
from tests.design_lint_fixtures.pcb_return_paths import checks_for, domain, pad, snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


def test_via_limits_require_a_reviewed_dimension() -> None:
    with pytest.raises(ValidationError, match="at least one reviewed dimension or count"):
        PcbReturnViaLimits(basis="Synthetic fabrication limit")


@pytest.mark.parametrize(("annular_nm", "expected"), ((250_000, "PASS"), (250_001, "FAIL")))
def test_return_via_annular_boundary(annular_nm: int, expected: str) -> None:
    via = PcbViaObservation(
        id="d" * 64,
        net="0V_PWM",
        x_nm=1,
        y_nm=1,
        start_layer="F.Cu",
        end_layer="B.Cu",
        diameter_nm=800_000,
        drill_nm=300_000,
        kind="through",
        multiplicity=1,
        layer_widths=(
            PcbViaLayerWidth(layer="F.Cu", diameter_nm=800_000),
            PcbViaLayerWidth(layer="B.Cu", diameter_nm=800_000),
        ),
    )
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic reviewed return",
        domains=(
            domain().model_copy(
                update={
                    "via_limits": PcbReturnViaLimits(
                        basis="Synthetic nominal fabrication limits",
                        minimum_diameter_nm=800_000,
                        minimum_drill_nm=300_000,
                        minimum_annular_width_nm=annular_nm,
                    )
                }
            ),
        ),
    )
    group = ("J1.7", "J2.7")
    evidence = snapshot(
        tuple(pad(item, connected=group, connected_vias=(via.id,)) for item in group),
        vias=(via,),
    )
    checks = checks_for(requirement, evidence)
    assert checks[f"pcb-return-paths/pwm-return/vias/{via.id}"].status == expected
    stale = evidence.model_copy(update={"zones_refilled": False})
    assert checks_for(requirement, stale)["pcb-return-paths/pwm-return/vias"].status == "NOT_RUN"


def test_unrelated_via_cannot_satisfy_return_limit() -> None:
    limits = PcbReturnViaLimits(
        basis="Synthetic via requirement", kind="micro", minimum_drill_nm=100
    )
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic reviewed return",
        domains=(domain().model_copy(update={"via_limits": limits}),),
    )
    evidence = snapshot((pad("J1.7"), pad("J2.7")))
    assert checks_for(requirement, evidence)["pcb-return-paths/pwm-return/vias"].status == "NOT_RUN"


def test_minimum_via_count_uses_distinct_centers_on_connected_return() -> None:
    first = PcbViaObservation(
        id="d" * 64,
        net="0V_PWM",
        x_nm=1,
        y_nm=1,
        start_layer="F.Cu",
        end_layer="B.Cu",
        diameter_nm=800_000,
        drill_nm=300_000,
        kind="through",
        multiplicity=2,
    )
    coincident = first.model_copy(update={"id": "e" * 64, "diameter_nm": 900_000})
    separate = first.model_copy(update={"id": "f" * 64, "x_nm": 2, "multiplicity": 1})
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic reviewed return",
        domains=(
            domain().model_copy(
                update={
                    "via_limits": PcbReturnViaLimits(
                        basis="Synthetic minimum stitching count",
                        minimum_count=2,
                    )
                }
            ),
        ),
    )
    group = ("J1.7", "J2.7")

    def observed(vias: tuple[PcbViaObservation, ...]):
        return snapshot(
            tuple(
                pad(item, connected=group, connected_vias=tuple(v.id for v in vias))
                for item in group
            ),
            vias=vias,
        )

    key = "pcb-return-paths/pwm-return/vias/minimum-count"
    assert checks_for(requirement, observed((first, coincident)))[key].status == "FAIL"
    assert checks_for(requirement, observed((first, coincident, separate)))[key].status == "PASS"
    disconnected = snapshot(
        (pad("J1.7", connected_vias=(first.id,)), pad("J2.7")),
        vias=(first,),
    )
    assert (
        checks_for(requirement, disconnected)["pcb-return-paths/pwm-return/vias"].status
        == "NOT_RUN"
    )


def test_via_span_filters_count_and_requires_native_stack() -> None:
    via = PcbViaObservation(
        id="d" * 64,
        net="0V_PWM",
        x_nm=1,
        y_nm=1,
        start_layer="F.Cu",
        end_layer="B.Cu",
        diameter_nm=800_000,
        drill_nm=300_000,
        kind="through",
        multiplicity=1,
        layer_widths=(
            PcbViaLayerWidth(layer="F.Cu", diameter_nm=800_000),
            PcbViaLayerWidth(layer="B.Cu", diameter_nm=800_000),
        ),
    )
    limits = PcbReturnViaLimits(
        basis="Synthetic layer transition", layer_span=("In1.Cu", "F.Cu"), minimum_count=1
    )
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic reviewed return",
        domains=(domain().model_copy(update={"via_limits": limits}),),
    )
    group = ("J1.7", "J2.7")
    evidence = snapshot(
        tuple(pad(item, connected=group, connected_vias=(via.id,)) for item in group),
        vias=(via,),
    )
    prefix = "pcb-return-paths/pwm-return/vias"
    assert checks_for(requirement, evidence)[prefix].status == "NOT_RUN"
    stack = evidence.model_copy(
        update={"schema_version": "7", "copper_layers": ("F.Cu", "In1.Cu", "In2.Cu", "B.Cu")}
    )
    assert checks_for(requirement, stack)[f"{prefix}/minimum-count"].status == "FAIL"
    matching = limits.model_copy(update={"layer_span": ("B.Cu", "F.Cu")})
    control = requirement.model_copy(
        update={"domains": (domain().model_copy(update={"via_limits": matching}),)}
    )
    assert checks_for(control, stack)[f"{prefix}/minimum-count"].status == "PASS"


@pytest.mark.parametrize("span", [("F.Cu", "F.Cu"), ("F.Cu", "Inner")])
def test_via_span_requires_distinct_canonical_layers(span: tuple[str, str]) -> None:
    with pytest.raises(ValidationError, match="distinct canonical copper layers"):
        PcbReturnViaLimits(basis="Synthetic span", layer_span=span, minimum_count=1)


def test_narrow_inner_layer_cannot_pass_top_layer_annular_limit() -> None:
    via = PcbViaObservation(
        id="d" * 64,
        net="0V_PWM",
        x_nm=1,
        y_nm=1,
        start_layer="F.Cu",
        end_layer="B.Cu",
        diameter_nm=800_000,
        drill_nm=300_000,
        kind="through",
        multiplicity=1,
        layer_widths=(
            PcbViaLayerWidth(layer="F.Cu", diameter_nm=800_000),
            PcbViaLayerWidth(layer="In1.Cu", diameter_nm=500_000),
            PcbViaLayerWidth(layer="In2.Cu", diameter_nm=800_000),
            PcbViaLayerWidth(layer="B.Cu", diameter_nm=800_000),
        ),
    )
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic reviewed return",
        domains=(
            domain().model_copy(
                update={
                    "via_limits": PcbReturnViaLimits(
                        basis="Synthetic annular floor", minimum_annular_width_nm=150_000
                    )
                }
            ),
        ),
    )
    group = ("J1.7", "J2.7")
    evidence = snapshot(
        tuple(pad(item, connected=group, connected_vias=(via.id,)) for item in group), vias=(via,)
    )
    check = checks_for(requirement, evidence)[f"pcb-return-paths/pwm-return/vias/{via.id}"]
    assert check.status == "FAIL"
    assert "500000" in check.detail
    legacy = evidence.model_copy(update={"vias": (via.model_copy(update={"layer_widths": ()}),)})
    assert checks_for(requirement, legacy)[check.id].status == "NOT_RUN"
