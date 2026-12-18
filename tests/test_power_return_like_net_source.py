"""Review native power outputs attached to return-like net labels."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_power_pin_role_evidence import (
    ReturnLikeNetPowerOutputEvidence,
)
from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintReport,
    DesignLintRuleOverride,
    NetlistContract,
)
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.power_pin_net_roles import return_like_power_output_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]

RULE_ID = "power.return_like_net_has_native_power_output"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_open_power_output_cannot_establish_return_label_review() -> None:
    source = return_like_power_output_netlist()
    contradictory = source.model_copy(update={"unconnected_nets": {"open": ("U1.1",)}})
    assert not any(item.rule_id == RULE_ID for item in _report(contradictory).findings)


def _report(observed: NetlistContract | None = None) -> DesignLintReport:
    source = observed if observed is not None else return_like_power_output_netlist()
    return evaluate("synthetic-return-label-source", coach(source), DesignLintPolicy())


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_fitted_native_power_output_on_return_like_label_is_reviewed() -> None:
    report = _report()
    findings = [item for item in report.findings if item.rule_id == RULE_ID]

    assert report.status == "REVIEW"
    assert len(findings) == 1
    assert findings[0].subject == "VSS: fitted power output assigned to return-like label"
    assert findings[0].evidence == {
        "U1.1": ("native_electrical_type=power_out",),
        "assigned_net": ("VSS",),
        "net_label_role": ("return_like",),
    }
    assert "do not establish electrical potential" in findings[0].message


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(
    "observed",
    (
        return_like_power_output_netlist(source_net="-5V"),
        return_like_power_output_netlist(dnp=True),
        return_like_power_output_netlist(include_pin_inventory=False),
        return_like_power_output_netlist().model_copy(update={"components": {}}),
        return_like_power_output_netlist(ambiguous=True),
        return_like_power_output_netlist().model_copy(
            update={"pin_electrical_types": {"U1.1": "power_in", "U1.2": "power_in"}}
        ),
        return_like_power_output_netlist().model_copy(
            update={"pin_electrical_types": {"U1.1": "output", "U1.2": "power_in"}}
        ),
    ),
    ids=(
        "non-return-rail",
        "dnp",
        "missing-pin-inventory",
        "untracked-component",
        "multi-net",
        "no-power-output",
        "other-pin-type",
    ),
)
def test_nonmatching_or_incomplete_native_power_output_cases_are_quiet(
    observed: NetlistContract,
) -> None:
    report = _report(observed)

    assert RULE_ID not in {item.rule_id for item in report.findings}


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_multiple_source_pins_on_one_net_produce_one_order_stable_candidate() -> None:
    first = return_like_power_output_netlist().model_copy(
        update={
            "components": {
                "U1": return_like_power_output_netlist().components["U1"],
                "U2": return_like_power_output_netlist().components["U1"],
            },
            "nets": {"VSS": ("U1.1", "U2.1"), "GND": ("U1.2",)},
            "component_symbols": {"U1": "Synthetic:Source", "U2": "Synthetic:Source"},
            "component_pin_numbers": {"U1": ("1", "2"), "U2": ("1",)},
            "pin_functions": {"U1.1": "OUT", "U2.1": "OUT", "U1.2": "GND"},
            "pin_electrical_types": {
                "U1.1": "power_out",
                "U2.1": "power_out",
                "U1.2": "power_in",
            },
        }
    )
    reordered = first.model_copy(
        update={
            "components": dict(reversed(tuple(first.components.items()))),
            "nets": dict(reversed(tuple(first.nets.items()))),
            "component_symbols": dict(reversed(tuple(first.component_symbols.items()))),
            "component_pin_numbers": dict(reversed(tuple(first.component_pin_numbers.items()))),
            "pin_functions": dict(reversed(tuple(first.pin_functions.items()))),
            "pin_electrical_types": dict(reversed(tuple(first.pin_electrical_types.items()))),
        }
    )

    first_findings = [item for item in _report(first).findings if item.rule_id == RULE_ID]
    reordered_findings = [item for item in _report(reordered).findings if item.rule_id == RULE_ID]

    assert len(first_findings) == len(reordered_findings) == 1
    assert first_findings[0].fingerprint == reordered_findings[0].fingerprint
    assert first_findings[0].evidence["U2.1"] == ("native_electrical_type=power_out",)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_reassigning_output_off_return_like_net_clears_candidate() -> None:
    fault = return_like_power_output_netlist(source_net="VSS")
    corrected = return_like_power_output_netlist(source_net="-5V")

    assert RULE_ID in {item.rule_id for item in _report(fault).findings}
    assert RULE_ID not in {item.rule_id for item in _report(corrected).findings}


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_review_supports_block_off_and_exact_fingerprint_ignore() -> None:
    observed = return_like_power_output_netlist()
    baseline = _report(observed)
    finding = next(item for item in baseline.findings if item.rule_id == RULE_ID)

    blocked = evaluate(
        "synthetic-return-label-source",
        coach(observed),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="block",
                    reason="Synthetic project explicitly gates this review",
                ),
            )
        ),
    )
    disabled = evaluate(
        "synthetic-return-label-source",
        coach(observed),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="off",
                    reason="Synthetic project does not use generated return rails",
                ),
            )
        ),
    )
    ignored = evaluate(
        "synthetic-return-label-source",
        coach(observed),
        DesignLintPolicy(
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=finding.fingerprint,
                    reason="Synthetic reviewed exception",
                ),
            )
        ),
    )

    assert blocked.status == "FAIL"
    assert (
        next(item for item in disabled.findings if item.rule_id == RULE_ID).disposition
        == "RULE_OFF"
    )
    assert (
        next(item for item in ignored.findings if item.rule_id == RULE_ID).disposition == "IGNORED"
    )
    assert disabled.status == ignored.status == "REVIEW"
    assert any(
        item.rule_id == "component.power_input_without_physical_peer" for item in disabled.findings
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_evidence_rejects_stale_or_non_return_sources() -> None:
    observed = return_like_power_output_netlist()

    with pytest.raises(ValueError, match="return-like"):
        ReturnLikeNetPowerOutputEvidence(observed, "+3V3", ("U1.1",))
    with pytest.raises(ValueError, match="current native netlist"):
        ReturnLikeNetPowerOutputEvidence(observed, "VSS", ("U1.2",))


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("kind", ["repeated", "spelling"])
def test_unreliable_power_output_is_excluded(kind: str) -> None:
    observed = return_like_power_output_netlist()
    if kind == "repeated":
        observed = observed.model_copy(update={"nets": {**observed.nets, "VSS": ("U1.1", "U1.1")}})
    else:
        observed = observed.model_copy(
            update={"pin_functions": {**observed.pin_functions, "u1.1": "OUT"}}
        )
    assert RULE_ID not in {item.rule_id for item in _report(observed).findings}
    with pytest.raises(ValueError, match="current native netlist"):
        ReturnLikeNetPowerOutputEvidence(observed, "VSS", ("U1.1",))


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_extra_contact_cannot_establish_fitted_output() -> None:
    observed = return_like_power_output_netlist()
    invalid = observed.model_copy(update={"nets": {**observed.nets, "OTHER": ("U1.9",)}})
    assert RULE_ID not in {item.rule_id for item in _report(invalid).findings}
