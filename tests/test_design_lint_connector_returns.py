"""Focused synthetic regressions for the connector returns lint theme."""

from __future__ import annotations

import hashlib

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintReport, NetlistContract
from tests.design_lint_fixtures import (
    coach,
    cross_symbol_power,
    cross_symbol_returns,
    multiconductor_connector,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
]


def _lint(netlist: NetlistContract) -> DesignLintReport:
    return evaluate("synthetic-ports", coach(netlist), DesignLintPolicy())


def test_multiconductor_connector_without_connected_return_needs_review() -> None:
    report = _lint(multiconductor_connector())

    assert report.status == "REVIEW"
    findings = [item for item in report.findings if item.disposition == "OPEN"]
    assert len(findings) == 1
    finding = findings[0]
    assert finding.rule_id == "connector.unconnected_return_pin"
    assert finding.subject == "J1.4: GND"
    assert finding.evidence == {"J1.4": ()}
    assert "no net assignment" in finding.message


def test_connector_without_identified_return_needs_review() -> None:
    report = _lint(multiconductor_connector(return_named=False))

    findings = [item for item in report.findings if item.disposition == "OPEN"]
    assert len(findings) == 1
    assert findings[0].rule_id == "connector.no_connected_return"
    assert "3 connected non-shield pins" in findings[0].message


def test_connector_return_fingerprint_is_order_stable_and_repair_clears_candidate() -> None:
    rule_id = "connector.no_connected_return"
    source = multiconductor_connector(return_named=False)

    def lint_with_source_hash(netlist: NetlistContract) -> tuple[str, DesignLintReport]:
        source_hash = hashlib.sha256(netlist.model_dump_json().encode("utf-8")).hexdigest()
        report = evaluate(
            "synthetic-ports",
            coach(netlist).model_copy(update={"netlist_sha256": source_hash}),
            DesignLintPolicy(),
        )
        return source_hash, report

    source_hash, original = lint_with_source_hash(source)
    original_findings = {
        item.subject: (item.fingerprint, item.evidence)
        for item in original.findings
        if item.rule_id == rule_id
    }
    assert len(original_findings) == 1

    reordered_source = source.model_copy(
        update={
            "nets": dict(reversed(tuple(source.nets.items()))),
            "component_symbols": dict(reversed(tuple(source.component_symbols.items()))),
            "pin_functions": dict(reversed(tuple(source.pin_functions.items()))),
        }
    )
    reordered_hash, reordered = lint_with_source_hash(reordered_source)
    assert source_hash != reordered_hash
    reordered_findings = {
        item.subject: (item.fingerprint, item.evidence)
        for item in reordered.findings
        if item.rule_id == rule_id
    }
    assert reordered_findings == original_findings

    repaired_hash, repaired = lint_with_source_hash(multiconductor_connector(return_connected=True))
    assert source_hash != repaired_hash
    assert rule_id not in {item.rule_id for item in repaired.findings}


def test_return_named_net_is_context_not_proof_of_connector_pin_role() -> None:
    observed_without_roles = multiconductor_connector(return_named=False)
    nets = dict(observed_without_roles.nets)
    nets["0V IFACE 1"] = ("J1.4",)
    observed_with_return_label = observed_without_roles.model_copy(update={"nets": nets})

    report = _lint(observed_with_return_label)
    findings = [item for item in report.findings if item.rule_id == "connector.no_connected_return"]

    assert len(findings) == 1
    finding = findings[0]
    assert (
        "no native symbol function or a source-matched project interface role identifies"
        in finding.message
    )
    assert "net labels look return-related" in finding.message
    assert finding.subject == "J1: return pin role not identified"
    assert finding.evidence["return_named_net_candidates"] == ("J1.4: 0V IFACE 1",)


def test_connected_return_clears_missing_return_candidate() -> None:
    report = _lint(multiconductor_connector(return_connected=True))

    assert report.status == "PASS"
    assert not any(item.disposition == "OPEN" for item in report.findings)


