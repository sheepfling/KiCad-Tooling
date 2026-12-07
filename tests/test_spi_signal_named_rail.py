"""Focused regressions for SPI signal pins assigned directly to named rails."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_component_coverage import ComponentMapCoverageInputs
from kicad_tooling.hwrepo.design_lint_evaluation_types import DesignLintEvaluationRequest
from kicad_tooling.hwrepo.design_lint_evaluator import evaluate_request
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintRuleOverride,
    NetlistContract,
)
from kicad_tooling.hwrepo.spi_signal_named_rail import spi_signal_on_named_rail_candidates
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.spi_signal_named_rail import (
    spi_connector_signal_on_named_rail_netlist,
    spi_signal_on_named_rail_netlist,
)
from tests.schematic_power_symbol_fixture import fixture_power_symbol_context

RULE_ID = "bus.spi_signal_on_named_rail"

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def _report(
    source: NetlistContract,
    policy: DesignLintPolicy | None = None,
) -> DesignLintReport:
    return evaluate(
        "synthetic-spi-signal-named-rail",
        coach(source),
        DesignLintPolicy() if policy is None else policy,
    )


@pytest.mark.parametrize(
    ("pin", "rail_name", "function", "pin_role", "channel", "rail_role"),
    (
        ("U1.1", "GND", "SPI1_SCK", "clock", "index1", "return-like"),
        ("U1.2", "+3V3", "SPI1_MOSI", "data_input", "index1", "supply-like"),
        ("U1.3", "0V PWM 2", "SPI1_MISO", "data_output", "index1", "return-like"),
        ("U1.4", "+5V", "SPI1_NSS", "chip_select", "index1", "supply-like"),
    ),
)
def test_spi_pin_assigned_to_named_rail_requests_review_with_exact_evidence(
    pin: str,
    rail_name: str,
    function: str,
    pin_role: str,
    channel: str,
    rail_role: str,
) -> None:
    report = _report(spi_signal_on_named_rail_netlist(rail_name=rail_name, pin=pin))
    finding = next(item for item in report.findings if item.rule_id == RULE_ID)

    assert report.status == "REVIEW"
    assert finding.subject == f"{pin}: {function} on {rail_role} net {rail_name}"
    assert finding.evidence == {
        "pin": (pin,),
        "pin_function": (function,),
        "pin_role": (pin_role,),
        "spi_channel": (channel,),
        "assigned_net": (rail_name,),
        "net_label_role_clue": (rail_role,),
        "component_pin_inventory": ("1", "2", "3", "4"),
    }
    assert "not proof of electrical potential" in finding.message
    assert "intentional rail strap" in finding.message


@pytest.mark.parametrize(
    ("pin", "function", "pin_role"),
    (
        ("J1.1", "SPI2_SCK", "clock"),
        ("J1.2", "SPI2_MOSI", "data_input"),
        ("J1.3", "SPI2_MISO", "data_output"),
        ("J1.4", "SPI2_NSS", "chip_select"),
    ),
)
def test_spi_connector_pin_assigned_to_named_rail_requests_review_with_exact_evidence(
    pin: str, function: str, pin_role: str
) -> None:
    report = _report(spi_connector_signal_on_named_rail_netlist(pin=pin))
    finding = next(item for item in report.findings if item.rule_id == RULE_ID)

    assert report.status == "REVIEW"
    assert finding.subject == f"{pin}: {function} on return-like net GND"
    assert finding.evidence == {
        "pin": (pin,),
        "pin_function": (function,),
        "pin_role": (pin_role,),
        "spi_channel": ("index2",),
        "assigned_net": ("GND",),
        "net_label_role_clue": ("return-like",),
        "component_pin_inventory": ("1", "2", "3", "4"),
    }
    assert "not proof of electrical potential" in finding.message
    assert "intentional rail strap" in finding.message


def test_neutral_labels_and_unsupported_spi_functions_are_quiet() -> None:
    source = spi_signal_on_named_rail_netlist(rail_name="CLOCK_A")
    unsupported_function = source.model_copy(
        update={"pin_functions": {**source.pin_functions, "U1.1": "SPI1_TX"}}
    )
    incomplete_inventory = source.model_copy(
        update={"component_pin_numbers": {"U1": ("2", "3", "4")}}
    )
    connector_control = spi_connector_signal_on_named_rail_netlist(rail_name="SPI2_SCK")
    connector_unsupported_function = connector_control.model_copy(
        update={"pin_functions": {**connector_control.pin_functions, "J1.1": "SPI2_TX"}}
    )
    non_spi_signal = source.model_copy(
        update={"pin_functions": {**source.pin_functions, "U1.1": "GPIO1"}}
    )

    for control in (
        source,
        unsupported_function,
        incomplete_inventory,
        connector_control,
        connector_unsupported_function,
        non_spi_signal,
    ):
        assert not any(item.rule_id == RULE_ID for item in _report(control).findings)


def test_dnp_open_ambiguous_and_duplicate_pin_metadata_are_skipped() -> None:
    source = spi_signal_on_named_rail_netlist()
    dnp = source.model_copy(update={"dnp_components": ("U1",)})
    open_pin = source.model_copy(update={"nets": {"SPI1_MOSI": ("U1.2",)}})
    ambiguous = source.model_copy(update={"nets": {**source.nets, "0V": ("U1.1",)}})
    incomplete_functions = source.model_copy(
        update={"pin_functions": {"U1.1": "SPI1_SCK", "u1.1": "SPI1_MOSI"}}
    )

    for control in (dnp, open_pin, ambiguous, incomplete_functions):
        assert not any(item.rule_id == RULE_ID for item in _report(control).findings)

    connector = spi_connector_signal_on_named_rail_netlist()
    connector_dnp = connector.model_copy(update={"dnp_components": ("J1",)})
    connector_open = connector.model_copy(update={"nets": {"SPI2_MOSI": ("J1.2",)}})
    connector_ambiguous = connector.model_copy(update={"nets": {"GND": ("J1.1",), "0V": ("J1.1",)}})
    connector_incomplete_inventory = spi_connector_signal_on_named_rail_netlist(
        pin="J1.4"
    ).model_copy(update={"component_pin_numbers": {"J1": ("1", "2", "3")}})

    for control in (
        connector_dnp,
        connector_open,
        connector_ambiguous,
        connector_incomplete_inventory,
    ):
        assert not any(item.rule_id == RULE_ID for item in _report(control).findings)


def test_chip_select_rail_strap_can_be_disabled_or_ignored_exactly() -> None:
    source = spi_signal_on_named_rail_netlist(rail_name="+3V3", pin="U1.4")
    review = _report(source)
    finding = next(item for item in review.findings if item.rule_id == RULE_ID)
    off = _report(
        source,
        DesignLintPolicy(
            rules=(DesignLintRuleOverride(rule_id=RULE_ID, mode="off", reason="test policy"),)
        ),
    )
    blocked = _report(
        source,
        DesignLintPolicy(
            rules=(DesignLintRuleOverride(rule_id=RULE_ID, mode="block", reason="test policy"),)
        ),
    )
    ignored = _report(
        source,
        DesignLintPolicy(
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=finding.fingerprint,
                    reason="This chip select is intentionally strapped inactive",
                ),
            )
        ),
    )

    assert finding.subject.startswith("U1.4: SPI1_NSS")
    assert "intentional rail strap" in finding.message
    assert blocked.status == "FAIL"
    assert next(item for item in off.findings if item.rule_id == RULE_ID).disposition == "RULE_OFF"
    assert (
        next(item for item in ignored.findings if item.rule_id == RULE_ID).disposition == "IGNORED"
    )


def test_mapping_order_is_stable_and_repaired_assignment_clears_review() -> None:
    fault = spi_signal_on_named_rail_netlist()
    reordered = fault.model_copy(
        update={
            "nets": dict(reversed(tuple(fault.nets.items()))),
            "pin_functions": dict(reversed(tuple(fault.pin_functions.items()))),
        }
    )
    repaired = fault.model_copy(
        update={
            "nets": {"SPI1_SCK": ("U1.1",), **{k: v for k, v in fault.nets.items() if k != "GND"}}
        }
    )
    findings = tuple(item for item in _report(fault).findings if item.rule_id == RULE_ID)
    reordered_findings = tuple(
        item for item in _report(reordered).findings if item.rule_id == RULE_ID
    )

    assert tuple(item.model_dump() for item in findings) == tuple(
        item.model_dump() for item in reordered_findings
    )
    assert not any(item.rule_id == RULE_ID for item in _report(repaired).findings)

    connector_fault = spi_connector_signal_on_named_rail_netlist()
    connector_reordered = connector_fault.model_copy(
        update={
            "nets": dict(reversed(tuple(connector_fault.nets.items()))),
            "pin_functions": dict(reversed(tuple(connector_fault.pin_functions.items()))),
        }
    )
    connector_repaired = spi_connector_signal_on_named_rail_netlist(rail_name="SPI2_SCK")
    connector_findings = tuple(
        item for item in _report(connector_fault).findings if item.rule_id == RULE_ID
    )
    connector_reordered_findings = tuple(
        item for item in _report(connector_reordered).findings if item.rule_id == RULE_ID
    )

    assert tuple(item.model_dump() for item in connector_findings) == tuple(
        item.model_dump() for item in connector_reordered_findings
    )
    assert not any(item.rule_id == RULE_ID for item in _report(connector_repaired).findings)


def test_exact_global_com_context_reviews_spi_signal_and_rejects_stale_context() -> None:
    observed = spi_signal_on_named_rail_netlist(rail_name="COM", pin="U1.1")
    netlist_sha256 = "a" * 64
    fault_context = fixture_power_symbol_context(
        "spi-com-global-power-symbol",
        "fault.kicad_sch",
        netlist_sha256=netlist_sha256,
    )
    control_context = fixture_power_symbol_context(
        "spi-com-global-power-symbol",
        "control.kicad_sch",
        netlist_sha256=netlist_sha256,
    )

    assert not any(item.rule_id == RULE_ID for item in _report(observed).findings)
    with pytest.raises(ValueError, match="current native netlist"):
        spi_signal_on_named_rail_candidates(
            observed,
            fault_context,
            netlist_sha256="b" * 64,
        )

    reports = tuple(
        evaluate_request(
            DesignLintEvaluationRequest(
                project_id="synthetic-spi-com-power-symbol",
                coach=coach(observed, netlist_sha256=netlist_sha256),
                policy=DesignLintPolicy(),
                component_map_coverage=ComponentMapCoverageInputs(),
                schematic_power_symbols=context,
            )
        )
        for context in (fault_context, control_context)
    )
    fault_findings = tuple(item for item in reports[0].findings if item.rule_id == RULE_ID)
    assert tuple(item.subject for item in fault_findings) == (
        "U1.1: SPI1_SCK on return-like net COM",
    )
    assert fault_findings[0].evidence["contextual_power_symbol_name"] == ("COM",)
    assert not any(item.rule_id == RULE_ID for item in reports[1].findings)
