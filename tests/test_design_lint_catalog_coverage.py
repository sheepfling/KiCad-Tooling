"""Check catalog coverage and documentation against the active rules."""

import ast
import re
from pathlib import Path

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate, rule_catalog, text_report
from kicad_tooling.hwrepo.design_lint_rule_models import (
    DesignLintRuleCatalog,
    DesignLintRuleMetadata,
)
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintReport
from tests.design_lint_fixtures import coach, observed

pytestmark = [pytest.mark.design_lint, pytest.mark.catalog_lint]


def test_backlog_baseline_ids_match_the_active_catalog() -> None:
    backlog = (Path(__file__).parents[1] / "docs/DESIGN_LINT_BACKLOG.md").read_text(
        encoding="utf-8"
    )
    count_match = re.search(r"The following (\d+) rules are implemented", backlog)
    if count_match is None:
        pytest.fail("Backlog must state the active rule count")
    expected_count = int(count_match.group(1))
    baseline = backlog[count_match.end() :].split("Their actual recognition limits", 1)[0]
    documented_ids = re.findall(r"^- `([^`]+)`$", baseline, flags=re.MULTILINE)
    active_ids = [item.rule_id for item in rule_catalog().rules if item.status == "active"]

    assert expected_count == len(active_ids)
    assert len(documented_ids) == expected_count
    assert sorted(documented_ids) == sorted(active_ids)


def test_documented_catalog_counts_match_the_active_catalog() -> None:
    repository = Path(__file__).parents[1]
    active_rules = tuple(item for item in rule_catalog().rules if item.status == "active")
    active_count = len(active_rules)
    count_pattern = re.compile(r"catalog\s+currently\s+contains\s+(\d+)\s+active\s+rules")

    for relative_path in ("docs/DESIGN_LINT.md", "docs/DESIGN_LINT_BACKLOG.md"):
        content = (repository / relative_path).read_text(encoding="utf-8")
        matches = count_pattern.findall(content)
        assert matches == [str(active_count)], relative_path

    cohort_trials = (repository / "docs/DESIGN_LINT_COHORT_TRIALS.md").read_text(encoding="utf-8")
    mode_counts = {
        mode: sum(item.default_mode == mode for item in active_rules)
        for mode in ("review", "off", "block")
    }
    assert f"contains {active_count} active rules" in cohort_trials
    assert (
        f"Of the {active_count} active rules, {mode_counts['review']} default to `review`, "
        f"{mode_counts['off']} to `off`, and\n"
        f"`pcb.required_fitted_reference` to `block`."
    ) in cohort_trials


def test_active_catalog_entries_require_fault_and_control_coverage() -> None:
    entry = rule_catalog().rules[0].model_dump(mode="python")
    entry["fault_fixtures"] = ()
    with pytest.raises(ValidationError):
        DesignLintRuleMetadata.model_validate(entry)

    catalog = rule_catalog()
    with pytest.raises(ValidationError, match="rule IDs must be unique"):
        DesignLintRuleCatalog(
            schema_version=catalog.schema_version,
            sha256=catalog.sha256,
            rules=(catalog.rules[0], catalog.rules[0]),
        )


def test_required_native_fixture_switches_must_be_unique() -> None:
    entry = next(
        rule.model_dump(mode="python")
        for rule in rule_catalog().rules
        if rule.required_native_fixtures
    )
    fixture = entry["required_native_fixtures"][0]
    entry["required_native_fixtures"] = (fixture, fixture)
    with pytest.raises(ValidationError, match="required native fixtures must be unique"):
        DesignLintRuleMetadata.model_validate(entry)


def test_metamorphic_status_requires_fixture_or_reasoned_not_applicability() -> None:
    entry = rule_catalog().rules[0].model_dump(mode="python")
    entry["metamorphic_fixtures"] = ()
    entry["metamorphic_status"] = "covered"
    with pytest.raises(ValidationError, match="needs a registered fixture"):
        DesignLintRuleMetadata.model_validate(entry)

    entry["metamorphic_status"] = "not_applicable"
    with pytest.raises(ValidationError, match="needs a reason"):
        DesignLintRuleMetadata.model_validate(entry)

    entry["metamorphic_not_applicable_basis"] = (
        "This rule evaluates a fixed scalar threshold without reordered source collections."
    )
    validated = DesignLintRuleMetadata.model_validate(entry)
    assert validated.metamorphic_status == "not_applicable"