def test_shield_connection_does_not_count_as_a_signal_return() -> None:
    report = _lint(multiconductor_connector(with_shield=True, return_named=False))

    assert any(item.rule_id == "connector.no_connected_return" for item in report.findings)


def test_small_connector_is_excluded_from_missing_return_candidate() -> None:
    two_pins = NetlistContract(
        components={},
        nets={"DATA_A": ("J1.1",), "DATA_B": ("J1.2",)},
        component_symbols={"J1": "Synthetic:DifferentialPort"},
        pin_functions={"J1.1": "D+", "J1.2": "D-", "J1.3": "GND"},
    )

    report = _lint(two_pins)

    assert not any(item.rule_id == "connector.no_connected_return" for item in report.findings)


@pytest.mark.parametrize(
    ("common", "usb_function", "serial_function"),
    [
        pytest.param(True, "PWR", "POWER", id="common-supply-alias"),
        pytest.param(True, "+3.3V", "3V3", id="voltage-alias"),
        pytest.param(False, "VBUS", "VCC", id="different-rail-names"),
        pytest.param(False, "3.3V", "33V", id="different-voltage-names"),
        pytest.param(False, "+5V", "-5V", id="opposite-polarity-rails"),
    ],
)
def test_connector_power_labels_do_not_merge_distinct_domains(
    common: bool,
    usb_function: str,
    serial_function: str,
) -> None:
    report = _lint(
        cross_symbol_power(
            common=common,
            usb_function=usb_function,
            serial_function=serial_function,
        )
    )

    assert report.status == "PASS"
    assert not report.findings


def test_return_pin_disagreement_within_one_connector_needs_review() -> None:
    observed_connector = NetlistContract(
        components={},
        nets={"SIGNAL_RETURN": ("J1.7",), "LOGIC_RETURN": ("J1.9",)},
        component_symbols={"J1": "Synthetic:DB9"},
        pin_functions={"J1.7": "GND", "J1.9": "GND"},
    )

    report = evaluate("synthetic-single-port", coach(observed_connector), DesignLintPolicy())

    assert report.status == "REVIEW"
    assert len(report.findings) == 1
    assert report.findings[0].subject == "Synthetic:DB9: ground/return"
    assert report.findings[0].evidence == {
        "J1.7": ("SIGNAL_RETURN",),
        "J1.9": ("LOGIC_RETURN",),
    }


@pytest.mark.design_lint_rule(rule_id="connector.repeated_pin_function")
def test_four_db9_explicit_ground_roles_review_split_nets_and_accept_common_control() -> None:
    pins = tuple(f"J{port}.{pin}" for port in range(1, 5) for pin in (7, 9))
    symbols = {f"J{port}": "Synthetic:DB9" for port in range(1, 5)}
    pin_numbers = {f"J{port}": ("7", "9") for port in range(1, 5)}
    pin_functions = {pin: "GND" for pin in pins}
    split = NetlistContract(
        components={},
        nets={f"RETURN_{port}": (f"J{port}.7", f"J{port}.9") for port in range(1, 5)},
        component_symbols=symbols,
        component_pin_numbers=pin_numbers,
        pin_functions=pin_functions,
    )
    common = split.model_copy(update={"nets": {"COMMON_RETURN": pins}})

    fault = _lint(split)
    control = _lint(common)
    return_findings = [
        item for item in fault.findings if item.rule_id == "connector.repeated_pin_function"
    ]

    assert fault.status == "REVIEW"
    assert len(return_findings) == 1
    assert return_findings[0].subject == "Synthetic:DB9: ground/return"
    assert {pin: return_findings[0].evidence[pin] for pin in pins} == {
        f"J{port}.{pin}": (f"RETURN_{port}",) for port in range(1, 5) for pin in (7, 9)
    }
    assert control.status == "PASS"
    assert "connector.repeated_pin_function" not in {item.rule_id for item in control.findings}


