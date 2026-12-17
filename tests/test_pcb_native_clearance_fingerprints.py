"""Stable review identity retains source changes while excluding run receipts."""

import pytest

from kicad_tooling.hwrepo.design_lint_fingerprint import design_lint_fingerprint

RULES = (
    "pcb.creepage_rule_underconfigured",
    "pcb.mechanical_edge_clearance_rule_coverage",
    "pcb.silkscreen_clearance_minimum_underconfigured",
    "pcb.physical_clearance_rule_underconfigured",
    "pcb.physical_hole_clearance_rule_underconfigured",
)

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


@pytest.mark.parametrize(
    "rule_id",
    tuple(pytest.param(rule, marks=pytest.mark.design_lint_rule(rule_id=rule)) for rule in RULES),
)
def test_equivalent_native_runs_keep_exact_ignore_identity(rule_id: str) -> None:
    evidence = {
        "board_sha256": ("board-a",),
        "rules_sha256": ("rules-a",),
        "native_summary_sha256": ("run-a",),
        "native_drc_sha256": ("drc-a",),
        "native_summary_path": ("build/run-a/summary.json",),
        "native_drc_path": ("build/run-a/drc.json",),
    }
    original = design_lint_fingerprint(rule_id, "reviewed", evidence)
    rerun = {**evidence, "native_summary_sha256": ("run-b",), "native_drc_sha256": ("drc-b",)}
    assert design_lint_fingerprint(rule_id, "reviewed", rerun) == original
    assert (
        design_lint_fingerprint(rule_id, "reviewed", {**rerun, "rules_sha256": ("rules-b",)})
        != original
    )
    assert (
        design_lint_fingerprint(rule_id, "reviewed", {**rerun, "board_sha256": ("board-b",)})
        != original
    )
