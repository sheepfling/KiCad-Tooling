"""Synthetic geometry cases for the configurable via-under-body review screen."""

from __future__ import annotations

from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_pcb_via_under_body_candidate_evidence import (
    PcbViaUnderBodyCandidate,
    PcbViaUnderBodyMissingOutlineEvidence,
    PcbViaUnderBodyOverlapEvidence,
    PcbViaUnderBodyUnavailableEvidence,
    project_pcb_via_under_body_candidate_evidence,
)
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.pcb_connectivity_observations import (
    PcbFootprintPlacementObservation,
    PcbViaObservation,
)
from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot
from kicad_tooling.hwrepo.pcb_via_under_body import (
    pcb_via_under_body_candidates,
    pcb_via_under_body_unavailable_candidate,
)
from kicad_tooling.hwrepo.pcb_via_under_body_models import (
    PcbFootprintOutlineObservation,
    PcbViaUnderBodyConfig,
)
from tests.design_lint_fixtures import coach

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]

_BODY_RING = (
    (-2_000_000, -2_000_000),
    (2_000_000, -2_000_000),
    (2_000_000, 2_000_000),
    (-2_000_000, 2_000_000),
)


def snapshot(
    *,
    reference: str = "U1",
    footprint: str = "Synthetic:QFN-16",
    via_position_nm: tuple[int, int] = (0, 0),
    outline_source: str = "fab",
    outline: tuple[tuple[int, int], ...] = _BODY_RING,
    dnp: bool = False,
    footprint_outlines: tuple[PcbFootprintOutlineObservation, ...] | None = None,
) -> PcbConnectivitySnapshot:
    source = PcbFootprintOutlineObservation(
        reference=reference,
        source=outline_source,
        outlines_nm=(outline,),
    )
    return PcbConnectivitySnapshot(
        schema_version="16",
        board_sha256="a" * 64,
        kicad_version="10.0.5",
        image="ghcr.io/kicad/kicad:10.0.5@sha256:" + "b" * 64,
        probe_sha256="c" * 64,
        zones_refilled=True,
        pads=(),
        net_ties=(),
        zones=(),
        vias=(
            PcbViaObservation(
                id="d" * 64,
                net="DATA",
                x_nm=via_position_nm[0],
                y_nm=via_position_nm[1],
                start_layer="F.Cu",
                end_layer="B.Cu",
                diameter_nm=600_000,
                drill_nm=300_000,
                kind="through",
                multiplicity=1,
            ),
        ),
        access_probe_observations=(),
        access_probe_requests_sha256=None,
        tracks=(),
        copper_layers=("F.Cu", "B.Cu"),
        rule_areas=(),
        footprints=(
            PcbFootprintPlacementObservation(
                reference=reference,
                footprint=footprint,
                dnp=dnp,
                value="synthetic",
                position_nm=(0, 0),
                orientation_microdegrees=0,
                side="F.Cu",
            ),
        ),
        footprint_outlines=(source,) if footprint_outlines is None else footprint_outlines,
        touch_pad_clearance_observations=(),
        touch_pad_clearance_requests_sha256=None,
    )


@pytest.mark.design_lint_rule(rule_id="pcb.via_under_body")
def test_via_inside_fab_hull_emits_source_bound_review_candidate() -> None:
    board = snapshot(via_position_nm=(1_000_000, 0))

    (candidate,) = pcb_via_under_body_candidates(
        board,
        board_sha256=board.board_sha256,
        snapshot_sha256="e" * 64,
    )

    assert candidate.rule_id == "pcb.via_under_body"
    assert candidate.subject == f"U1:via:{'d' * 64}"
    assert candidate.evidence["outline_source"] == ("fab",)
    assert len(candidate.evidence["outline_sha256"][0]) == 64
    assert candidate.evidence["board_sha256"] == (board.board_sha256,)
    assert candidate.evidence["snapshot_sha256"] == ("e" * 64,)
    assert "review its assembly" in candidate.message


