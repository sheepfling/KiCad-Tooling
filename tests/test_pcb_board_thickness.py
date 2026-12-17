"""Nominal board thickness range and source-bound evidence regressions."""

from dataclasses import replace
from pathlib import Path

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore, DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import NetlistContract, ProjectKind
from kicad_tooling.hwrepo.pcb_board_thickness_models import (
    PcbBoardThicknessMap,
    PcbBoardThicknessTolerance,
)
from kicad_tooling.hwrepo.pcb_board_thickness_review import RULE_ID, board_thickness_candidates
from kicad_tooling.hwrepo.pcb_drc_board_settings import configured_board_thickness_nm
from tests.design_lint_fixtures import coach
from tests.pcb_board_settings_support import synthetic_pcb_board_settings_project

FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-board-thickness"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def _policy() -> DesignLintPolicy:
    return DesignLintPolicy(
        pcb_board_thickness_map=PcbBoardThicknessMap(
            basis="Synthetic enclosure fit",
            minimum_thickness_nm=1_500_000,
            maximum_thickness_nm=1_700_000,
        )
    )


def _case(tmp_path: Path, name: str = "thin", version: str = "10.0.5"):
    return synthetic_pcb_board_settings_project(
        tmp_path, (FIXTURES / f"{name}.kicad_pcb").read_text(encoding="utf-8"), version=version
    )


@pytest.mark.parametrize(("name", "found"), [("thin", True), ("boundary", False), ("thick", True)])
def test_thickness_range_and_source_binding(tmp_path: Path, name: str, found: bool) -> None:
    root, _, board, config, hashes = _case(tmp_path, name)
    candidates = board_thickness_candidates(root, config, _policy(), hashes)
    assert bool(candidates) is found
    if found:
        candidate = candidates[0]
        assert candidate.evidence["source_sha256"] == (digest(board),)
        with pytest.raises(ValueError, match="source-bound projection"):
            replace(candidate, evidence={})
        with pytest.raises(ValueError, match="out-of-range"):
            replace(
                candidate.source_evidence,
                requirement=PcbBoardThicknessMap(
                    basis="Synthetic", minimum_thickness_nm=1, maximum_thickness_nm=3_000_000
                ),
            )


def test_missing_and_stale_board_are_rejected(tmp_path: Path) -> None:
    root, _, board, config, hashes = _case(tmp_path, "absent")
    with pytest.raises(ValueError, match="explicit saved thickness"):
        board_thickness_candidates(root, config, _policy(), hashes)
    board.write_text("changed", encoding="utf-8")
    with pytest.raises(ValueError, match="differ from source-bound"):
        board_thickness_candidates(root, config, _policy(), hashes)


def test_unreviewed_version_and_missing_policy_are_unassessed(tmp_path: Path) -> None:
    root, _, _, config, hashes = _case(tmp_path, version="10.0.6")
    with pytest.raises(ValueError, match="do not support KiCad"):
        board_thickness_candidates(root, config, _policy(), hashes)
    assert board_thickness_candidates(root, config, DesignLintPolicy(), hashes) == ()


def test_non_pcb_is_out_of_scope(tmp_path: Path) -> None:
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(
        tmp_path, "{}", kind=ProjectKind.SCHEMATIC
    )
    assert board_thickness_candidates(root, config, _policy(), hashes) == ()


@pytest.mark.parametrize(
    "value", ["0", "-1", "0.0000001", "nan", "1 2", "", "1.6 (unexpected 2)", '"1.6"']
)
def test_invalid_saved_thickness_is_rejected(value: str) -> None:
    with pytest.raises(ValueError):
        configured_board_thickness_nm(f"(kicad_pcb (general (thickness {value})))")


def test_invalid_authored_range_is_rejected() -> None:
    with pytest.raises(ValidationError):
        PcbBoardThicknessMap(basis="Synthetic", minimum_thickness_nm=2, maximum_thickness_nm=1)


@pytest.mark.parametrize(
    ("minus", "plus", "found"),
    [(100_000, 100_000, False), (100_001, 0, True), (0, 100_001, True)],
)
def test_finished_thickness_interval(tmp_path: Path, minus: int, plus: int, found: bool) -> None:
    root, _, _, config, hashes = _case(tmp_path, "boundary")
    policy = DesignLintPolicy(
        pcb_board_thickness_map=PcbBoardThicknessMap(
            basis="Synthetic fit",
            minimum_thickness_nm=1_500_000,
            maximum_thickness_nm=1_700_000,
            fabrication_tolerance=PcbBoardThicknessTolerance(
                minus_nm=minus, plus_nm=plus, basis="Synthetic fabrication tolerance"
            ),
        )
    )
    candidates = board_thickness_candidates(root, config, policy, hashes)
    assert bool(candidates) is found
    if found:
        assert candidates[0].evidence["finished_thickness_minimum_nm"] == (str(1_600_000 - minus),)
        assert candidates[0].evidence["finished_thickness_maximum_nm"] == (str(1_600_000 + plus),)


def test_negative_fabrication_tolerance_is_rejected() -> None:
    with pytest.raises(ValidationError):
        PcbBoardThicknessTolerance(minus_nm=-1, plus_nm=0, basis="Synthetic")


def test_impossible_fabrication_interval_is_rejected() -> None:
    with pytest.raises(ValidationError, match="exceeds"):
        PcbBoardThicknessMap(
            basis="Synthetic",
            minimum_thickness_nm=1_500_000,
            maximum_thickness_nm=1_700_000,
            fabrication_tolerance=PcbBoardThicknessTolerance(
                minus_nm=100_001, plus_nm=100_000, basis="Synthetic"
            ),
        )


@pytest.mark.parametrize("mode", ["review", "block", "off", "ignore"])
def test_project_policy_controls_disposition(tmp_path: Path, mode: str) -> None:
    root, _, _, config, hashes = _case(tmp_path)
    policy = _policy()
    (candidate,) = board_thickness_candidates(root, config, policy, hashes)
    netlist = coach(NetlistContract(components={}, nets={}))
    baseline = evaluate("synthetic", netlist, policy, pcb_native_drc_candidates=(candidate,))
    finding = next(item for item in baseline.findings if item.rule_id == RULE_ID)
    if mode == "ignore":
        policy = DesignLintPolicy(
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID, fingerprint=finding.fingerprint, reason="Synthetic exception"
                ),
            )
        )
    else:
        policy = DesignLintPolicy(
            rules=(DesignLintRuleOverride(rule_id=RULE_ID, mode=mode, reason="Synthetic policy"),)
        )
    report = evaluate("synthetic", netlist, policy, pcb_native_drc_candidates=(candidate,))
    finding = next(item for item in report.findings if item.rule_id == RULE_ID)
    assert finding.disposition == {"off": "RULE_OFF", "ignore": "IGNORED"}.get(mode, "OPEN")
    if mode != "ignore":
        assert finding.mode == mode


def test_unrelated_board_fields_preserve_thickness_semantics(tmp_path: Path) -> None:
    root, _, board, config, hashes = _case(tmp_path)
    (before,) = board_thickness_candidates(root, config, _policy(), hashes)
    board.write_text(board.read_text().replace('(paper "A4")', '(paper "A3")'))
    (after,) = board_thickness_candidates(
        root,
        config,
        _policy(),
        {**hashes, next(k for k in hashes if k.endswith(".kicad_pcb")): digest(board)},
    )
    assert before.message == after.message
    assert before.evidence["configured_thickness_nm"] == after.evidence["configured_thickness_nm"]
