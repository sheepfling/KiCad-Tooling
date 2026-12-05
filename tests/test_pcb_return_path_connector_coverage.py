"""Mapped connector return roles must be covered by PCB path requirements."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.connector_coverage_models import (
    ConnectorCoverageEntry,
    ConnectorCoverageReport,
    ConnectorMappedPinEvidence,
)
from kicad_tooling.hwrepo.electrical_report_models import (
    BoundElectricalInputs,
    ElectricalInputDigest,
)
from kicad_tooling.hwrepo.netlist_contract_models import (
    ComponentContract,
    NetlistContract,
)
from kicad_tooling.hwrepo.pcb_return_path_coverage import (
    pcb_return_path_connector_coverage_check,
)
from kicad_tooling.hwrepo.pcb_return_path_models import (
    PcbReturnDomainRequirement,
    PcbReturnEndpointRequirement,
    PcbReturnPathsAnalysis,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.return_path_lint,
]

_CATALOG_PATH = "catalog/interfaces.json"
_CATALOG_SHA256 = "a" * 64


def _mapped_pin(
    reference: str,
    number: str,
    net: str | None,
    *,
    unconnected_reason: str | None = None,
) -> ConnectorMappedPinEvidence:
    return ConnectorMappedPinEvidence(
        interface_pin_number=f"IF-{reference}-{number}",
        interface_signal="GND",
        component_pin=f"{reference}.{number}",
        role="return",
        direction="passive",
        voltage_domain="return",
        symbol_function="GND",
        unconnected_reason=unconnected_reason,
        nets=() if net is None else (net,),
    )


def _observed(*, split: bool = False) -> NetlistContract:
    pins = {"J1": ("7", "9"), "J2": ("7",)}
    components = {
        reference: ComponentContract(value="Synthetic DB9", footprint="Synthetic:DB9")
        for reference in pins
    }
    components.update(
        {
            "R1": ComponentContract(value="0R", footprint="Synthetic:Resistor"),
            "R2": ComponentContract(value="0R", footprint="Synthetic:Resistor"),
        }
    )
    return NetlistContract(
        components=components,
        nets=(
            {
                "USB_GND": ("J1.7", "R1.1"),
                "UART_GND": ("J2.7", "R2.1"),
            }
            if split
            else {"0V_PWM": ("J1.7", "J2.7", "R1.1", "R2.1")}
        ),
        component_symbols={
            **{reference: "Synthetic:DB9" for reference in pins},
            "R1": "Synthetic:Resistor",
            "R2": "Synthetic:Resistor",
        },
        pin_functions={
            "J1.7": "GND",
            "J1.9": "GND",
            "J2.7": "GND",
            "R1.1": "A",
            "R2.1": "A",
        },
        component_pin_numbers={
            **pins,
            "R1": ("1",),
            "R2": ("1",),
        },
    )


def _coverage(*, split: bool = False, include_second: bool = True) -> ConnectorCoverageReport:
    entries = [
        ConnectorCoverageEntry(
            reference="J1",
            status="COVERED",
            interface_id="synthetic-db9",
            basis="Synthetic approved connector pinout",
            interface_pin_map={"IF-J1-7": "7", "IF-J1-9": "9"},
            mapped_pins=(
                _mapped_pin("J1", "7", "USB_GND" if split else "0V_PWM"),
                _mapped_pin("J1", "9", None, unconnected_reason="Synthetic unused contact"),
            ),
        ),
    ]
    if include_second:
        entries.append(
            ConnectorCoverageEntry(
                reference="J2",
                status="COVERED",
                interface_id="synthetic-db9",
                basis="Synthetic approved connector pinout",
                interface_pin_map={"IF-J2-7": "7"},
                mapped_pins=(_mapped_pin("J2", "7", "UART_GND" if split else "0V_PWM"),),
            )
        )
    return ConnectorCoverageReport(
        status="COMPLETE",
        scope="Synthetic reviewed connector inventory",
        inventory_review_basis="All synthetic connector references are accounted for",
        interface_catalog_path=_CATALOG_PATH,
        interface_catalog_sha256=_CATALOG_SHA256,
        entries=tuple(entries),
    )


def _inputs() -> BoundElectricalInputs:
    return BoundElectricalInputs(
        entries=(
            ElectricalInputDigest(
                source_path=_CATALOG_PATH,
                source_sha256=_CATALOG_SHA256,
                roles=("connector-interface-catalog",),
            ),
        )
    )


def _requirement(*, split: bool = False, omit_second: bool = False) -> PcbReturnPathsAnalysis:
    if split:
        domains = (
            PcbReturnDomainRequirement(
                id="usb-return",
                basis="Synthetic USB connector return requirement",
                topology="direct",
                endpoints=(
                    PcbReturnEndpointRequirement(
                        pad="J1.7", net="USB_GND", footprint="Synthetic:DB9"
                    ),
                    PcbReturnEndpointRequirement(
                        pad="R1.1", net="USB_GND", footprint="Synthetic:Resistor"
                    ),
                ),
            ),
            PcbReturnDomainRequirement(
                id="uart-return",
                basis="Synthetic serial connector return requirement",
                topology="direct",
                endpoints=(
                    PcbReturnEndpointRequirement(
                        pad="J2.7", net="UART_GND", footprint="Synthetic:DB9"
                    ),
                    PcbReturnEndpointRequirement(
                        pad="R2.1", net="UART_GND", footprint="Synthetic:Resistor"
                    ),
                ),
            ),
        )
    else:
        endpoints = (
            PcbReturnEndpointRequirement(pad="J1.7", net="0V_PWM", footprint="Synthetic:DB9"),
            PcbReturnEndpointRequirement(pad="R1.1", net="0V_PWM", footprint="Synthetic:Resistor"),
        )
        if not omit_second:
            endpoints = (
                *endpoints,
                PcbReturnEndpointRequirement(pad="J2.7", net="0V_PWM", footprint="Synthetic:DB9"),
            )
        domains = (
            PcbReturnDomainRequirement(
                id="synthetic-return",
                basis="Synthetic authored PCB return domain",
                topology="direct",
                endpoints=endpoints,
            ),
        )
    return PcbReturnPathsAnalysis(
        basis="Synthetic independently reviewed PCB return requirements",
        domains=domains,
    )


def test_contract_requires_every_mapped_connected_return_pin() -> None:
    check = pcb_return_path_connector_coverage_check(
        _requirement(omit_second=True), _observed(), _coverage(), _inputs()
    )

    assert check.status == "NOT_CONFIGURED"
    assert "J2.7" in check.detail
    assert "requirements-coverage gap" in check.detail


def test_separate_authored_return_domains_are_accepted_without_commoning() -> None:
    check = pcb_return_path_connector_coverage_check(
        _requirement(split=True), _observed(split=True), _coverage(split=True), _inputs()
    )

    assert check.status == "PASS"
    assert "all 2 source-matched connected" in check.detail
    assert "no common-net requirement is inferred" in check.detail


def test_explicitly_unconnected_return_contact_needs_no_copper_endpoint() -> None:
    check = pcb_return_path_connector_coverage_check(
        _requirement(), _observed(), _coverage(), _inputs()
    )

    assert check.status == "PASS"
    assert "1 mapped return contacts have explicit unconnected reasons" in check.detail


def test_incomplete_connector_inventory_stays_a_coverage_gap() -> None:
    coverage = _coverage().model_copy(update={"status": "UNDECLARED"})
    check = pcb_return_path_connector_coverage_check(
        _requirement(), _observed(), coverage, _inputs()
    )

    assert check.status == "NOT_CONFIGURED"
    assert "inventory status is UNDECLARED" in check.detail


def test_connector_catalog_must_match_the_electrical_input_binding() -> None:
    inputs = BoundElectricalInputs(entries=())
    check = pcb_return_path_connector_coverage_check(
        _requirement(), _observed(), _coverage(), inputs
    )

    assert check.status == "NOT_RUN"
    assert "not source-bound" in check.detail


def test_connector_return_net_must_match_current_source_netlist() -> None:
    coverage = _coverage()
    first = coverage.entries[0]
    stale_pin = first.mapped_pins[0].model_copy(update={"nets": ("STALE_GND",)})
    stale_entry = first.model_copy(update={"mapped_pins": (stale_pin, *first.mapped_pins[1:])})
    stale_coverage = coverage.model_copy(update={"entries": (stale_entry, *coverage.entries[1:])})

    check = pcb_return_path_connector_coverage_check(
        _requirement(), _observed(), stale_coverage, _inputs()
    )

    assert check.status == "NOT_CONFIGURED"
    assert "J1.7 (stale or unmatched pin evidence)" in check.detail