@pytest.mark.design_lint_rule(rule_id="pcb.via_under_body")
def test_candidates_retain_typed_source_variants_and_project_existing_evidence() -> None:
    overlap_board = snapshot()
    (overlap,) = pcb_via_under_body_candidates(
        overlap_board,
        board_sha256=overlap_board.board_sha256,
        snapshot_sha256="e" * 64,
    )
    missing_board = snapshot(footprint_outlines=())
    (missing,) = pcb_via_under_body_candidates(
        missing_board,
        board_sha256=missing_board.board_sha256,
        snapshot_sha256="e" * 64,
    )

    assert isinstance(overlap, PcbViaUnderBodyCandidate)
    assert isinstance(overlap.source_evidence, PcbViaUnderBodyOverlapEvidence)
    assert set(overlap.evidence) == {
        "board_sha256",
        "snapshot_sha256",
        "probe_sha256",
        "kicad_version",
        "image",
        "scope_config_sha256",
        "footprint_patterns",
        "include_references",
        "exclude_references",
        "courtyard_fallback",
        "footprint_reference",
        "footprint",
        "outline_source",
        "outline_sha256",
        "via_id",
        "via_net",
        "via_position_nm",
        "via_diameter_nm",
    }
    assert (
        overlap.evidence
        == project_pcb_via_under_body_candidate_evidence(overlap.source_evidence).evidence
    )
    assert isinstance(missing.source_evidence, PcbViaUnderBodyMissingOutlineEvidence)
    assert set(missing.evidence) == {
        "board_sha256",
        "snapshot_sha256",
        "probe_sha256",
        "kicad_version",
        "image",
        "scope_config_sha256",
        "footprint_patterns",
        "include_references",
        "exclude_references",
        "courtyard_fallback",
        "footprint_reference",
        "footprint",
        "issue",
    }
    assert missing.evidence["issue"] == ("no Fab hull and no enabled courtyard fallback",)


@pytest.mark.design_lint_rule(rule_id="pcb.via_under_body")
def test_typed_candidate_rejects_detached_source_and_edited_projection() -> None:
    board = snapshot()
    (candidate,) = pcb_via_under_body_candidates(
        board,
        board_sha256=board.board_sha256,
        snapshot_sha256="e" * 64,
    )
    source = candidate.source_evidence
    assert isinstance(source, PcbViaUnderBodyOverlapEvidence)

    with pytest.raises(ValueError, match="via must match the current native snapshot"):
        replace(source, via=source.via.model_copy(update={"x_nm": source.via.x_nm + 1}))

    edited_evidence = dict(candidate.evidence)
    edited_evidence["via_net"] = ("OTHER",)
    with pytest.raises(ValueError, match="typed source projection"):
        replace(candidate, evidence=edited_evidence)


@pytest.mark.design_lint_rule(rule_id="pcb.via_under_body")
def test_unavailable_candidate_retains_a_typed_issue_and_legacy_projection() -> None:
    candidate = pcb_via_under_body_unavailable_candidate(
        "boards/source.kicad_pcb", "native geometry capture failed", "a" * 64
    )

    assert isinstance(candidate.source_evidence, PcbViaUnderBodyUnavailableEvidence)
    assert candidate.evidence == {
        "board_path": ("boards/source.kicad_pcb",),
        "issue": ("native geometry capture failed",),
        "board_sha256": ("a" * 64,),
    }


@pytest.mark.design_lint_rule(rule_id="pcb.via_under_body")
def test_via_tangent_to_fab_hull_is_reviewed_but_one_nanometer_clear_is_quiet() -> None:
    tangent = snapshot(via_position_nm=(2_300_000, 0))
    clear = snapshot(via_position_nm=(2_300_001, 0))

    assert (
        len(
            pcb_via_under_body_candidates(
                tangent, board_sha256=tangent.board_sha256, snapshot_sha256="e" * 64
            )
        )
        == 1
    )
    assert (
        pcb_via_under_body_candidates(
            clear, board_sha256=clear.board_sha256, snapshot_sha256="e" * 64
        )
        == ()
    )


@pytest.mark.design_lint_rule(rule_id="pcb.via_under_body")
def test_courtyard_fallback_and_project_scope_overrides_are_explicit() -> None:
    courtyard_only = snapshot(outline_source="courtyard", footprint="Synthetic:QFP-64")
    scoped = PcbViaUnderBodyConfig(footprint_patterns=("*QFP*",))
    excluded = PcbViaUnderBodyConfig(footprint_patterns=("*QFP*",), exclude_references=("U1",))
    explicit = PcbViaUnderBodyConfig(
        footprint_patterns=("never-match",), include_references=("U1",)
    )

    (candidate,) = pcb_via_under_body_candidates(
        courtyard_only,
        board_sha256=courtyard_only.board_sha256,
        snapshot_sha256="e" * 64,
        config=scoped,
    )
    assert candidate.evidence["outline_source"] == ("courtyard",)
    assert (
        len(
            pcb_via_under_body_candidates(
                courtyard_only,
                board_sha256=courtyard_only.board_sha256,
                snapshot_sha256="e" * 64,
                config=explicit,
            )
        )
        == 1
    )
    assert (
        pcb_via_under_body_candidates(
            courtyard_only,
            board_sha256=courtyard_only.board_sha256,
            snapshot_sha256="e" * 64,
            config=excluded,
        )
        == ()
    )


