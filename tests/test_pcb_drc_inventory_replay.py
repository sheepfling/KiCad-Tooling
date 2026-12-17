"""Retained DRC reports must match the complete authored inventory."""

import pytest

from kicad_tooling.hwrepo.pcb_drc_coverage_policy import (
    pair_coverage_inventory_matches,
    signal_path_inventory_matches,
)
from kicad_tooling.hwrepo.pcb_drc_rule_coverage import compare_native_rules
from tests.design_lint_fixtures.pcb_signal_path import incomplete_signal_report, path_map
from tests.test_pcb_drc_coverage import incomplete_report, pair_map, rules_text

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]


def test_pair_inventory_rejects_missing_or_changed_constraints() -> None:
    spec = pair_map()
    report = incomplete_report()
    (entry,) = compare_native_rules(spec, rules_text(), frozenset())
    report = report.model_copy(update={"entries": (entry,)})
    assert pair_coverage_inventory_matches(spec, report)
    altered = entry.model_copy(update={"constraints": entry.constraints[:-1]})
    assert not pair_coverage_inventory_matches(
        spec, report.model_copy(update={"entries": (altered,)})
    )
    assert not pair_coverage_inventory_matches(spec, report.model_copy(update={"entries": ()}))


def test_signal_inventory_rejects_missing_paths_and_changed_bounds() -> None:
    spec = path_map()
    report = incomplete_signal_report(spec)
    assert signal_path_inventory_matches(spec, report)
    entry = report.entries[0]
    changed = entry.constraints[0].model_copy(update={"expected_max_nm": 1})
    altered = entry.model_copy(update={"constraints": (changed, *entry.constraints[1:])})
    assert not signal_path_inventory_matches(
        spec, report.model_copy(update={"entries": (altered, *report.entries[1:])})
    )
    assert not signal_path_inventory_matches(
        spec, report.model_copy(update={"entries": report.entries[:-1]})
    )
