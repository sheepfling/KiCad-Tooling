"""Reviewed trace loss adds a width floor to the current-density screen."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_track_dc_loss import PcbTrackDcLossScope
from kicad_tooling.hwrepo.pcb_track_width_models import PcbTrackWidthRequirement
from tests.test_pcb_track_cross_section import cross_section
from tests.test_pcb_track_width import coach, coverage, mapping, snapshot, track

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


def _loss() -> PcbTrackDcLossScope:
    return PcbTrackDcLossScope(
        maximum_path_length_mm=100,
        maximum_resistivity_nanoohm_m=20,
        maximum_drop_v=0.1,
        maximum_loss_w=0.1,
        basis="Synthetic uniform hot copper path",
    )


def test_trace_loss_width_and_native_boundary() -> None:
    screen = cross_section().model_copy(update={"dc_loss": _loss()})
    # The loss limit is more restrictive than the density floor of 286 µm.
    assert _loss().required_width_um(1, 35) == 572
    assert screen.required_finished_width_um == 572
    requirement = PcbTrackWidthRequirement(
        id="rail", basis="Synthetic", net="VDD", minimum_width_um=100, cross_section_screen=screen
    )
    spec = mapping(requirement)
    for width, expected in ((572_000, False), (571_999, True)):
        measured = coverage(spec, snapshot(track("001", "VDD", width)))
        report = evaluate(
            "synthetic-width",
            coach(),
            DesignLintPolicy(pcb_track_width_map=spec),
            pcb_track_width_coverage=measured,
        )
        findings = [item for item in report.findings if item.rule_id == "pcb.minimum_track_width"]
        assert bool(findings) == expected
        if findings:
            assert findings[0].evidence["dc_loss_required_width_um"] == ("572",)


def test_loss_limit_and_power_bound() -> None:
    loss = _loss()
    assert (
        loss.model_copy(update={"maximum_drop_v": None, "maximum_loss_w": 0.1}).required_width_um(
            2, 35
        )
        == 2286
    )
    with pytest.raises(ValidationError):
        PcbTrackDcLossScope.model_validate(
            {**loss.model_dump(), "maximum_drop_v": None, "maximum_loss_w": None}
        )