@pytest.mark.design_lint_rule(rule_id="pcb.via_under_body")
def test_disabled_courtyard_fallback_keeps_missing_fab_evidence_visible() -> None:
    courtyard_only = snapshot(outline_source="courtyard", footprint="Synthetic:QFN-16")

    (candidate,) = pcb_via_under_body_candidates(
        courtyard_only,
        board_sha256=courtyard_only.board_sha256,
        snapshot_sha256="e" * 64,
        config=PcbViaUnderBodyConfig(fallback_to_courtyard=False),
    )

    assert candidate.subject == "U1:body-outline"
    assert candidate.evidence["issue"] == ("Fab hull absent and courtyard fallback disabled",)


@pytest.mark.design_lint_rule(rule_id="pcb.via_under_body")
def test_dnp_footprints_are_not_screened() -> None:
    board = snapshot(dnp=True)

    assert (
        pcb_via_under_body_candidates(
            board, board_sha256=board.board_sha256, snapshot_sha256="e" * 64
        )
        == ()
    )


@pytest.mark.design_lint_rule(rule_id="pcb.via_under_body")
def test_missing_body_hull_is_an_incomplete_review_candidate() -> None:
    board = snapshot(footprint_outlines=())

    (candidate,) = pcb_via_under_body_candidates(
        board,
        board_sha256=board.board_sha256,
        snapshot_sha256="e" * 64,
    )

    assert candidate.subject == "U1:body-outline"
    assert candidate.evidence["issue"] == ("no Fab hull and no enabled courtyard fallback",)


@pytest.mark.design_lint_rule(rule_id="pcb.via_under_body")
def test_translating_a_via_and_outline_together_preserves_detection() -> None:
    base = snapshot(via_position_nm=(0, 0))
    translated = snapshot(
        via_position_nm=(10_000_000, 20_000_000),
        outline=(
            (8_000_000, 18_000_000),
            (12_000_000, 18_000_000),
            (12_000_000, 22_000_000),
            (8_000_000, 22_000_000),
        ),
    )

    first = pcb_via_under_body_candidates(
        base, board_sha256=base.board_sha256, snapshot_sha256="e" * 64
    )
    second = pcb_via_under_body_candidates(
        translated, board_sha256=translated.board_sha256, snapshot_sha256="e" * 64
    )

    assert len(first) == len(second) == 1


@pytest.mark.design_lint_rule(rule_id="pcb.via_under_body")
def test_board_identity_must_match_the_captured_snapshot() -> None:
    board = snapshot()

    with pytest.raises(ValueError, match="board hash must match"):
        pcb_via_under_body_candidates(board, board_sha256="f" * 64, snapshot_sha256="e" * 64)


@pytest.mark.design_lint_rule(rule_id="pcb.via_under_body")
def test_project_mode_controls_the_candidate_through_the_shared_evaluator() -> None:
    board = snapshot()
    (candidate,) = pcb_via_under_body_candidates(
        board, board_sha256=board.board_sha256, snapshot_sha256="e" * 64
    )
    observed = NetlistContract(components={}, nets={})
    project = coach(observed)

    default_report = evaluate(
        "synthetic-via-under-body",
        project,
        DesignLintPolicy(),
        pcb_via_under_body_candidates=(candidate,),
    )
    review_report = evaluate(
        "synthetic-via-under-body",
        project,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id="pcb.via_under_body",
                    mode="review",
                    reason="Synthetic project opts into package-body review",
                ),
            )
        ),
        pcb_via_under_body_candidates=(candidate,),
    )

    default_finding = next(
        finding for finding in default_report.findings if finding.rule_id == "pcb.via_under_body"
    )
    review_finding = next(
        finding for finding in review_report.findings if finding.rule_id == "pcb.via_under_body"
    )
    assert default_report.status == "PASS"
    assert default_finding.mode == "off"
    assert default_finding.disposition == "RULE_OFF"
    assert review_report.status == "REVIEW"
    assert review_finding.mode == "review"
    assert review_finding.disposition == "OPEN"


def test_configuration_rejects_ambiguous_reference_scope() -> None:
    with pytest.raises(ValueError, match="both included and excluded"):
        PcbViaUnderBodyConfig(include_references=("U1",), exclude_references=("u1",))
