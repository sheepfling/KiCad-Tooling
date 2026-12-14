"""Focused synthetic regressions for the numbered power rails lint theme."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import (
    DesignLintPolicy,
    DesignLintRuleOverride,
    NetlistContract,
)
from tests.design_lint_fixtures import coach, three_port_power_pin_drift

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
]


def test_numbered_positive_supply_rail_names_need_review() -> None:
    observed_rails = NetlistContract(
        components={},
        nets={"+5V_1": ("J7.1",), "5V-2": ("J8.1",)},
        component_symbols={"J7": "Synthetic:UsbPower", "J8": "Synthetic:SerialPower"},
        pin_functions={"J7.1": "1", "J8.1": "1"},
    )
    report = evaluate("synthetic-numbered-power", coach(observed_rails), DesignLintPolicy())

    assert report.status == "REVIEW"
    assert len(report.findings) == 1
    finding = report.findings[0]
    assert finding.rule_id == "net.numbered_power_rails"
    assert finding.subject == "5V"
    assert finding.evidence == {"+5V_1": ("J7.1",), "5V-2": ("J8.1",)}
    assert "do not establish a required connection" in finding.message

    blocked = evaluate(
        "synthetic-numbered-power",
        coach(observed_rails),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id="net.numbered_power_rails",
                    mode="block",
                    reason="Numbered external rails require explicit release review",
                ),
            )
        ),
    )
    assert blocked.status == "FAIL"

    disabled = evaluate(
        "synthetic-numbered-power",
        coach(observed_rails),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id="net.numbered_power_rails",
                    mode="off",
                    reason="This board intentionally isolates the named supply domains",
                ),
            )
        ),
    )
    assert disabled.status == "PASS"
    assert disabled.findings[0].disposition == "RULE_OFF"


def test_numbered_negative_voltage_rail_names_need_review() -> None:
    observed_rails = NetlistContract(
        components={},
        nets={"-5V_1": ("J1.3",), "-5.0V-2": ("J2.3",)},
        component_symbols={"J1": "Synthetic:PowerPort", "J2": "Synthetic:PowerPort"},
        pin_functions={"J1.3": "VEE", "J2.3": "VEE"},
    )
    report = evaluate(
        "synthetic-numbered-negative-power", coach(observed_rails), DesignLintPolicy()
    )

    findings = [item for item in report.findings if item.rule_id == "net.numbered_power_rails"]
    assert report.status == "REVIEW"
    assert len(findings) == 1
    finding = findings[0]
    assert finding.subject == "-5V"
    assert finding.evidence == {"-5.0V-2": ("J2.3",), "-5V_1": ("J1.3",)}
    assert "do not establish a required connection" in finding.message


def test_channel_prefixed_negative_voltage_rail_names_need_review() -> None:
    observed_rails = NetlistContract(
        components={},
        nets={"CH2_-5V": ("J1.3",), "CH3_-5.0V": ("J2.3",)},
    )
    report = evaluate("synthetic-channel-negative-power", coach(observed_rails), DesignLintPolicy())

    findings = {finding.subject: finding for finding in report.findings}
    assert set(findings) == {"CH -5V"}
    assert findings["CH -5V"].evidence == {
        "CH2_-5V": ("J1.3",),
        "CH3_-5.0V": ("J2.3",),
    }
    assert findings["CH -5V"].rule_id == "net.numbered_power_rails"


def test_channel_prefixed_positive_supply_rail_names_need_review() -> None:
    observed_rails = NetlistContract(
        components={},
        nets={
            "CH2_VDD": ("J1.1",),
            "CH3_VDD": ("J2.1",),
            "P1_5V": ("J3.1",),
            "P2_5.0V": ("J4.1",),
            "RAIL4_VIN": ("J5.1",),
            "RAIL5_VIN": ("J6.1",),
            "CH2_SIGNAL": ("J1.2",),
            "CH3_SIGNAL": ("J2.2",),
            "CH2_VCC": ("J7.1",),
            "CH3_VDDIO": ("J8.1",),
        },
    )
    report = evaluate("synthetic-channel-prefixed-power", coach(observed_rails), DesignLintPolicy())

    assert report.status == "REVIEW"
    findings = {finding.subject: finding for finding in report.findings}
    assert set(findings) == {"CH VDD", "P 5V", "RAIL VIN"}
    assert findings["CH VDD"].evidence == {
        "CH2_VDD": ("J1.1",),
        "CH3_VDD": ("J2.1",),
    }
    assert findings["P 5V"].evidence == {"P1_5V": ("J3.1",), "P2_5.0V": ("J4.1",)}
    assert findings["RAIL VIN"].evidence == {
        "RAIL4_VIN": ("J5.1",),
        "RAIL5_VIN": ("J6.1",),
    }
    assert all(finding.rule_id == "net.numbered_power_rails" for finding in findings.values())


@pytest.mark.parametrize(
    "observed_rails",
    [
        pytest.param(
            NetlistContract(
                components={},
                nets={"CH2_SIGNAL": ("J1.1",), "CH3_SIGNAL": ("J2.1",)},
            ),
            id="numbered-signal-labels",
        ),
        pytest.param(
            NetlistContract(
                components={},
                nets={"CH2_VDD": ("J1.1",), "CH2_VCC": ("J2.1",)},
            ),
            id="distinct-rail-families",
        ),
        pytest.param(
            NetlistContract(components={}, nets={"CH2_VDD": ("J1.1",)}),
            id="single-numbered-rail",
        ),
    ],
)
def test_channel_prefixed_power_name_controls_do_not_infer_or_merge_rails(
    observed_rails: NetlistContract,
) -> None:
    report = evaluate(
        "synthetic-channel-prefixed-power-control",
        coach(observed_rails),
        DesignLintPolicy(),
    )

    assert "net.numbered_power_rails" not in {item.rule_id for item in report.findings}


@pytest.mark.parametrize(
    "observed_rails",
    [
        pytest.param(
            NetlistContract(
                components={},
                nets={"+5V_1": ("J1.1",), "1V8_2": ("J2.1",)},
                component_symbols={
                    "J1": "Synthetic:PowerIn",
                    "J2": "Synthetic:RegulatedOut",
                },
                pin_functions={"J1.1": "1", "J2.1": "1"},
            ),
            id="different-rail-values",
        ),
        pytest.param(
            NetlistContract(
                components={},
                nets={"+5V1": ("J1.1",), "+5V2": ("J2.1",)},
                component_symbols={"J1": "Synthetic:PowerIn", "J2": "Synthetic:PowerOut"},
                pin_functions={"J1.1": "1", "J2.1": "1"},
            ),
            id="ambiguous-rail-numbering",
        ),
        pytest.param(
            NetlistContract(components={}, nets={"-5V_1": ("J1.1",), "+5V_2": ("J2.1",)}),
            id="mixed-rail-polarity",
        ),
        pytest.param(
            NetlistContract(components={}, nets={"-5V_1": ("J1.1",), "-12V_2": ("J2.1",)}),
            id="different-negative-rail-values",
        ),
        pytest.param(
            NetlistContract(components={}, nets={"-5V1": ("J1.1",), "-5V2": ("J2.1",)}),
            id="ambiguous-negative-rail-numbering",
        ),
        pytest.param(
            NetlistContract(components={}, nets={"VEE1": ("J1.1",), "VEE2": ("J2.1",)}),
            id="unrecognized-symbolic-negative-rail",
        ),
        pytest.param(
            NetlistContract(components={}, nets={"V-_1": ("J1.1",), "V--2": ("J2.1",)}),
            id="symbolic-v-minus-outside-numeric-vocabulary",
        ),
    ],
)
def test_numbered_power_rail_controls_do_not_merge_distinct_or_ambiguous_rails(
    observed_rails: NetlistContract,
) -> None:
    report = evaluate("synthetic-numbered-power-control", coach(observed_rails), DesignLintPolicy())

    assert "net.numbered_power_rails" not in {item.rule_id for item in report.findings}


def test_numbered_power_rail_order_is_stable_and_commoning_clears_the_hint() -> None:
    source = three_port_power_pin_drift()
    reordered = source.model_copy(
        update={
            "nets": dict(reversed(tuple(source.nets.items()))),
            "component_symbols": dict(reversed(tuple(source.component_symbols.items()))),
            "pin_functions": dict(reversed(tuple(source.pin_functions.items()))),
        }
    )
    original_report = evaluate("synthetic-three-port-power", coach(source), DesignLintPolicy())
    reordered_report = evaluate("synthetic-three-port-power", coach(reordered), DesignLintPolicy())
    original_finding = next(
        item for item in original_report.findings if item.rule_id == "net.numbered_power_rails"
    )
    reordered_finding = next(
        item for item in reordered_report.findings if item.rule_id == "net.numbered_power_rails"
    )
    assert (reordered_finding.fingerprint, reordered_finding.evidence) == (
        original_finding.fingerprint,
        original_finding.evidence,
    )
    common_report = evaluate(
        "synthetic-three-port-power-common",
        coach(three_port_power_pin_drift(common=True)),
        DesignLintPolicy(),
    )
    assert "net.numbered_power_rails" not in {item.rule_id for item in common_report.findings}

    negative = NetlistContract(
        components={},
        nets={"-5V_1": ("J1.1",), "-5V_2": ("J2.1",)},
    )
    negative_reordered = negative.model_copy(
        update={"nets": dict(reversed(tuple(negative.nets.items())))}
    )
    negative_report = evaluate(
        "synthetic-numbered-negative-power", coach(negative), DesignLintPolicy()
    )
    negative_reordered_report = evaluate(
        "synthetic-numbered-negative-power", coach(negative_reordered), DesignLintPolicy()
    )
    negative_finding = next(
        item for item in negative_report.findings if item.rule_id == "net.numbered_power_rails"
    )
    negative_reordered_finding = next(
        item
        for item in negative_reordered_report.findings
        if item.rule_id == "net.numbered_power_rails"
    )
    assert (negative_reordered_finding.fingerprint, negative_reordered_finding.evidence) == (
        negative_finding.fingerprint,
        negative_finding.evidence,
    )

    negative_common = negative.model_copy(update={"nets": {"-5V_1": ("J1.1", "J2.1")}})
    negative_common_report = evaluate(
        "synthetic-numbered-negative-power-common",
        coach(negative_common),
        DesignLintPolicy(),
    )
    assert "net.numbered_power_rails" not in {
        item.rule_id for item in negative_common_report.findings
    }
