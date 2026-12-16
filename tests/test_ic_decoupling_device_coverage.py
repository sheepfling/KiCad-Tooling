"""Opt-in inventory review for ICs missing from a decoupling map."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.ic_decoupling_models import IcDecouplingDeviceExclusion, IcDecouplingMap
from kicad_tooling.hwrepo.models import ComponentContract, DesignLintPolicy
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.ic_decoupling import ic_decoupling_map, ic_decoupling_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]
RULE = "power.ic_decoupling_pin_unreviewed"


@pytest.mark.design_lint_rule(rule_id=RULE)
def test_device_exclusion_requires_value_or_part_id() -> None:
    with pytest.raises(ValidationError, match="expected value or exact part ID"):
        IcDecouplingDeviceExclusion(
            reference="U2",
            expected_symbol="Synthetic:Other",
            expected_footprint="Synthetic:QFN",
            basis="Synthetic review",
        )


@pytest.mark.design_lint_rule(rule_id=RULE)
@pytest.mark.parametrize(
    "review_all,excluded,expected",
    ((False, False, False), (True, False, True), (True, True, False)),
)
def test_unmapped_ic_inventory(review_all: bool, excluded: bool, expected: bool) -> None:
    observed = ic_decoupling_netlist(("100nF",))
    observed = observed.model_copy(
        update={
            "components": {
                **observed.components,
                "U2": ComponentContract(value="Synthetic other IC", footprint="Synthetic:QFN"),
            },
            "component_symbols": {**observed.component_symbols, "U2": "Synthetic:Other"},
        }
    )
    exclusion = IcDecouplingDeviceExclusion(
        reference="U2",
        expected_symbol="Synthetic:Other",
        expected_footprint="Synthetic:QFN",
        expected_value="Synthetic other IC",
        basis="Synthetic reviewed internal decoupling",
    )
    mapping = ic_decoupling_map().model_copy(
        update={
            "review_all_ics": review_all,
            "excluded_ics": (exclusion,) if excluded else (),
        }
    )
    report = evaluate("synthetic", coach(observed), DesignLintPolicy(ic_decoupling_map=mapping))
    findings = [item for item in report.findings if item.rule_id == RULE]
    assert len(findings) == int(expected)
    if findings:
        assert findings[0].evidence["ic_reference_review"] == ("U2",)


@pytest.mark.design_lint_rule(rule_id=RULE)
def test_changed_excluded_ic_reopens_review() -> None:
    observed = ic_decoupling_netlist(("100nF",))
    observed = observed.model_copy(
        update={
            "components": {
                **observed.components,
                "U2": ComponentContract(value="Other", footprint="Synthetic:0402"),
            },
            "component_symbols": {**observed.component_symbols, "U2": "Synthetic:Other"},
        }
    )
    mapping = ic_decoupling_map().model_copy(
        update={
            "review_all_ics": True,
            "excluded_ics": (
                IcDecouplingDeviceExclusion(
                    reference="U2",
                    expected_symbol="Synthetic:Other",
                    expected_footprint="Synthetic:QFN",
                    expected_value="Other",
                    basis="Synthetic reviewed exception",
                ),
            ),
        }
    )
    report = evaluate("synthetic", coach(observed), DesignLintPolicy(ic_decoupling_map=mapping))
    finding = next(item for item in report.findings if item.rule_id == RULE)
    assert "no longer matches" in finding.evidence["coverage_reason"][0]


@pytest.mark.design_lint_rule(rule_id=RULE)
def test_device_exclusions_require_explicit_scope_and_unique_references() -> None:
    exclusion = IcDecouplingDeviceExclusion(
        reference="U1",
        expected_symbol="Synthetic:Logic",
        expected_footprint="Synthetic:QFN",
        expected_value="Synthetic Logic",
        basis="Synthetic review",
    )
    for review_all in (False, True):
        with pytest.raises(ValidationError):
            IcDecouplingMap(
                requirements=ic_decoupling_map().requirements,
                review_all_ics=review_all,
                excluded_ics=(exclusion,),
            )


@pytest.mark.design_lint_rule(rule_id=RULE)
def test_same_symbol_substitution_reopens_device_exclusion() -> None:
    observed = ic_decoupling_netlist(("100nF",))
    observed = observed.model_copy(
        update={
            "components": {
                **observed.components,
                "U2": ComponentContract(
                    value="Other", footprint="Synthetic:QFN", part_id="IC-OTHER"
                ),
            },
            "component_symbols": {**observed.component_symbols, "U2": "Synthetic:Other"},
        }
    )
    exclusion = IcDecouplingDeviceExclusion(
        reference="U2",
        expected_symbol="Synthetic:Other",
        expected_footprint="Synthetic:QFN",
        expected_part_id="IC-ORIGINAL",
        basis="Synthetic review",
    )
    mapping = ic_decoupling_map().model_copy(
        update={"review_all_ics": True, "excluded_ics": (exclusion,)}
    )
    report = evaluate("synthetic", coach(observed), DesignLintPolicy(ic_decoupling_map=mapping))
    assert any(
        item.rule_id == RULE and item.evidence.get("ic_reference_review") == ("U2",)
        for item in report.findings
    )


@pytest.mark.design_lint_rule(rule_id=RULE)
@pytest.mark.parametrize("value,expected", (("Original", False), ("Substitute", True)))
def test_reviewed_device_value_reopens_exclusion(value: str, expected: bool) -> None:
    observed = ic_decoupling_netlist(("100nF",))
    observed = observed.model_copy(
        update={
            "components": {
                **observed.components,
                "U2": ComponentContract(value=value, footprint="Synthetic:QFN"),
            },
            "component_symbols": {**observed.component_symbols, "U2": "Synthetic:Other"},
        }
    )
    exclusion = IcDecouplingDeviceExclusion(
        reference="U2",
        expected_symbol="Synthetic:Other",
        expected_footprint="Synthetic:QFN",
        expected_value="Original",
        basis="Synthetic review",
    )
    mapping = ic_decoupling_map().model_copy(
        update={"review_all_ics": True, "excluded_ics": (exclusion,)}
    )
    report = evaluate("synthetic", coach(observed), DesignLintPolicy(ic_decoupling_map=mapping))
    assert (
        any(
            item.rule_id == RULE and item.evidence.get("ic_reference_review") == ("U2",)
            for item in report.findings
        )
        is expected
    )