def test_hashseed_report_tests_are_linked_to_each_rule_they_assert() -> None:
    repository = Path(__file__).parents[1]
    rules = {rule.rule_id: rule for rule in rule_catalog().rules}

    for path in sorted((repository / "tests").glob("test_design_lint_determinism_*.py")):
        module = ".".join(path.relative_to(repository).with_suffix("").parts)
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in tree.body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if not node.name.startswith("test_"):
                continue
            rule_ids = {
                item.value
                for item in ast.walk(node)
                if isinstance(item, ast.Constant) and item.value in rules
            }
            reference = f"{module}.{node.name}"
            for rule_id in sorted(rule_ids):
                assert reference in rules[rule_id].metamorphic_fixtures, (
                    f"{reference} asserts {rule_id} but is not linked from its rule catalog entry"
                )


def test_metamorphic_coverage_inventory_matches_the_backlog() -> None:
    catalog = rule_catalog()
    active = [item for item in catalog.rules if item.status == "active"]
    counts = {
        status: sum(item.metamorphic_status == status for item in active)
        for status in ("covered", "not_applicable", "unreviewed")
    }
    backlog = (Path(__file__).parents[1] / "docs/DESIGN_LINT_BACKLOG.md").read_text(
        encoding="utf-8"
    )
    match = re.search(
        r"Current catalog\s+audit:\s*(\d+) covered,\s*(\d+) not applicable,\s*"
        r"(\d+) unreviewed\.",
        backlog,
    )
    if match is None:
        pytest.fail("Backlog must publish the metamorphic coverage inventory")
    assert tuple(int(value) for value in match.groups()) == (
        counts["covered"],
        counts["not_applicable"],
        counts["unreviewed"],
    )
    assert counts["unreviewed"] == 0, (
        "classify every active rule with metamorphic fixtures or a reasoned not-applicable basis"
    )


def test_reports_include_catalog_and_reject_uncatalogued_finding_ids() -> None:
    report = evaluate("synthetic-ports", coach(observed()), DesignLintPolicy())
    assert report.rule_catalog is not None
    assert report.rule_catalog.sha256 == rule_catalog().sha256
    assert f"{len(rule_catalog().rules)} active rules" in text_report(report)
    assert "Schematic geometry coverage: NOT_REQUESTED" in text_report(report)
    assert "PCB decoupling coverage: NOT_REQUESTED" in text_report(report)
    assert "PCB protection-path coverage: NOT_REQUESTED" in text_report(report)
    assert "PCB track-width coverage: NOT_REQUESTED" in text_report(report)
    assert "PCB reference-plane coverage: NOT_REQUESTED" in text_report(report)
    assert "PCB switching-loop coverage: NOT_REQUESTED" in text_report(report)
    assert "PCB differential-pair DRC rule coverage: NOT_REQUESTED" in text_report(report)
    assert "PCB keepout intent coverage: NOT_REQUESTED" in text_report(report)
    assert "I2C address-map coverage: NOT_REQUESTED" in text_report(report)
    assert "Regulator feedback coverage: NOT_REQUESTED" in text_report(report)
    assert "RC filter coverage: NOT_REQUESTED" in text_report(report)
    assert "Connector return-distribution coverage: NOT_REQUESTED" in text_report(report)

    without_return_rule = report.rule_catalog.model_copy(
        update={
            "rules": tuple(
                item for item in report.rule_catalog.rules if item.rule_id != "net.numbered_returns"
            )
        }
    )
    malformed = report.model_dump(mode="python")
    malformed["rule_catalog"] = without_return_rule.model_dump(mode="python")
    with pytest.raises(ValueError, match="absent from the active catalog"):
        DesignLintReport.model_validate(malformed)
