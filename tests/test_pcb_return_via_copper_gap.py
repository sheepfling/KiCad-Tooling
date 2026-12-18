"""Exact shared-layer copper gap checks for reviewed return vias."""

import pytest

from kicad_tooling.hwrepo.pcb_connectivity_observations import PcbViaLayerWidth, PcbViaObservation
from kicad_tooling.hwrepo.pcb_return_path_models import PcbReturnPathsAnalysis
from kicad_tooling.hwrepo.pcb_return_via_copper_gap import pcb_return_via_copper_gap
from kicad_tooling.hwrepo.pcb_return_via_models import PcbReturnViaLimits
from tests.design_lint_fixtures.pcb_return_paths import checks_for, domain, pad, snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


def _via() -> PcbViaObservation:
    return PcbViaObservation(
        id="d" * 64,
        net="RETURN",
        x_nm=0,
        y_nm=0,
        start_layer="F.Cu",
        end_layer="B.Cu",
        diameter_nm=800_000,
        drill_nm=300_000,
        kind="through",
        multiplicity=1,
        layer_widths=(
            PcbViaLayerWidth(layer="F.Cu", diameter_nm=800_000),
            PcbViaLayerWidth(layer="B.Cu", diameter_nm=1_000_000),
        ),
    )


@pytest.mark.parametrize(("distance", "status"), ((1_100_000, "PASS"), (1_099_999, "FAIL")))
def test_gap_uses_widest_shared_layer(distance: int, status: str) -> None:
    first = _via()
    second = first.model_copy(update={"id": "e" * 64, "x_nm": distance})
    result = pcb_return_via_copper_gap("vias", [first, second], 100_000, schema_version=18)
    assert result.status == status
    assert result == pcb_return_via_copper_gap("vias", [second, first], 100_000, schema_version=18)


def test_gap_requires_layer_evidence_and_rejects_coincident_duplicates() -> None:
    first = _via()
    assert pcb_return_via_copper_gap("vias", [first], 1, schema_version=17).status == "NOT_RUN"
    duplicate = first.model_copy(update={"multiplicity": 2})
    assert pcb_return_via_copper_gap("vias", [duplicate], 1, schema_version=18).status == "FAIL"
    assert PcbReturnViaLimits(basis="Synthetic", minimum_copper_gap_nm=1).minimum_copper_gap_nm == 1


def test_return_path_reports_missing_gap_schema() -> None:
    via = _via().model_copy(update={"net": "0V_PWM"})
    limits = PcbReturnViaLimits(basis="Synthetic gap", minimum_copper_gap_nm=100_000)
    requirement = PcbReturnPathsAnalysis(
        basis="Synthetic return", domains=(domain().model_copy(update={"via_limits": limits}),)
    )
    group = ("J1.7", "J2.7")
    evidence = snapshot(
        tuple(pad(item, connected=group, connected_vias=(via.id,)) for item in group), vias=(via,)
    )
    assert (
        checks_for(requirement, evidence)["pcb-return-paths/pwm-return/vias/copper-gap"].status
        == "NOT_RUN"
    )
