"""Strict connector coverage requires explicitly complete native symbols."""

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate, source_matched_connector_pin_evidence
from kicad_tooling.hwrepo.connector_coverage_models import (
    ConnectorCoverageReport,
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
)
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from tests.design_lint_fixtures.connector_coverage import interface_record, observed_connector

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.evidence_lint]


def _coverage(observed: NetlistContract, strict: bool) -> ConnectorCoverageReport:
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic pinout",
        interface_id="debug-port",
        pin_map={"1": "1", "2": "2"},
        unlisted_pin_reasons={"3": "Synthetic mechanical contact"},
    )
    return evaluate(
        observed,
        ("debug-port",),
        (review,),
        interfaces={"debug-port": interface_record()},
        interface_catalog_sha256="9" * 64,
        inventory_review=ConnectorInventoryReview(
            basis="Synthetic inventory", require_complete_native_symbols=strict
        ),
    )


def test_strict_native_inventory_and_legacy_control() -> None:
    observed = observed_connector().model_copy(
        update={
            "components": {"J1": ComponentContract(value="Synthetic connector", footprint="")},
        }
    )
    strict = _coverage(observed, True)
    assert strict.status == "INCOMPLETE"
    assert not source_matched_connector_pin_evidence(observed, strict)
    assert _coverage(observed, False).status == "COMPLETE"
    complete = observed.model_copy(
        update={
            "complete_symbol_inventories": ("J1",),
            "unconnected_nets": {"open": ("J1.2", "J1.3")},
        }
    )
    report = _coverage(complete, True)
    assert report.status == "COMPLETE"
    assert source_matched_connector_pin_evidence(complete, report)
    assert not source_matched_connector_pin_evidence(observed, report)


def test_strict_inventory_requirement_survives_report_serialization() -> None:
    observed = observed_connector().model_copy(
        update={
            "components": {"J1": ComponentContract(value="Synthetic connector", footprint="")},
            "complete_symbol_inventories": ("J1",),
            "unconnected_nets": {"open": ("J1.2", "J1.3")},
        }
    )
    report = _coverage(observed, True)
    restored = type(report).model_validate_json(report.model_dump_json())
    assert restored.require_complete_native_symbols
    incomplete = observed.model_copy(update={"complete_symbol_inventories": ()})
    assert not source_matched_connector_pin_evidence(incomplete, restored)


@pytest.mark.parametrize("extra_open", (False, True))
def test_strict_inventory_rejects_outside_native_pin_states(extra_open: bool) -> None:
    observed = observed_connector().model_copy(
        update={
            "components": {"J1": ComponentContract(value="Synthetic connector", footprint="")},
            "complete_symbol_inventories": ("J1",),
            "unconnected_nets": {"open": ("J1.2", "J1.3")},
        }
    )
    report = _coverage(observed, True)
    assert report.status == "COMPLETE"
    change = (
        {"unconnected_nets": {"open": ("J1.2", "J1.3", "J1.4")}}
        if extra_open
        else {"nets": {**observed.nets, "EXTRA": ("J1.4",)}}
    )
    faulty = observed.model_copy(update=change)
    result = _coverage(faulty, True)
    assert result.status == "INCOMPLETE"
    assert any("exceed the symbol inventory" in issue for issue in result.entries[0].issues)
    assert not source_matched_connector_pin_evidence(faulty, report)


@pytest.mark.parametrize("field", ("pin_functions", "pin_electrical_types"))
def test_strict_inventory_rejects_metadata_for_absent_pins(field: str) -> None:
    observed = observed_connector().model_copy(
        update={
            "components": {"J1": ComponentContract(value="Synthetic connector", footprint="")},
            "complete_symbol_inventories": ("J1",),
            "unconnected_nets": {"open": ("J1.2", "J1.3")},
        }
    )
    report = _coverage(observed, True)
    assert report.status == "COMPLETE"
    metadata = dict(
        observed.pin_functions if field == "pin_functions" else observed.pin_electrical_types
    )
    metadata["J1.4"] = "input"
    faulty = observed.model_copy(update={field: metadata})
    result = _coverage(faulty, True)
    assert result.status == "INCOMPLETE"
    assert any(
        "evidence exceeds the symbol inventory" in issue for issue in result.entries[0].issues
    )
    assert not source_matched_connector_pin_evidence(faulty, report)