def test_common_return_across_symbols_keeps_shield_separate() -> None:
    report = _lint(cross_symbol_returns(common=True))

    assert report.status == "PASS"
    assert not report.findings


def test_return_functions_across_connector_symbols_need_review() -> None:
    report = evaluate("synthetic-ports", coach(cross_symbol_returns()), DesignLintPolicy())
    assert report.status == "REVIEW"
    rule_ids = {item.rule_id for item in report.findings}
    assert "connector.repeated_pin_function" in rule_ids
    assert "net.return_labels_without_pin_roles" not in rule_ids
    returns = [
        item
        for item in report.findings
        if item.subject == "multiple connector symbols: ground/return"
    ]
    assert len(returns) == 1
    assert returns[0].evidence == {"J1.4": ("USB_RETURN",), "J2.7": ("SERIAL_RETURN",)}
    assert "common, bonded, or intentionally isolated" in returns[0].message


@pytest.mark.design_lint_rule(rule_id="connector.repeated_pin_function")
def test_compound_return_functions_across_connector_symbols_need_review() -> None:
    source = cross_symbol_returns().model_copy(
        update={
            "nets": {
                "USB_RETURN": ("J1.4",),
                "SERIAL_RETURN": ("J2.7",),
                "COMMON_SUPPLY": ("J1.1", "J2.9"),
                "SHIELD": ("J3.5",),
            },
            "pin_functions": {
                "J1.4": "USB_GND",
                "J1.1": "PWR",
                "J2.7": "SERIAL_RETURN",
                "J2.9": "PWR",
                "J3.5": "SHIELD",
            },
        }
    )

    report = _lint(source)
    findings = [
        item for item in report.findings if item.rule_id == "connector.repeated_pin_function"
    ]

    assert report.status == "REVIEW"
    assert len(findings) == 1
    assert findings[0].subject == "multiple connector symbols: ground/return"
    assert findings[0].evidence == {
        "J1.4": ("USB_RETURN",),
        "J2.7": ("SERIAL_RETURN",),
    }
    assert "net.return_labels_without_pin_roles" not in {item.rule_id for item in report.findings}


@pytest.mark.design_lint_rule(rule_id="connector.repeated_pin_function")
def test_compound_return_functions_on_one_common_net_are_a_control() -> None:
    source = cross_symbol_returns(common=True).model_copy(
        update={
            "nets": {
                "COMMON_RETURN": ("J1.4", "J2.7"),
                "COMMON_SUPPLY": ("J1.1", "J2.9"),
                "SHIELD": ("J3.5",),
            },
            "pin_functions": {
                "J1.4": "USB_GND",
                "J1.1": "PWR",
                "J2.7": "SERIAL_RETURN",
                "J2.9": "PWR",
                "J3.5": "SHIELD",
            },
        }
    )

    report = _lint(source)

    assert report.status == "PASS"
    assert "connector.repeated_pin_function" not in {item.rule_id for item in report.findings}


@pytest.mark.design_lint_rule(rule_id="connector.repeated_pin_function")
def test_compound_shield_ground_functions_stay_outside_return_comparison() -> None:
    source = cross_symbol_returns().model_copy(
        update={
            "nets": {
                "USB_CHASSIS": ("J1.4",),
                "SERIAL_CHASSIS": ("J2.7",),
                "SHIELD": ("J3.5",),
            },
            "pin_functions": {
                "J1.4": "USB_SHIELD_GND",
                "J2.7": "SERIAL_SHIELD_GND",
                "J3.5": "SHIELD",
            },
        }
    )

    report = _lint(source)

    assert "connector.repeated_pin_function" not in {item.rule_id for item in report.findings}


