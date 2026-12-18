"""Track-width reports cannot be reused against changed requirements or boards."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_track_width_coverage_policy import normalize_track_width_coverage
from kicad_tooling.hwrepo.pcb_track_width_models import PcbTrackWidthCoverageReport
from tests.test_pcb_track_width import coach, coverage, mapping, requirement, snapshot, track

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


def test_stale_width_loss_map_is_blocked() -> None:
    original = mapping(requirement())
    report = coverage(original, snapshot(track("001", "VDD", 250_000)))
    changed = mapping(
        requirement().model_copy(
            update={"maximum_width_loss_nm": 1000, "width_loss_basis": "Synthetic etch"}
        )
    )
    result = normalize_track_width_coverage(
        DesignLintPolicy(pcb_track_width_map=changed), report, {}
    )
    assert result.status == "BLOCKED"
    assert "current project-authored map" in (result.issue or "")
    evaluated = evaluate(
        "synthetic-width",
        coach(),
        DesignLintPolicy(pcb_track_width_map=changed),
        pcb_track_width_coverage=report,
    )
    assert evaluated.status == "BLOCKED"
    assert evaluated.pcb_track_width.status == "BLOCKED"


def test_stale_board_and_disabled_rule() -> None:
    spec = mapping(requirement())
    report = coverage(spec, snapshot(track("001", "VDD", 250_000)))
    policy = DesignLintPolicy(pcb_track_width_map=spec)
    assert report.board_path is not None
    assert (
        normalize_track_width_coverage(policy, report, {report.board_path: "b" * 64}).status
        == "BLOCKED"
    )
    off = DesignLintPolicy(
        pcb_track_width_map=spec,
        rules=(
            DesignLintRuleOverride(
                rule_id="pcb.minimum_track_width", mode="off", reason="Synthetic"
            ),
        ),
    )
    assert normalize_track_width_coverage(off, report, {}).status == "DISABLED"


def test_expired_off_override_restores_native_width_evidence() -> None:
    spec = mapping(requirement())
    report = coverage(spec, snapshot(track("001", "VDD", 250_000)))
    policy = DesignLintPolicy(
        review_date="2026-12-19",
        pcb_track_width_map=spec,
        rules=(
            DesignLintRuleOverride(
                rule_id="pcb.minimum_track_width",
                mode="off",
                reason="Temporary synthetic review",
                valid_through="2026-12-18",
            ),
        ),
    )
    result = normalize_track_width_coverage(policy, report, {})
    assert result.status == "COMPLETE"
    assert result.mode == "review"


def test_matching_digest_cannot_hide_changed_entry_thresholds() -> None:
    spec = mapping(requirement())
    report = coverage(spec, snapshot(track("001", "VDD", 250_000)))
    changed = report.entries[0].model_copy(update={"minimum_width_um": 251, "tracks": ()})
    altered = report.model_copy(update={"entries": (changed,)})
    result = normalize_track_width_coverage(DesignLintPolicy(pcb_track_width_map=spec), altered, {})
    assert result.status == "BLOCKED"
    assert "entries differ" in (result.issue or "")


def test_width_report_from_different_netlist_is_blocked() -> None:
    spec = mapping(requirement())
    report = coverage(spec, snapshot(track("001", "VDD", 250_000)))
    result = normalize_track_width_coverage(
        DesignLintPolicy(pcb_track_width_map=spec), report, {}, "a" * 64
    )
    assert result.status == "BLOCKED"
    assert "native netlist" in (result.issue or "")


def test_scanned_report_requires_consistent_nonempty_entries() -> None:
    report = coverage(mapping(requirement()), snapshot(track("001", "VDD", 250_000)))
    for changes in (
        {"entries": ()},
        {"entries": report.entries * 2},
        {"status": "INCOMPLETE"},
    ):
        with pytest.raises(ValidationError):
            PcbTrackWidthCoverageReport.model_validate({**report.model_dump(), **changes})


def test_layer_scope_and_missing_layer_remain_distinct() -> None:
    item = requirement().model_copy(update={"copper_layers": ("F.Cu", "B.Cu")})
    report = coverage(mapping(item), snapshot(track("001", "VDD", 250_000)))
    assert report.status == "INCOMPLETE"
    assert len(report.entries[0].tracks) == 1
    assert "B.Cu" in report.entries[0].issues[0]
    scoped = item.model_copy(update={"copper_layers": ("B.Cu",)})
    report = coverage(mapping(scoped), snapshot(track("001", "VDD", 250_000)))
    assert not report.entries[0].tracks
    assert report.status == "INCOMPLETE"


def test_disjoint_layer_requirements_can_share_a_net() -> None:
    front = requirement().model_copy(update={"copper_layers": ("F.Cu",)})
    back = requirement(id="back").model_copy(update={"copper_layers": ("B.Cu",)})
    assert len(mapping(front, back).requirements) == 2
    with pytest.raises(ValidationError, match="overlap"):
        mapping(front, back.model_copy(update={"copper_layers": ("F.Cu",)}))


def test_geometry_scope_requires_known_native_kinds() -> None:
    segment = requirement().model_copy(update={"geometry_kind": "segment"})
    arc = requirement(id="arc").model_copy(update={"geometry_kind": "arc"})
    spec = mapping(segment, arc)
    unknown = track("001", "VDD", 250_000)
    known = track("002", "VDD", 250_000).model_copy(update={"geometry_kind": "segment"})
    report = coverage(spec, snapshot(unknown, known))
    assert report.status == "INCOMPLETE"
    assert len(report.entries[0].tracks) == 1
    assert "unknown" in report.entries[0].issues[0]
    assert not report.entries[1].tracks
