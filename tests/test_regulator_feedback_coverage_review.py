"""Review recognizable feedback dividers when a project has no feedback map."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint import evaluate, fingerprint
from kicad_tooling.hwrepo.design_lint_power_regulator_feedback_coverage_review import (
    regulator_feedback_map_coverage_candidates,
)
from kicad_tooling.hwrepo.design_lint_power_regulator_feedback_pattern import (
    regulator_feedback_divider_patterns,
)
from kicad_tooling.hwrepo.models import (
    ComponentContract,
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintRuleOverride,
    NetlistContract,
)
from kicad_tooling.hwrepo.regulator_feedback_models import RegulatorFeedbackCoverageReport
from tests.test_regulator_feedback import regulator_feedback_map, regulator_netlist, report

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]

RULE_ID = "power.regulator_feedback_map_coverage_missing"


def _finding(result):
    return next(item for item in result.findings if item.rule_id == RULE_ID)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unconfigured_feedback_divider_prompts_for_project_decision() -> None:
    result = report(regulator_netlist())
    finding = _finding(result)

    assert finding.subject == "U1: native feedback divider has no authored requirement"
    assert finding.mode == "review"
    assert finding.evidence["feedback_pin"] == ("U1.2",)
    assert finding.evidence["feedback_pin_function"] == ("FB",)
    assert finding.evidence["feedback_pin_electrical_type"] == ("input",)
    assert finding.evidence["output_pin"] == ("U1.1",)
    assert finding.evidence["output_pin_function"] == ("OUT",)
    assert finding.evidence["output_pin_electrical_type"] == ("output",)
    assert finding.evidence["feedback_net"] == ("FB",)
    assert finding.evidence["native_netlist_sha256"] == ("d" * 64,)
    assert "do not establish device identity" in finding.message


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_exact_feedback_map_suppresses_coverage_prompt() -> None:
    result = report(regulator_netlist(), regulator_feedback_map())

    assert result.regulator_feedback_coverage.status == "COMPLETE"
    assert not any(item.rule_id == RULE_ID for item in result.findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(
    "fault",
    (
        "wrong-feedback-function",
        "split-feedback-node",
        "dnp-lower-resistor",
        "unsupported-resistor-value",
        "unmapped-feedback-resistor",
    ),
)
def test_ambiguous_or_nonmatching_divider_shapes_stay_quiet(fault: str) -> None:
    result = report(regulator_netlist(fault=fault))

    assert not any(item.rule_id == RULE_ID for item in result.findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unmapped_fixed_output_device_without_fb_pin_is_not_inferred() -> None:
    fixed_output = NetlistContract(
        components={
            "U9": ComponentContract(value="SYNTH-FIXED-3V3", footprint="Synthetic:SOT-23-5")
        },
        nets={"3V3": ("U9.1",)},
        component_symbols={"U9": "Synthetic:FixedRegulator"},
    )

    assert regulator_feedback_divider_patterns(fixed_output) == ()
    assert not any(item.rule_id == RULE_ID for item in report(fixed_output).findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_compensation_capacitor_does_not_change_the_two_resistor_candidate() -> None:
    patterns = regulator_feedback_divider_patterns(
        regulator_netlist(with_compensation_capacitor=True)
    )

    assert len(patterns) == 1
    assert patterns[0].reference == "U1"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("feedback_function,output_function", (("FBK", "OUTPUT"), ("VADJ", "VOUT")))
def test_supported_exact_function_aliases_remain_reviewable(
    feedback_function: str,
    output_function: str,
) -> None:
    source = regulator_netlist()
    data = source.model_dump(mode="python")
    data["pin_functions"] = {
        **data["pin_functions"],
        "U1.1": output_function,
        "U1.2": feedback_function,
    }
    if output_function == "VOUT":
        data["pin_electrical_types"] = {
            **data["pin_electrical_types"],
            "U1.1": "power_out",
        }
    aliased = NetlistContract(**data)

    assert len(regulator_feedback_divider_patterns(aliased)) == 1
    assert _finding(report(aliased)).mode == "review"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(
    "fault", ("feedback-multiple-nets", "wrong-feedback-type", "wrong-output-type")
)
def test_ambiguous_pin_assignments_and_types_stay_quiet(fault: str) -> None:
    source = regulator_netlist()
    data = source.model_dump(mode="python")
    if fault == "feedback-multiple-nets":
        data["nets"] = {**data["nets"], "FB_EXTRA": ("U1.2",)}
    elif fault == "wrong-feedback-type":
        data["pin_electrical_types"] = {
            **data["pin_electrical_types"],
            "U1.2": "passive",
        }
    else:
        data["pin_electrical_types"] = {
            **data["pin_electrical_types"],
            "U1.1": "input",
        }
    ambiguous = NetlistContract(**data)

    assert regulator_feedback_divider_patterns(ambiguous) == ()
    assert not any(item.rule_id == RULE_ID for item in report(ambiguous).findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_project_can_promote_disable_and_ignore_the_exact_candidate() -> None:
    blocked = report(
        regulator_netlist(),
        override=DesignLintRuleOverride(
            rule_id=RULE_ID,
            mode="block",
            reason="Synthetic project requirement",
        ),
    )
    disabled = report(
        regulator_netlist(),
        override=DesignLintRuleOverride(
            rule_id=RULE_ID,
            mode="off",
            reason="Synthetic intentionally unapplicable feedback heuristic",
        ),
    )
    open_finding = _finding(report(regulator_netlist()))
    ignored_source = regulator_netlist()
    ignored = evaluate(
        "synthetic-regulator",
        ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic-regulator",
            observed=ignored_source,
            netlist_sha256="d" * 64,
        ),
        DesignLintPolicy(
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=fingerprint(open_finding),
                    reason="Synthetic disposition after requirement review",
                ),
            )
        ),
    )

    assert _finding(blocked).mode == "block"
    assert _finding(disabled).disposition == "RULE_OFF"
    assert _finding(ignored).disposition == "IGNORED"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_fingerprint_binds_netlist_digest_and_native_pattern_order_is_stable() -> None:
    first = _finding(report(regulator_netlist()))
    changed = _finding(report(regulator_netlist(), netlist_sha256="e" * 64))
    source = regulator_netlist()
    shuffled = NetlistContract(
        **{
            **source.model_dump(mode="python"),
            "components": dict(reversed(tuple(source.components.items()))),
            "nets": dict(reversed(tuple(source.nets.items()))),
            "pin_functions": dict(reversed(tuple(source.pin_functions.items()))),
            "pin_electrical_types": dict(reversed(tuple(source.pin_electrical_types.items()))),
        }
    )
    reordered = _finding(report(shuffled))

    assert first.fingerprint != changed.fingerprint
    assert fingerprint(first) == fingerprint(reordered)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_missing_native_digest_suppresses_source_bound_review() -> None:
    assert not regulator_feedback_map_coverage_candidates(
        regulator_netlist(),
        RegulatorFeedbackCoverageReport(),
        None,
    )