@pytest.mark.design_lint_rule(rule_id="connector.repeated_pin_function")
def test_compound_return_functions_remain_order_stable() -> None:
    source = cross_symbol_returns().model_copy(
        update={
            "nets": {
                "USB_RETURN": ("J1.4",),
                "SERIAL_RETURN": ("J2.7",),
                "COMMON_SUPPLY": ("J1.1", "J2.9"),
                "SHIELD": ("J3.5",),
            },
            "pin_functions": {
                "J1.4": "USB_GND",
                "J1.1": "PWR",
                "J2.7": "SERIAL_RETURN",
                "J2.9": "PWR",
                "J3.5": "SHIELD",
            },
        }
    )
    reordered = source.model_copy(
        update={
            "nets": dict(reversed(tuple(source.nets.items()))),
            "component_symbols": dict(reversed(tuple(source.component_symbols.items()))),
            "pin_functions": dict(reversed(tuple(source.pin_functions.items()))),
        }
    )

    original = next(
        item
        for item in _lint(source).findings
        if item.rule_id == "connector.repeated_pin_function"
        and item.subject == "multiple connector symbols: ground/return"
    )
    permuted = next(
        item
        for item in _lint(reordered).findings
        if item.rule_id == "connector.repeated_pin_function"
        and item.subject == "multiple connector symbols: ground/return"
    )

    assert (permuted.fingerprint, permuted.evidence) == (
        original.fingerprint,
        original.evidence,
    )


@pytest.mark.design_lint_rule(rule_id="connector.repeated_pin_function")
def test_explicit_return_roles_review_split_neutral_net_names() -> None:
    observed = cross_symbol_returns().model_copy(
        update={
            "nets": {
                "NET_A": ("J1.4",),
                "NET_B": ("J2.7",),
                "NET_C": ("J3.5",),
            }
        }
    )

    report = _lint(observed)
    finding = next(
        item for item in report.findings if item.rule_id == "connector.repeated_pin_function"
    )

    assert report.status == "REVIEW"
    assert finding.evidence == {"J1.4": ("NET_A",), "J2.7": ("NET_B",)}
    assert "common, bonded, or intentionally isolated" in finding.message
    assert not any(
        item.rule_id == "net.return_labels_without_pin_roles" for item in report.findings
    )


def test_cross_connector_return_order_preserves_finding_and_commoning_clears_it() -> None:
    separate = cross_symbol_returns()
    reordered = separate.model_copy(
        update={
            "nets": dict(reversed(tuple(separate.nets.items()))),
            "component_symbols": dict(reversed(tuple(separate.component_symbols.items()))),
            "pin_functions": dict(reversed(tuple(separate.pin_functions.items()))),
        }
    )
    original_report = evaluate("synthetic-ports", coach(separate), DesignLintPolicy())
    reordered_report = evaluate("synthetic-ports", coach(reordered), DesignLintPolicy())
    original_finding = next(
        item
        for item in original_report.findings
        if item.subject == "multiple connector symbols: ground/return"
    )
    reordered_finding = next(
        item
        for item in reordered_report.findings
        if item.subject == "multiple connector symbols: ground/return"
    )
    assert (reordered_finding.fingerprint, reordered_finding.evidence) == (
        original_finding.fingerprint,
        original_finding.evidence,
    )
    common_report = evaluate(
        "synthetic-ports-common", coach(cross_symbol_returns(common=True)), DesignLintPolicy()
    )
    assert common_report.status == "PASS"
    assert "connector.repeated_pin_function" not in {
        item.rule_id for item in common_report.findings
    }


def test_unconnected_return_pin_across_symbols_is_reported() -> None:
    report = evaluate(
        "synthetic-ports", coach(cross_symbol_returns(serial_connected=False)), DesignLintPolicy()
    )
    returns = [
        item
        for item in report.findings
        if item.subject == "multiple connector symbols: ground/return"
    ]
    assert len(returns) == 1
    assert returns[0].evidence["J2.7"] == ()
