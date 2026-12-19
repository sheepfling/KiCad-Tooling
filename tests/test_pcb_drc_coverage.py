"""Synthetic tests for exact differential-pair native DRC rule coverage."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_pcb_differential_pair_coverage_evidence import (
    PcbDifferentialPairCoverageCandidate,
    project_pcb_differential_pair_coverage_evidence,
)
from kicad_tooling.hwrepo.design_lint_pcb_requirement_candidates import (
    pcb_requirement_coverage_candidates,
)
from kicad_tooling.hwrepo.design_lint_types import Candidate
from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintRuleOverride,
    PcbDifferentialPairRuleCoverageEntry,
    PcbDifferentialPairRuleCoverageReport,
    PcbDifferentialPairRuleMap,
    PcbDifferentialPairRuleRequirement,
    PcbDrcMaximumRequirement,
    PcbDrcMinMaxRequirement,
)
from kicad_tooling.hwrepo.pcb_drc_map_identity import drc_map_sha256
from kicad_tooling.hwrepo.pcb_drc_rule_coverage import compare_native_rules
from kicad_tooling.hwrepo.pcb_drc_source_evidence import source_inventory_sha256

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
]


FIXTURES = Path(__file__).parent / "fixtures/design_lint/differential-pair"


def pair_map() -> PcbDifferentialPairRuleMap:
    return PcbDifferentialPairRuleMap(
        basis="Synthetic reviewed pair requirement",
        requirements=(
            PcbDifferentialPairRuleRequirement(
                id="usb-data",
                basis="Synthetic interface requirement",
                positive_net="USB_D_P",
                negative_net="USB_D_N",
                pair_selector="USB_D_",
                track_width=PcbDrcMinMaxRequirement(min_nm=250_000),
                diff_pair_gap=PcbDrcMinMaxRequirement(min_nm=150_000, max_nm=500_000),
                skew=PcbDrcMaximumRequirement(max_nm=100_000),
                uncoupled_length=PcbDrcMaximumRequirement(max_nm=200_000),
                edge_clearance=PcbDrcMinMaxRequirement(min_nm=1_000_000),
            ),
        ),
    )


def test_pair_contract_preserves_case_distinct_net_names() -> None:
    data = pair_map().requirements[0].model_dump()
    pair = PcbDifferentialPairRuleRequirement.model_validate(
        {**data, "positive_net": "USB_D_A", "negative_net": "USB_D_a"}
    )
    assert pair.positive_net != pair.negative_net


def rules_text() -> str:
    return (FIXTURES / "control.kicad_dru").read_text(encoding="utf-8")


def pair_source_hashes() -> dict[str, str]:
    return {
        "kicad/controller.kicad_pro": "c" * 64,
        "kicad/controller.kicad_pcb": "d" * 64,
    }


def incomplete_report() -> PcbDifferentialPairRuleCoverageReport:
    (entry,) = compare_native_rules(pair_map(), "", frozenset())
    return PcbDifferentialPairRuleCoverageReport(
        status="INCOMPLETE",
        mode="review",
        map_sha256=drc_map_sha256(pair_map()),
        source_inventory_sha256=source_inventory_sha256(pair_source_hashes()),
        project_path="kicad/controller.kicad_pro",
        project_sha256="c" * 64,
        rules_path="kicad/controller.kicad_dru",
        board_path="kicad/controller.kicad_pcb",
        board_sha256="d" * 64,
        native_summary_path="build/native/summary.json",
        native_summary_sha256="e" * 64,
        native_drc_path="build/native/drc.json",
        native_drc_sha256="f" * 64,
        kicad_version="10.0.5",
        image="ghcr.io/kicad/kicad:10.0.5@sha256:" + "a" * 64,
        entries=(entry,),
    )


def test_no_rules_skew_fixture_is_identical_and_has_no_native_rule_file() -> None:
    assert (FIXTURES / "no-rules-skew.kicad_pcb").read_bytes() == (
        FIXTURES / "fault-skew.kicad_pcb"
    ).read_bytes()
    assert not (FIXTURES / "no-rules-skew.kicad_dru").exists()


def test_exact_native_rules_cover_authored_pair_constraints() -> None:
    (entry,) = compare_native_rules(pair_map(), rules_text(), frozenset())
    assert entry.status == "COMPLETE"
    assert [item.status for item in entry.constraints] == [
        "COVERED",
        "COVERED",
        "COVERED",
        "COVERED",
        "COVERED",
    ]
    assert entry.constraints[0].observed_min_nm == 250_000
    assert entry.constraints[1].observed_max_nm == 500_000
    edge = next(item for item in entry.constraints if item.constraint == "edge_clearance")
    assert edge.observed_min_nm == 1_000_000


def test_rule_and_requirement_order_preserve_coverage_but_bound_mutation_is_detected() -> None:
    usb_pair_map = pair_map()
    serial_requirement = PcbDifferentialPairRuleRequirement(
        id="serial-data",
        basis="Synthetic serial pair requirement",
        positive_net="SERIAL+",
        negative_net="SERIAL-",
        pair_selector="SERIAL",
        track_width=PcbDrcMinMaxRequirement(min_nm=250_000),
    )
    requirements = usb_pair_map.model_copy(
        update={"requirements": (*usb_pair_map.requirements, serial_requirement)}
    )
    reordered_requirements = requirements.model_copy(
        update={"requirements": tuple(reversed(requirements.requirements))}
    )
    native_source = rules_text()
    chunks = re.split(r"(?m)(?=^\(rule )", native_source.strip())
    assert len(chunks) > 2
    reordered_native_source = chunks[0] + "\n" + "\n".join(reversed(chunks[1:])) + "\n"

    source_coverage = compare_native_rules(requirements, native_source, frozenset())
    native_reordered_coverage = compare_native_rules(
        requirements, reordered_native_source, frozenset()
    )
    map_reordered_coverage = compare_native_rules(
        reordered_requirements, native_source, frozenset()
    )

    def by_id(entries: tuple[PcbDifferentialPairRuleCoverageEntry, ...]) -> dict[str, str]:
        return {item.id: item.model_dump_json() for item in entries}

    assert source_coverage == native_reordered_coverage
    assert by_id(source_coverage) == by_id(map_reordered_coverage)
    assert [item.id for item in map_reordered_coverage] == [
        item.id for item in reversed(source_coverage)
    ]
    assert hashlib.sha256(native_source.encode("utf-8")).hexdigest() != (
        hashlib.sha256(reordered_native_source.encode("utf-8")).hexdigest()
    )
    assert hashlib.sha256(requirements.model_dump_json().encode("utf-8")).hexdigest() != (
        hashlib.sha256(reordered_requirements.model_dump_json().encode("utf-8")).hexdigest()
    )

    changed_bound_source = native_source.replace("(min 0.25mm)", "(min 0.2mm)", 1)
    changed_coverage = compare_native_rules(requirements, changed_bound_source, frozenset())
    changed_usb_width = next(
        item for item in changed_coverage[0].constraints if item.constraint == "track_width"
    )
    assert changed_usb_width.status == "MISMATCH"


def test_missing_rules_are_a_coverage_gap() -> None:
    (entry,) = compare_native_rules(pair_map(), "", frozenset())
    assert entry.status == "INCOMPLETE"
    assert {item.status for item in entry.constraints} == {"MISSING"}


def test_wrong_bound_is_a_mismatch() -> None:
    altered = rules_text().replace("(max 0.5mm)", "(max 0.45mm)")
    (entry,) = compare_native_rules(pair_map(), altered, frozenset())
    gap = next(item for item in entry.constraints if item.constraint == "diff_pair_gap")
    assert gap.status == "MISMATCH"
    assert gap.observed_max_nm == 450_000


def test_edge_clearance_bound_is_project_authored_and_exact() -> None:
    altered = rules_text().replace("(constraint edge_clearance (min 1.0mm))", "")
    (missing,) = compare_native_rules(pair_map(), altered, frozenset())
    assert (
        next(item for item in missing.constraints if item.constraint == "edge_clearance").status
        == "MISSING"
    )

    changed = rules_text().replace("(min 1.0mm)", "(min 0.8mm)")
    (mismatched,) = compare_native_rules(pair_map(), changed, frozenset())
    edge = next(item for item in mismatched.constraints if item.constraint == "edge_clearance")
    assert edge.status == "MISMATCH"
    assert edge.observed_min_nm == 800_000


def test_edge_clearance_requires_a_minimum_only() -> None:
    with pytest.raises(ValueError, match="only an authored minimum"):
        PcbDifferentialPairRuleRequirement(
            id="usb-data",
            basis="Synthetic interface requirement",
            positive_net="USB_D_P",
            negative_net="USB_D_N",
            pair_selector="USB_D_",
            edge_clearance=PcbDrcMinMaxRequirement(min_nm=1_000_000, max_nm=2_000_000),
        )


def test_duplicate_matching_rules_are_ambiguous() -> None:
    duplicate = """
