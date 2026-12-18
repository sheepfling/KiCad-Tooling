"""Shared-layer stitch-hop evidence and project policy."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_connectivity_observations import (
    PcbFootprintPlacementObservation,
    PcbViaLayerWidth,
    PcbViaObservation,
)
from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot
from kicad_tooling.hwrepo.pcb_return_path_models import PcbReturnPathsAnalysis
from kicad_tooling.hwrepo.pcb_return_via_layer_chain import pcb_return_via_layer_chain
from kicad_tooling.hwrepo.pcb_return_via_models import PcbReturnViaLimits
from tests.design_lint_fixtures.pcb_return_paths import checks_for, domain, pad, snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


def _via(index: int, x: int, layers: tuple[str, ...]) -> PcbViaObservation:
    return PcbViaObservation(
        id=str(index) * 64,
        net="0V_PWM",
        x_nm=x,
        y_nm=0,
        start_layer=layers[0],
        end_layer=layers[-1],
        diameter_nm=800_000,
        drill_nm=300_000,
        kind="blind",
        multiplicity=1,
        layer_widths=tuple(PcbViaLayerWidth(layer=layer, diameter_nm=800_000) for layer in layers),
    )


def test_shared_layer_chain_requires_reviewed_hop() -> None:
    with pytest.raises(ValidationError, match="require a maximum stitch hop"):
        PcbReturnViaLimits(basis="Synthetic", require_shared_layer_stitch_hops=True)


@pytest.mark.parametrize(
    ("middle_layers", "status"), ((("F.Cu", "In1.Cu"), "FAIL"), (("F.Cu", "In2.Cu"), "PASS"))
)
def test_chain_requires_shared_layers(middle_layers: tuple[str, ...], status: str) -> None:
    vias = [
        _via(1, 0, ("F.Cu", "In1.Cu")),
        _via(2, 5, middle_layers),
        _via(3, 10, ("In2.Cu", "B.Cu")),
    ]
    result = pcb_return_via_layer_chain("vias", vias, 5, schema_version=18)
    assert result.status == status
    assert result == pcb_return_via_layer_chain("vias", vias[::-1], 5, schema_version=18)
    assert pcb_return_via_layer_chain("vias", vias, 4, schema_version=18).status == "FAIL"


def test_chain_missing_evidence_is_unverified() -> None:
    vias = [_via(1, 0, ("F.Cu", "In1.Cu")), _via(2, 5, ("F.Cu", "In1.Cu"))]
    assert pcb_return_via_layer_chain("vias", vias, 5, schema_version=17).status == "NOT_RUN"
    vias[1] = vias[1].model_copy(update={"layer_widths": ()})
    assert pcb_return_via_layer_chain("vias", vias, 5, schema_version=18).status == "NOT_RUN"
    assert pcb_return_via_layer_chain("vias", vias[:1], 5, schema_version=18).status == "NOT_RUN"


def test_project_option_reports_missing_native_evidence() -> None:
    vias = (_via(1, 0, ("F.Cu", "In1.Cu")), _via(2, 5, ("F.Cu", "In1.Cu")))
    limits = PcbReturnViaLimits(
        basis="Synthetic", maximum_stitch_hop_nm=5, require_shared_layer_stitch_hops=True
    )
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic", domains=(domain().model_copy(update={"via_limits": limits}),)
    )
    group = ("J1.7", "J2.7")
    evidence = snapshot(
        tuple(
            pad(item, connected=group, connected_vias=tuple(v.id for v in vias)) for item in group
        ),
        vias=vias,
    )
    rows = checks_for(requirement, evidence)
    assert rows["pcb-return-paths/pwm-return/vias/stitch-chain"].status == "PASS"
    assert rows["pcb-return-paths/pwm-return/vias/shared-layer-stitch-chain"].status == "NOT_RUN"


def test_project_option_uses_validated_native_layer_inventory() -> None:
    vias = (_via(1, 0, ("F.Cu", "In1.Cu")), _via(2, 5, ("In2.Cu", "B.Cu")))
    limits = PcbReturnViaLimits(
        basis="Synthetic", maximum_stitch_hop_nm=5, require_shared_layer_stitch_hops=True
    )
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic", domains=(domain().model_copy(update={"via_limits": limits}),)
    )
    group = ("J1.7", "J2.7")
    evidence = snapshot(
        tuple(
            pad(item, connected=group, connected_vias=tuple(v.id for v in vias)) for item in group
        ),
        vias=vias,
    )
    native = PcbConnectivitySnapshot.model_validate(
        {
            **evidence.model_dump(),
            "schema_version": "18",
            "copper_layers": ("F.Cu", "In1.Cu", "In2.Cu", "B.Cu"),
            "footprints": tuple(
                PcbFootprintPlacementObservation(
                    reference=reference,
                    footprint="Synthetic:DB9",
                    dnp=False,
                    value="Synthetic",
                    position_nm=(0, 0),
                    orientation_microdegrees=0,
                    side="F.Cu",
                )
                for reference in ("J1", "J2")
            ),
        }
    )
    rows = checks_for(requirement, native)
    assert rows["pcb-return-paths/pwm-return/vias/stitch-chain"].status == "PASS"
    assert rows["pcb-return-paths/pwm-return/vias/shared-layer-stitch-chain"].status == "FAIL"
