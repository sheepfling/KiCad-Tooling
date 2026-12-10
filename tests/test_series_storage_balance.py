"""Configurable review heuristic for high-capacitance series-cell motifs."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_power_series_storage import (
    RULE_ID,
    series_capacitor_balance_candidates,
)
from kicad_tooling.hwrepo.models import DesignLintIgnore, DesignLintPolicy, DesignLintRuleOverride
from tests.design_lint_fixtures.power import coach
from tests.design_lint_fixtures.series_storage_balance import series_capacitor_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def _report(netlist, *, mode: str = "review", ignored_fingerprint: str | None = None):
    ignores = (
        ()
        if ignored_fingerprint is None
        else (
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=ignored_fingerprint,
                reason="Synthetic active balancing review disposition",
            ),
        )
    )
    policy = DesignLintPolicy(
        rules=(DesignLintRuleOverride(rule_id=RULE_ID, mode=mode, reason="Synthetic test"),),
        ignores=ignores,
    )
    return evaluate("synthetic-series-storage", coach(netlist), policy)


def test_unshunted_large_capacitor_series_chain_is_reviewed_when_enabled() -> None:
    source = series_capacitor_netlist()

    (candidate,) = series_capacitor_balance_candidates(source)
    finding = next(item for item in _report(source).findings if item.rule_id == RULE_ID)

    assert candidate.subject == "C1, C2: series high-capacitance balance review"
    assert candidate.evidence["series_cells"] == ("C1=1000000000000pF", "C2=1000000000000pF")
    assert candidate.evidence["series_nets"] == ("PACK_NEG", "MID", "PACK_POS")
    assert candidate.evidence["cells_without_visible_shunts"] == ("C1", "C2")
    assert finding.mode == "review"
    assert finding.disposition == "OPEN"
    assert "active or module-integrated method" in finding.message
    assert "do not identify EDLC technology" in finding.message


def test_visible_direct_shunts_on_each_cell_are_a_quiet_control() -> None:
    assert not series_capacitor_balance_candidates(
        series_capacitor_netlist(shunted_cells=("C1", "C2"))
    )


def test_threshold_is_inclusive_at_one_hundred_millifarads() -> None:
    (candidate,) = series_capacitor_balance_candidates(
        series_capacitor_netlist(values=("100mF", "100mF"))
    )

    assert candidate.evidence["series_cells"] == ("C1=100000000000pF", "C2=100000000000pF")


def test_dnp_resistor_does_not_count_as_a_visible_cell_shunt() -> None:
    (candidate,) = series_capacitor_balance_candidates(
        series_capacitor_netlist(shunted_cells=("C1", "C2"), dnp=("R1",))
    )

    assert candidate.evidence["cells_without_visible_shunts"] == ("C1",)


def test_partial_shunt_reports_only_cell_without_visible_resistor() -> None:
    (candidate,) = series_capacitor_balance_candidates(
        series_capacitor_netlist(shunted_cells=("C1",))
    )

    assert candidate.evidence["cells_without_visible_shunts"] == ("C2",)
    assert candidate.evidence["visible_shunts_by_cell"] == ("C1=R1", "C2=<none>")


def test_rule_is_off_by_default_and_exact_ignore_can_record_active_strategy() -> None:
    source = series_capacitor_netlist()
    default_report = evaluate(
        "synthetic-series-storage",
        coach(source),
        DesignLintPolicy(),
    )
    open_finding = next(item for item in _report(source).findings if item.rule_id == RULE_ID)
    ignored = _report(source, ignored_fingerprint=open_finding.fingerprint)

    default_finding = next(item for item in default_report.findings if item.rule_id == RULE_ID)
    ignored_finding = next(item for item in ignored.findings if item.rule_id == RULE_ID)
    assert default_finding.mode == "off"
    assert default_finding.disposition == "RULE_OFF"
    assert ignored_finding.disposition == "IGNORED"


def test_block_policy_promotes_enabled_candidate() -> None:
    finding = next(
        item
        for item in _report(series_capacitor_netlist(), mode="block").findings
        if item.rule_id == RULE_ID
    )

    assert finding.mode == "block"
    assert finding.disposition == "OPEN"


@pytest.mark.parametrize(
    "source",
    (
        pytest.param(series_capacitor_netlist(values=("1000uF", "1F")), id="below-threshold"),
        pytest.param(series_capacitor_netlist(parallel=True), id="parallel-caps"),
        pytest.param(series_capacitor_netlist(branch=True), id="branched-caps"),
        pytest.param(series_capacitor_netlist(cycle=True), id="cyclic-caps"),
        pytest.param(series_capacitor_netlist(open_pin="C2.1"), id="open-terminal"),
        pytest.param(series_capacitor_netlist(incomplete_cell="C2"), id="incomplete-inventory"),
        pytest.param(series_capacitor_netlist(dnp=("C2",)), id="dnp-cell"),
        pytest.param(
            series_capacitor_netlist(alternate_symbol="Custom:OpaquePart"),
            id="unrecognized-symbol",
        ),
    ),
)
def test_unsupported_or_nonseries_cases_stay_quiet(source) -> None:
    assert not series_capacitor_balance_candidates(source)


def test_candidate_order_does_not_depend_on_native_mapping_order() -> None:
    source = series_capacitor_netlist()
    reordered = source.model_copy(
        update={
            "components": dict(reversed(tuple(source.components.items()))),
            "component_symbols": dict(reversed(tuple(source.component_symbols.items()))),
            "component_pin_numbers": dict(reversed(tuple(source.component_pin_numbers.items()))),
            "nets": dict(reversed(tuple(source.nets.items()))),
        }
    )

    left = series_capacitor_balance_candidates(source)
    right = series_capacitor_balance_candidates(reordered)
    assert left == right