(rule "duplicate-gap"
  (condition "A.inDiffPair('USB_D_')")
  (constraint diff_pair_gap (min 0.15mm) (max 0.5mm)))
"""
    (entry,) = compare_native_rules(pair_map(), rules_text() + duplicate, frozenset())
    gap = next(item for item in entry.constraints if item.constraint == "diff_pair_gap")
    assert gap.status == "AMBIGUOUS"
    assert set(gap.rule_names) == {"synthetic-dp-gap", "duplicate-gap"}


def test_native_ignored_severity_is_not_credited_as_coverage() -> None:
    (entry,) = compare_native_rules(pair_map(), rules_text(), frozenset({"skew_out_of_range"}))
    skew = next(item for item in entry.constraints if item.constraint == "skew")
    assert skew.status == "IGNORED"


def test_explicit_custom_rule_ignore_severity_is_not_credited_as_coverage() -> None:
    ignored_skew_rule = rules_text().replace(
        '(rule "synthetic-dp-skew"',
        '(rule "synthetic-dp-skew"\n  (severity ignore)',
        1,
    )
    (entry,) = compare_native_rules(pair_map(), ignored_skew_rule, frozenset())
    skew = next(item for item in entry.constraints if item.constraint == "skew")
    assert entry.status == "INCOMPLETE"
    assert skew.status == "IGNORED"
    assert "custom-rule severity is 'ignore'" in (skew.issue or "")


def test_unrecognized_custom_rule_severity_remains_unsupported() -> None:
    unsupported_skew_rule = rules_text().replace(
        '(rule "synthetic-dp-skew"',
        '(rule "synthetic-dp-skew"\n  (severity silent)',
        1,
    )
    (entry,) = compare_native_rules(pair_map(), unsupported_skew_rule, frozenset())
    skew = next(item for item in entry.constraints if item.constraint == "skew")
    assert entry.status == "INCOMPLETE"
    assert skew.status == "UNSUPPORTED"
    assert "expected error, warning, ignore, or exclusion" in (skew.issue or "")


def test_unsupported_rule_units_remain_visible() -> None:
    altered = rules_text().replace("(max 0.5mm)", "(max 0.5inch)")
    (entry,) = compare_native_rules(pair_map(), altered, frozenset())
    gap = next(item for item in entry.constraints if item.constraint == "diff_pair_gap")
    assert gap.status == "UNSUPPORTED"
    assert "use mm or mil" in (gap.issue or "")


def test_rule_for_another_pair_does_not_cover_requirement() -> None:
    altered = rules_text().replace("USB_D_", "USB_A_")
    (entry,) = compare_native_rules(pair_map(), altered, frozenset())
    assert {item.status for item in entry.constraints} == {"MISSING"}


def test_unsupported_net_suffix_pattern_is_not_claimed_as_covered() -> None:
    requirement = (
        pair_map()
        .requirements[0]
        .model_copy(
            update={
                "positive_net": "USB_DP",
                "negative_net": "USB_DN",
                "pair_selector": "USB_D",
            }
        )
    )
    requirements = pair_map().model_copy(update={"requirements": (requirement,)})
    (entry,) = compare_native_rules(requirements, rules_text(), frozenset())
    assert entry.status == "INCOMPLETE"
    assert any("suffix pattern" in issue for issue in entry.issues)


def test_plus_minus_pair_names_and_mil_bounds_are_supported() -> None:
    requirements = PcbDifferentialPairRuleMap(
        basis="Synthetic serial pair requirement",
        requirements=(
            PcbDifferentialPairRuleRequirement(
                id="serial-pair",
                basis="Synthetic serial interface requirement",
                positive_net="SERIAL+",
                negative_net="SERIAL-",
                pair_selector="SERIAL",
                track_width=PcbDrcMinMaxRequirement(min_nm=254_000),
            ),
        ),
    )
    native_rules = (
        '(version 1)\n(rule "serial-width" '
        "(condition \"A.inDiffPair('SERIAL')\") "
        "(constraint track_width (min 10mil)))"
    )
    (entry,) = compare_native_rules(requirements, native_rules, frozenset())
    assert entry.status == "COMPLETE"
    assert entry.constraints[0].observed_min_nm == 254_000


def test_incomplete_coverage_emits_a_configurable_review_finding() -> None:
    from kicad_tooling.hwrepo.design_lint import evaluate
    from kicad_tooling.hwrepo.design_lint_candidate_aggregation import fingerprint
    from tests.design_lint_fixtures import coach, observed

    coverage = incomplete_report()
    (candidate,) = pcb_requirement_coverage_candidates(pcb_differential_pair_coverage=coverage)
    assert isinstance(candidate, PcbDifferentialPairCoverageCandidate)
    assert candidate.source_evidence.report == coverage
    assert candidate.source_evidence.entry == coverage.entries[0]
    assert (
        candidate.evidence
        == project_pcb_differential_pair_coverage_evidence(candidate.source_evidence).evidence
    )
    public_candidate = Candidate(
        rule_id=candidate.rule_id,
        subject=candidate.subject,
        message=candidate.message,
        evidence=candidate.evidence,
    )
    assert fingerprint(candidate) == fingerprint(public_candidate)

    source_coach = coach(observed(), project_id="synthetic-pair").model_copy(
        update={"source_hashes": pair_source_hashes()}
    )

    report = evaluate(
        "synthetic-pair",
        source_coach,
        DesignLintPolicy(pcb_differential_pair_rule_map=pair_map()),
        pcb_differential_pair_coverage=coverage,
    )
    finding = next(
        item for item in report.findings if item.rule_id == "pcb.differential_pair_rule_coverage"
    )
    assert report.status == "REVIEW"
    assert finding.disposition == "OPEN"

    blocked = evaluate(
        "synthetic-pair",
        source_coach,
        DesignLintPolicy(
            pcb_differential_pair_rule_map=pair_map(),
            rules=(
                DesignLintRuleOverride(
                    rule_id="pcb.differential_pair_rule_coverage",
                    mode="block",
                    reason="Synthetic test policy",
                ),
            ),
        ),
        pcb_differential_pair_coverage=coverage,
    )
    assert blocked.status == "FAIL"

    disabled = evaluate(
        "synthetic-pair",
        source_coach,
        DesignLintPolicy(
            pcb_differential_pair_rule_map=pair_map(),
            rules=(
                DesignLintRuleOverride(
                    rule_id="pcb.differential_pair_rule_coverage",
                    mode="off",
                    reason="Synthetic test policy",
                ),
            ),
        ),
        pcb_differential_pair_coverage=coverage,
    )
    assert disabled.status == report.status
    assert disabled.pcb_differential_pair_rules.status == "DISABLED"
    assert not any(
        item.rule_id == "pcb.differential_pair_rule_coverage" for item in disabled.findings
    )

    ignored = evaluate(
        "synthetic-pair",
        source_coach,
        DesignLintPolicy(
            pcb_differential_pair_rule_map=pair_map(),
            ignores=(
                DesignLintIgnore(
                    rule_id=finding.rule_id,
                    fingerprint=finding.fingerprint,
                    reason="Synthetic review accepts this exact coverage gap",
                ),
            ),
        ),
        pcb_differential_pair_coverage=incomplete_report(),
    )
    ignored_finding = next(
        item for item in ignored.findings if item.rule_id == "pcb.differential_pair_rule_coverage"
    )
    assert ignored.status == report.status
    assert ignored_finding.disposition == "IGNORED"


@pytest.mark.parametrize(
    "state", ["different-map", "different-map-complete", "not-requested", "disabled"]
)
def test_configured_pair_map_rejects_unbound_coverage(state: str) -> None:
    from kicad_tooling.hwrepo.design_lint import evaluate
    from tests.design_lint_fixtures import coach, observed

    if state == "different-map-complete":
        coverage = PcbDifferentialPairRuleCoverageReport.model_validate_json(
            incomplete_report()
            .model_copy(
                update={
                    "status": "COMPLETE",
                    "map_sha256": "0" * 64,
                    "entries": compare_native_rules(pair_map(), rules_text(), frozenset()),
                }
            )
            .model_dump_json()
        )
    elif state == "different-map":
        coverage = incomplete_report().model_copy(update={"map_sha256": "0" * 64})
    elif state == "not-requested":
        coverage = PcbDifferentialPairRuleCoverageReport()
    else:
        coverage = PcbDifferentialPairRuleCoverageReport(status="DISABLED", mode="off")

    report = evaluate(
        "synthetic-pair",
        coach(observed()),
        DesignLintPolicy(pcb_differential_pair_rule_map=pair_map()),
        pcb_differential_pair_coverage=coverage,
    )

    assert report.status == "BLOCKED"
    assert report.pcb_differential_pair_rules.status == "BLOCKED"
    assert "current project-authored map" in (report.pcb_differential_pair_rules.issue or "")
    assert not any(
        item.rule_id == "pcb.differential_pair_rule_coverage" for item in report.findings
    )


def test_pair_coverage_without_current_map_cannot_authorize_findings() -> None:
    from kicad_tooling.hwrepo.design_lint import evaluate
    from tests.design_lint_fixtures import coach, observed

    report = evaluate(
        "synthetic-pair",
        coach(observed()),
        DesignLintPolicy(),
        pcb_differential_pair_coverage=incomplete_report(),
    )
    assert report.status == "BLOCKED"
    assert report.pcb_differential_pair_rules.status == "BLOCKED"
    assert "no current project-authored map" in (report.pcb_differential_pair_rules.issue or "")
    assert not any(
        item.rule_id == "pcb.differential_pair_rule_coverage" for item in report.findings
    )


def test_duplicate_rule_identity_with_unrecognized_constraint_is_ambiguous() -> None:
    duplicate = '(rule "SYNTHETIC-DP-GAP" (constraint hole_size (min 0.2mm)))'
    (entry,) = compare_native_rules(pair_map(), rules_text() + duplicate, frozenset())
    gap = next(item for item in entry.constraints if item.constraint == "diff_pair_gap")
    assert gap.status == "AMBIGUOUS"
    assert entry.status == "INCOMPLETE"
