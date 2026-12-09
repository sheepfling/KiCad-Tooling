"""Review bounded native I2C address-like pins omitted from a project map."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.i2c_address_pin_coverage import unmapped_i2c_address_pins
from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintRuleOverride,
    I2cAddressBitRequirement,
)
from tests.design_lint_fixtures.i2c_addresses import (
    _NETLIST_HASH,
    address_map,
    address_netlist,
    coach,
    responder,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.design_lint_rule(rule_id="bus.i2c_unmapped_address_pin"),
]

RULE_ID = "bus.i2c_unmapped_address_pin"


def _unmapped_address_pin_case(
    function: str = "A1",
    *,
    address: int | None = 0x50,
    strap: bool = True,
):
    specification = address_map(responder("U1", address=address, strap=strap))
    observed = address_netlist(
        specification,
        extra_pins={"U1": (("4", function, "+3V3"),)},
    )
    report = evaluate(
        "synthetic-i2c-address-pin-map",
        coach(observed),
        DesignLintPolicy(i2c_address_map=specification),
    )
    return specification, observed, report


def test_unmapped_native_address_pin_function_prompts_review() -> None:
    _specification, _observed, report = _unmapped_address_pin_case()

    (finding,) = [item for item in report.findings if item.rule_id == RULE_ID]

    assert report.i2c_address_coverage.status == "COMPLETE"
    assert report.status == "REVIEW"
    assert finding.subject == "U1.4: address-pin map coverage"
    assert finding.disposition == "OPEN"
    assert finding.evidence["function"] == ("A1",)
    assert finding.evidence["assigned_nets"] == ("+3V3",)
    assert finding.evidence["native_netlist_sha256"] == (_NETLIST_HASH,)
    assert "does not establish" in finding.message


@pytest.mark.parametrize("function", ("A1", "ADDR1", "SA0", "I2C_ADDR", "A1 / SDO"))
def test_bounded_address_pin_aliases_are_reviewed(function: str) -> None:
    _specification, _observed, report = _unmapped_address_pin_case(function)

    findings = [item for item in report.findings if item.rule_id == RULE_ID]

    assert len(findings) == 1
    assert findings[0].evidence["function"] == (function,)


@pytest.mark.parametrize("address", (0x50, None), ids=("fixed", "dynamic"))
def test_fixed_or_dynamic_map_with_unmapped_native_address_pin_prompts_review(
    address: int | None,
) -> None:
    _specification, _observed, report = _unmapped_address_pin_case(
        "A0",
        address=address,
        strap=False,
    )

    findings = [item for item in report.findings if item.rule_id == RULE_ID]

    assert len(findings) == 1
    assert report.i2c_address_coverage.entries[0].status in {"COMPLETE", "DYNAMIC"}
    assert findings[0].evidence["function"] == ("A0",)


def test_completely_mapped_address_bits_are_quiet() -> None:
    initial = address_map(responder("U1", address=0x52))
    segment = initial.segments[0]
    responder_requirement = segment.responders[0].model_copy(
        update={
            "address_bits": (
                *segment.responders[0].address_bits,
                I2cAddressBitRequirement(
                    bit=1,
                    pin="U1.4",
                    function="A1",
                    low_net="GND",
                    high_net="+3V3",
                ),
            )
        }
    )
    specification = initial.model_copy(
        update={"segments": (segment.model_copy(update={"responders": (responder_requirement,)}),)}
    )
    observed = address_netlist(
        specification,
        strap_values={"U1": 2},
    )
    report = evaluate(
        "synthetic-i2c-address-pin-map",
        coach(observed),
        DesignLintPolicy(i2c_address_map=specification),
    )

    assert report.i2c_address_coverage.entries[0].observed_address == 0x52
    assert RULE_ID not in {item.rule_id for item in report.findings}


@pytest.mark.parametrize("function", ("AIN0", "GPIO2", "SDA", "ADDRESS_ALERT"))
def test_non_address_functions_are_controls(function: str) -> None:
    _specification, _observed, report = _unmapped_address_pin_case(function)

    assert RULE_ID not in {item.rule_id for item in report.findings}


def test_dnp_or_stale_symbol_evidence_does_not_prompt() -> None:
    specification = address_map(responder("U1", address=0x50))
    dnp_report = evaluate(
        "synthetic-i2c-address-pin-map",
        coach(
            address_netlist(
                specification,
                extra_pins={"U1": (("4", "A1", "+3V3"),)},
                dnp=("U1",),
            )
        ),
        DesignLintPolicy(i2c_address_map=specification),
    )
    stale_report = evaluate(
        "synthetic-i2c-address-pin-map",
        coach(
            address_netlist(
                specification,
                extra_pins={"U1": (("4", "A1", "+3V3"),)},
                symbol_overrides={"U1": "Synthetic:Different"},
            )
        ),
        DesignLintPolicy(i2c_address_map=specification),
    )

    assert RULE_ID not in {item.rule_id for item in dnp_report.findings}
    assert RULE_ID not in {item.rule_id for item in stale_report.findings}


def test_policy_can_block_disable_or_ignore_exact_pin_evidence() -> None:
    specification, observed, report = _unmapped_address_pin_case()
    finding = next(item for item in report.findings if item.rule_id == RULE_ID)
    block = DesignLintRuleOverride(
        rule_id=RULE_ID,
        mode="block",
        reason="This project requires the reviewed map to cover address-like pins",
    )
    blocked = evaluate(
        "synthetic-i2c-address-pin-map",
        coach(observed),
        DesignLintPolicy(i2c_address_map=specification, rules=(block,)),
    )
    off = evaluate(
        "synthetic-i2c-address-pin-map",
        coach(observed),
        DesignLintPolicy(
            i2c_address_map=specification,
            rules=(block.model_copy(update={"mode": "off"}),),
        ),
    )
    ignored = evaluate(
        "synthetic-i2c-address-pin-map",
        coach(observed),
        DesignLintPolicy(
            i2c_address_map=specification,
            rules=(block,),
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=finding.fingerprint,
                    reason="Reviewed sensor function is not an address strap",
                ),
            ),
        ),
    )

    assert blocked.status == "FAIL"
    assert finding.rule_id in {item.rule_id for item in blocked.findings}
    off_finding = next(item for item in off.findings if item.rule_id == RULE_ID)
    assert off_finding.disposition == "RULE_OFF"
    ignored_finding = next(item for item in ignored.findings if item.rule_id == RULE_ID)
    assert ignored_finding.disposition == "IGNORED"


def test_address_pin_findings_are_stable_under_input_reordering() -> None:
    specification, observed, original = _unmapped_address_pin_case()
    reordered = observed.model_copy(
        update={
            "components": dict(reversed(tuple(observed.components.items()))),
            "nets": dict(reversed(tuple(observed.nets.items()))),
            "component_symbols": dict(reversed(tuple(observed.component_symbols.items()))),
            "pin_functions": dict(reversed(tuple(observed.pin_functions.items()))),
            "component_pin_numbers": dict(reversed(tuple(observed.component_pin_numbers.items()))),
        }
    )
    reordered_report = evaluate(
        "synthetic-i2c-address-pin-map",
        coach(reordered),
        DesignLintPolicy(i2c_address_map=specification),
    )
    original_finding = next(item for item in original.findings if item.rule_id == RULE_ID)
    reordered_finding = next(item for item in reordered_report.findings if item.rule_id == RULE_ID)

    assert (reordered_finding.fingerprint, reordered_finding.evidence) == (
        original_finding.fingerprint,
        original_finding.evidence,
    )


def test_blocked_or_unrequested_address_coverage_is_not_scanned() -> None:
    specification, observed, report = _unmapped_address_pin_case()
    blocked = report.i2c_address_coverage.model_copy(
        update={"status": "BLOCKED", "issue": "Synthetic stale native evidence"}
    )

    assert unmapped_i2c_address_pins(observed, specification, blocked) == ()
    assert unmapped_i2c_address_pins(observed, None, report.i2c_address_coverage) == ()
