"""Arc-width findings retain native geometry for reviewer localization."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_track_width_models import PcbTrackWidthMeasurement
from tests.test_pcb_track_width import RULE, coach, coverage, mapping, requirement, snapshot, track

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


def test_arc_finding_retains_midpoint_and_length() -> None:
    arc = track("001", "VDD", 250_000).model_copy(
        update={
            "geometry_kind": "arc",
            "arc_mid_nm": (12_000_000, 8_000_000),
            "arc_length_nm": 20_000_000,
        }
    )
    spec = mapping(requirement(minimum_um=251).model_copy(update={"geometry_kind": "arc"}))
    measured = coverage(spec, snapshot(arc))
    measurement = measured.entries[0].tracks[0]
    assert measurement.arc_mid_nm == arc.arc_mid_nm
    assert measurement.arc_length_nm == arc.arc_length_nm
    report = evaluate(
        "synthetic-width",
        coach(),
        DesignLintPolicy(pcb_track_width_map=spec),
        pcb_track_width_coverage=measured,
    )
    finding = next(item for item in report.findings if item.rule_id == RULE)
    assert (
        "midpoint 12000000,8000000 nm; arc length 20000000 nm"
        in finding.evidence["measured_tracks"][0]
    )


def test_arc_measurement_rejects_partial_or_segment_arc_geometry() -> None:
    base = {
        "track_uuid": "00000000-0000-0000-0000-000000000001",
        "layer": "F.Cu",
        "width_nm": 250_000,
        "minimum_width_um": 250,
        "start_nm": (0, 0),
        "end_nm": (1, 1),
        "below_minimum": False,
    }
    for extra in (
        {"geometry_kind": "arc", "arc_mid_nm": (1, 0)},
        {"geometry_kind": "segment", "arc_mid_nm": (1, 0), "arc_length_nm": 2},
    ):
        with pytest.raises(ValidationError):
            PcbTrackWidthMeasurement.model_validate({**base, **extra})
