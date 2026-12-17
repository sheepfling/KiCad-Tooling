"""Synthetic current-density screens with exact finished-width boundaries."""

import hashlib

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_pcb_coverage_common import map_sha256
from kicad_tooling.hwrepo.models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_track_cross_section import PcbTrackCrossSectionScreen
from kicad_tooling.hwrepo.pcb_track_width_models import PcbTrackWidthRequirement
from tests.test_pcb_track_current_screen import screen
from tests.test_pcb_track_width import coach, coverage, mapping, snapshot, track
from tests.test_pcb_track_width import requirement as plain_requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


def cross_section(current: float = 1.0) -> PcbTrackCrossSectionScreen:
    return PcbTrackCrossSectionScreen(
        basis="Synthetic reviewed DC current density",
        conditions="Synthetic minimum finished outer copper",
        maximum_expected_current_a=current,
        minimum_finished_copper_thickness_um=35,
        maximum_current_density_a_per_mm2=100,
    )


def requirement(current: float = 1.0) -> PcbTrackWidthRequirement:
    return PcbTrackWidthRequirement(
        id="rail",
        basis="Synthetic rail",
        net="VDD",
        minimum_width_um=250,
        cross_section_screen=cross_section(current),
    )


@pytest.mark.parametrize(("current", "width"), [(0.7, 250), (0.875, 250), (1.0, 286), (1.001, 286)])
def test_current_density_rounds_up_and_respects_fabrication_floor(
    current: float, width: int
) -> None:
    assert requirement(current).effective_minimum_width_um == width


def test_current_density_fault_preserves_inputs_and_finished_width() -> None:
    spec = mapping(requirement())
    measured = coverage(spec, snapshot(track("001", "VDD", 285_999)))
    report = evaluate(
        "synthetic-width",
        coach(),
        DesignLintPolicy(pcb_track_width_map=spec),
        pcb_track_width_coverage=measured,
    )
    finding = next(item for item in report.findings if item.rule_id == "pcb.minimum_track_width")
    assert finding.evidence["cross_section_required_width_um"] == ("286",)
    assert finding.evidence["minimum_finished_copper_thickness_um"] == ("35",)
    assert finding.evidence["maximum_current_density_a_per_mm2"] == ("100.0",)
    assert finding.evidence["maximum_expected_current_a"] == ("1.0",)


def test_current_density_boundary_and_stale_source_contract() -> None:
    spec = mapping(requirement())
    measured = coverage(spec, snapshot(track("001", "VDD", 286_000)))
    assert (
        evaluate(
            "synthetic-width",
            coach(),
            DesignLintPolicy(pcb_track_width_map=spec),
            pcb_track_width_coverage=measured,
        ).status
        == "PASS"
    )
    assert (
        evaluate(
            "synthetic-width",
            coach(),
            DesignLintPolicy(pcb_track_width_map=mapping(requirement(1.01))),
            pcb_track_width_coverage=measured,
        ).status
        != "PASS"
    )


def test_cross_section_requires_exact_net_and_one_current_model() -> None:
    for net, table in (("*", None), ("VDD", screen())):
        with pytest.raises(ValidationError):
            PcbTrackWidthRequirement(
                id="rail",
                basis="Synthetic",
                net=net,
                minimum_width_um=250,
                current_screen=table,
                cross_section_screen=cross_section(),
            )
    for field in (
        "maximum_expected_current_a",
        "minimum_finished_copper_thickness_um",
        "maximum_current_density_a_per_mm2",
    ):
        values = cross_section().model_dump()
        values[field] = 0
        with pytest.raises(ValidationError):
            PcbTrackCrossSectionScreen.model_validate(values)


def test_absent_current_models_preserve_legacy_map_digest() -> None:
    spec = mapping(plain_requirement())
    previous = spec.model_dump_json(
        exclude={
            "requirements": {
                0: {
                    "current_screen",
                    "cross_section_screen",
                    "maximum_width_loss_nm",
                    "width_loss_basis",
                    "copper_layers",
                    "maximum_width_um",
                    "maximum_width_gain_nm",
                    "width_gain_basis",
                    "geometry_kind",
                }
            }
        }
    )
    assert map_sha256(spec) == hashlib.sha256(previous.encode()).hexdigest()
