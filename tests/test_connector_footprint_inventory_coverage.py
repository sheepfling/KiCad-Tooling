"""Connector-inventory coverage from native footprint-library identity."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate, source_matched_connector_pin_evidence
from kicad_tooling.hwrepo.connector_identity import connector_candidate_references
from kicad_tooling.hwrepo.connector_inventory_scope import (
    footprint_only_connector_inventory_entries,
)
from kicad_tooling.hwrepo.design_lint import evaluate as evaluate_design_lint
from kicad_tooling.hwrepo.design_lint import text_report
from kicad_tooling.hwrepo.models import (
    ComponentContract,
    ConnectorInterfaceReview,
    ContractCoachReport,
    DesignLintPolicy,
    InterfacePin,
    InterfaceRecord,
    NetlistContract,
)
from tests.design_lint_fixtures.connector_coverage import inventory_review

pytestmark = [
    pytest.mark.connector_lint,
    pytest.mark.design_lint,
]


def test_connector_footprint_library_discovers_custom_symbol_inventory_only() -> None:
    observed = NetlistContract(
        components={
            "A7": ComponentContract(
                value="Synthetic external port",
                footprint="Connector_USB:USB_C_Receptacle_USB2.0_16P",
            ),
            "B4": ComponentContract(
                value="Synthetic board header",
                footprint="connector_pinheader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
            ),
            "TP1": ComponentContract(
                value="Synthetic test pad",
                footprint="TestPoint:TestPoint_Pad_D1.0mm",
            ),
            "R1": ComponentContract(value="10k", footprint="Device:R_0603_1608Metric"),
        },
        nets={"DATA": ("A7.1",)},
        component_symbols={
            "A7": "Vendor:CustomPort",
            "B4": "Vendor:CustomHeader",
            "TP1": "Vendor:TestPad",
            "R1": "Device:R",
        },
        component_pin_numbers={
            "A7": ("1", "2"),
            "B4": ("1", "2"),
            "TP1": ("1",),
            "R1": ("1", "2"),
        },
        pin_functions={"A7.1": "DATA", "A7.2": "Pin_2"},
    )

    # The footprint clue belongs to inventory coverage; global electrical
    # connector heuristics keep their existing reference/symbol boundary.
    assert connector_candidate_references(observed) == ()
    coverage = evaluate(observed, (), (), inventory_review=inventory_review())

    assert coverage.status == "UNDECLARED"
    assert tuple(entry.reference for entry in coverage.entries) == ("A7", "B4")
    assert tuple(entry.status for entry in coverage.entries) == ("UNDECLARED", "UNDECLARED")
    assert coverage.entries[0].footprint_candidate_evidence is not None
    assert coverage.entries[0].footprint_candidate_evidence.model_dump() == {
        "library": "Connector_USB",
        "footprint": "USB_C_Receptacle_USB2.0_16P",
    }
    reordered = observed.model_copy(
        update={"components": dict(reversed(tuple(observed.components.items())))}
    )
    assert evaluate(reordered, (), (), inventory_review=inventory_review()) == coverage
    report = evaluate_design_lint(
        "synthetic-footprint-connector",
        ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic-footprint-connector",
            observed=observed,
        ),
        DesignLintPolicy(),
        connector_coverage=coverage,
    )
    assert "Candidate footprint: Connector_USB:USB_C_Receptacle_USB2.0_16P" in text_report(report)


def test_review_only_footprint_families_need_explicit_inventory_disposition() -> None:
    observed = NetlistContract(
        components={
            "BAT1": ComponentContract(
                value="Synthetic battery holder",
                footprint="Battery:BatteryHolder_Keystone_3034_1x20mm",
            ),
            "DS1": ComponentContract(
                value="Synthetic display module",
                footprint="Display:AG12864E",
            ),
            "JP1": ComponentContract(
                value="Synthetic solder jumper",
                footprint="Jumper:SolderJumper-2_P1.3mm_Bridged_Pad1.0x1.5mm",
            ),
            "TP1": ComponentContract(
                value="Synthetic test pad",
                footprint="TestPoint:TestPoint_Pad_D1.0mm",
            ),
            "U1": ComponentContract(
                value="Synthetic IC socket",
                footprint=(
                    "Socket:DIP_Socket-14_W4.3mm_W5.08mm_W7.62mm_W10.16mm_"
                    "W10.9mm_3M_214-3339-00-0602J"
                ),
            ),
            "R1": ComponentContract(value="10k", footprint="Device:R_0603_1608Metric"),
            "C1": ComponentContract(value="Synthetic part", footprint="Vendor:Connector_USB"),
            "TP2": ComponentContract(
                value="Synthetic test pad alias",
                footprint="Connector_TestPoint:TestPoint_Pad_D1.0mm",
            ),
        },
        nets={},
        component_symbols={
            "TP1": "Vendor:TestPad",
            "TP2": "Vendor:TestPadAlias",
            "BAT1": "Device:Battery_Cell",
            "DS1": "Display:AG12864E",
            "JP1": "Jumper:SolderJumper_2_Open",
            "U1": "Package_DIP:DIP-14_W7.62mm",
            "R1": "Device:R",
            "C1": "Vendor:ConnectorNamedPart",
        },
        component_pin_numbers={
            "BAT1": ("1", "2"),
            "DS1": ("1", "2"),
            "JP1": ("1", "2"),
            "U1": ("1", "2"),
        },
    )

    assert connector_candidate_references(observed) == ()
    coverage = evaluate(
        observed,
        (),
        (),
        inventory_review=inventory_review(),
    )

    assert coverage.status == "UNDECLARED"
    assert tuple(entry.reference for entry in coverage.entries) == ("BAT1", "DS1", "JP1", "U1")
    assert tuple(entry.status for entry in coverage.entries) == ("UNDECLARED",) * 4
    assert tuple(
        entry.footprint_candidate_evidence.library
        for entry in coverage.entries
        if entry.footprint_candidate_evidence is not None
    ) == ("Battery", "Display", "Jumper", "Socket")
    source_bound_coverage = evaluate(
        observed,
        (),
        (),
        inventory_review=inventory_review(),
        netlist_sha256="a" * 64,
        project_manifest_sha256="b" * 64,
    )
    assert (
        footprint_only_connector_inventory_entries(
            observed,
            source_bound_coverage,
            netlist_sha256="a" * 64,
        )
        == ()
    )
    report = evaluate_design_lint(
        "synthetic-contact-footprint-review",
        ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic-contact-footprint-review",
            observed=observed,
        ),
        DesignLintPolicy(),
        connector_coverage=coverage,
    )
    assert report.status == "REVIEW"
    assert any("not-applicable decision" in action for action in report.next_actions)


def test_reviewed_contact_footprints_accept_exact_interface_or_not_applicable_decisions() -> None:
    references = ("BAT1", "DS1", "JP1", "U1")
    footprints = {
        "BAT1": "Battery:BatteryHolder_Keystone_3034_1x20mm",
        "DS1": "Display:AG12864E",
        "JP1": "Jumper:SolderJumper-2_P1.3mm_Bridged_Pad1.0x1.5mm",
        "U1": "Socket:DIP_Socket-14_W4.3mm_W5.08mm_W7.62mm_W10.16mm_W10.9mm_3M_214-3339-00-0602J",
    }
    observed = NetlistContract(
        components={
            reference: ComponentContract(
                value=f"Synthetic {reference}", footprint=footprints[reference]
            )
            for reference in references
        },
        nets={f"{reference}_1": (f"{reference}.1",) for reference in references}
        | {f"{reference}_2": (f"{reference}.2",) for reference in references},
        component_symbols={reference: f"Vendor:{reference}" for reference in references},
        component_pin_numbers={reference: ("1", "2") for reference in references},
        pin_functions={
            f"{reference}.{pin}": f"Pin_{pin}" for reference in references for pin in ("1", "2")
        },
    )
    interface = InterfaceRecord(
        id="battery-contacts",
        revision="synthetic-1",
        pins=(
            InterfacePin(
                number="1",
                signal="positive",
                role="supply",
                direction="passive",
                voltage_domain="battery",
                mating="load-positive",
                orientation="straight",
                mechanical_clearance="synthetic",
            ),
            InterfacePin(
                number="2",
                signal="negative",
                role="return",
                direction="passive",
                voltage_domain="battery",
                mating="load-return",
                orientation="straight",
                mechanical_clearance="synthetic",
            ),
        ),
    )
    reviews = (
        ConnectorInterfaceReview(
            reference="BAT1",
            disposition="interface",
            basis="Synthetic battery holder reviewed as an external power interface",
            interface_id=interface.id,
            pin_map={"1": "1", "2": "2"},
        ),
        *(
            ConnectorInterfaceReview(
                reference=reference,
                disposition="not_applicable",
                basis=f"Synthetic {reference} reviewed as an internal component",
            )
            for reference in ("DS1", "JP1", "U1")
        ),
    )
    netlist_sha256 = "a" * 64
    coverage = evaluate(
        observed,
        (interface.id,),
        reviews,
        interfaces={interface.id: interface},
        interface_catalog_path="catalog/interfaces.json",
        interface_catalog_sha256="c" * 64,
        inventory_review=inventory_review(),
        netlist_sha256=netlist_sha256,
        project_manifest_sha256="b" * 64,
    )

    assert connector_candidate_references(observed) == ()
    assert coverage.status == "COMPLETE"
    assert tuple(entry.reference for entry in coverage.entries) == references
    assert tuple(entry.status for entry in coverage.entries) == (
        "COVERED",
        "NOT_APPLICABLE",
        "NOT_APPLICABLE",
        "NOT_APPLICABLE",
    )
    assert set(coverage.entries[0].interface_pin_map) == {"1", "2"}
    assert set(source_matched_connector_pin_evidence(observed, coverage)) == {
        "BAT1.1",
        "BAT1.2",
    }
    assert (
        footprint_only_connector_inventory_entries(
            observed,
            coverage,
            netlist_sha256=netlist_sha256,
        )
        == ()
    )


def test_footprint_candidate_accepts_project_authored_not_applicable_review() -> None:
    observed = NetlistContract(
        components={
            "A7": ComponentContract(
                value="Synthetic local fixture header",
                footprint="Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
            )
        },
        nets={},
        component_symbols={"A7": "Vendor:FixtureHeader"},
    )
    review = ConnectorInterfaceReview(
        reference="A7",
        disposition="not_applicable",
        basis="Synthetic local fixture header is not an external interface",
    )

    coverage = evaluate(
        observed,
        (),
        (review,),
        inventory_review=inventory_review(),
    )

    assert coverage.status == "COMPLETE"
    assert coverage.entries[0].reference == "A7"
    assert coverage.entries[0].status == "NOT_APPLICABLE"
    assert coverage.entries[0].footprint_candidate_evidence is not None


def test_terminal_block_footprints_expand_inventory_coverage_with_testpoint_controls() -> None:
    observed = NetlistContract(
        components={
            "A8": ComponentContract(
                value="Synthetic bare terminal block",
                footprint="TerminalBlock:TerminalBlock_MaiXu_MX126-5.0-02P_1x02_P5.00mm",
            ),
            "B9": ComponentContract(
                value="Synthetic Phoenix terminal block",
                footprint=(
                    "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2_1x02_P5.00mm_Horizontal"
                ),
            ),
            "R1": ComponentContract(value="10k", footprint="Device:R_0603_1608Metric"),
            "TP1": ComponentContract(
                value="Synthetic test pad",
                footprint="TestPoint:TestPoint_Pad_D1.0mm",
            ),
            "TP2": ComponentContract(
                value="Synthetic connector test-point alias",
                footprint="Connector_TestPoint:TestPoint_Pad_D1.0mm",
            ),
            "TP3": ComponentContract(
                value="Synthetic terminal-block test-point alias",
                footprint="TerminalBlock_TestPoint:TestPoint_Pad_D1.0mm",
            ),
        },
        nets={},
        component_symbols={
            "A8": "Vendor:TerminalPort",
            "B9": "Vendor:TerminalPort",
            "R1": "Device:R",
            "TP1": "Vendor:TestPad",
            "TP2": "Vendor:TestPad",
            "TP3": "Vendor:TestPad",
        },
    )

    assert connector_candidate_references(observed) == ()
    coverage = evaluate(observed, (), (), inventory_review=inventory_review())

    assert coverage.status == "UNDECLARED"
    assert tuple(entry.reference for entry in coverage.entries) == ("A8", "B9")
    assert tuple(
        entry.footprint_candidate_evidence.model_dump()
        for entry in coverage.entries
        if entry.footprint_candidate_evidence is not None
    ) == (
        {
            "library": "TerminalBlock",
            "footprint": "TerminalBlock_MaiXu_MX126-5.0-02P_1x02_P5.00mm",
        },
        {
            "library": "TerminalBlock_Phoenix",
            "footprint": "TerminalBlock_Phoenix_MKDS-1,5-2_1x02_P5.00mm_Horizontal",
        },
    )
    reordered = observed.model_copy(
        update={"components": dict(reversed(tuple(observed.components.items())))}
    )
    assert evaluate(reordered, (), (), inventory_review=inventory_review()) == coverage
