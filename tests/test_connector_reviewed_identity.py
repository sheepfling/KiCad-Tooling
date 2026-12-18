"""Reviewed connector identity protects pinout mappings against substitution."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_coverage import evaluate, source_matched_connector_pin_evidence
from kicad_tooling.hwrepo.connector_coverage_models import ConnectorCoverageEntry
from kicad_tooling.hwrepo.models import ComponentContract, ConnectorInterfaceReview
from tests.design_lint_fixtures.connector_coverage import uart_header_interface, uart_peer_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.interface_lint]


@pytest.mark.parametrize("field", ("none", "symbol", "footprint", "part_id"))
def test_reviewed_connector_identity(field: str) -> None:
    base = uart_peer_netlist()
    observed = base.model_copy(
        update={
            "components": {
                "J1": ComponentContract(
                    value="Synthetic", footprint="Synthetic:Port", part_id="PART1"
                )
            },
        }
    )
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic pinout",
        interface_id="uart",
        pin_map={"1": "1", "2": "2", "3": "3"},
        expected_symbol="Wrong:Port" if field == "symbol" else "Connector_Generic:Conn_01x03",
        expected_footprint="Wrong:Port" if field == "footprint" else "Synthetic:Port",
        expected_part_id="WRONG" if field == "part_id" else "PART1",
    )
    report = evaluate(
        observed,
        ("uart",),
        (review,),
        {"uart": uart_header_interface("uart")},
        interface_catalog_sha256="a" * 64,
    )
    entry = next(item for item in report.entries if item.reference == "J1")
    assert (entry.status == "COVERED") == (field == "none")
    assert ("J1.3" in source_matched_connector_pin_evidence(observed, report)) == (field == "none")


def test_replay_rechecks_reviewed_footprint() -> None:
    base = uart_peer_netlist()
    component = ComponentContract(value="Synthetic", footprint="Synthetic:Port")
    observed = base.model_copy(update={"components": {"J1": component}})
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic pinout",
        interface_id="uart",
        pin_map={"1": "1", "2": "2", "3": "3"},
        expected_footprint="Synthetic:Port",
    )
    report = evaluate(
        observed,
        ("uart",),
        (review,),
        {"uart": uart_header_interface("uart")},
        interface_catalog_sha256="a" * 64,
    )
    assert "J1.3" in source_matched_connector_pin_evidence(observed, report)
    changed = observed.model_copy(
        update={"components": {"J1": component.model_copy(update={"footprint": "Synthetic:Other"})}}
    )
    assert "J1.3" not in source_matched_connector_pin_evidence(changed, report)


def test_excluded_connector_cannot_declare_identity_requirements() -> None:
    with pytest.raises(ValidationError):
        ConnectorInterfaceReview(
            reference="J1",
            disposition="not_applicable",
            basis="Synthetic exclusion",
            expected_part_id="PART1",
        )


def test_covered_report_rejects_conflicting_symbol_identity() -> None:
    with pytest.raises(ValidationError, match="symbol must match"):
        ConnectorCoverageEntry(
            reference="J1",
            status="COVERED",
            native_symbol="Synthetic:Port",
            expected_symbol="Synthetic:Other",
        )


@pytest.mark.parametrize(
    "expected,actual",
    (
        ({"expected_footprint": "Synthetic:Port"}, {"native_footprint": "Synthetic:Other"}),
        ({"expected_part_id": "PART1"}, {"native_part_id": "PART2"}),
    ),
)
def test_covered_report_rejects_conflicting_part_identity(
    expected: dict[str, str], actual: dict[str, str]
) -> None:
    with pytest.raises(ValidationError, match="must match the reviewed identity"):
        ConnectorCoverageEntry.model_validate(
            {"reference": "J1", "status": "COVERED", **expected, **actual}
        )


@pytest.mark.parametrize("expected", (None, "Synthetic:Port"))
def test_empty_native_footprint_is_unknown(expected: str | None) -> None:
    base = uart_peer_netlist()
    observed = base.model_copy(
        update={"components": {"J1": ComponentContract(value="Synthetic", footprint="")}}
    )
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic missing footprint",
        interface_id="uart",
        pin_map={"1": "1", "2": "2", "3": "3"},
        expected_footprint=expected,
    )
    report = evaluate(
        observed,
        ("uart",),
        (review,),
        {"uart": uart_header_interface("uart")},
        interface_catalog_sha256="a" * 64,
    )
    entry = next(item for item in report.entries if item.reference == "J1")
    assert entry.native_footprint is None
    assert (entry.status == "COVERED") == (expected is None)
    assert ("J1.1" in source_matched_connector_pin_evidence(observed, report)) == (expected is None)


@pytest.mark.parametrize("field", ("none", "function", "type", "missing"))
def test_reviewed_pin_metadata_and_replay(field: str) -> None:
    base = uart_peer_netlist()
    observed = base.model_copy(update={"pin_electrical_types": {"J1.1": "passive"}})
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic pin metadata",
        interface_id="uart",
        pin_map={"1": "1", "2": "2", "3": "3"},
        expected_pin_functions={"1": "WRONG" if field == "function" else "Pin_1"},
        expected_pin_electrical_types={"1": "input" if field == "type" else "passive"},
    )
    if field == "missing":
        observed = observed.model_copy(update={"pin_electrical_types": {}})
    report = evaluate(
        observed,
        ("uart",),
        (review,),
        {"uart": uart_header_interface("uart")},
        interface_catalog_sha256="a" * 64,
    )
    entry = next(item for item in report.entries if item.reference == "J1")
    assert (entry.status == "COVERED") == (field == "none")
    assert ("J1.1" in source_matched_connector_pin_evidence(observed, report)) == (field == "none")
    if field == "none":
        changed = observed.model_copy(
            update={"pin_functions": {**observed.pin_functions, "J1.1": "CHANGED"}}
        )
        assert "J1.1" not in source_matched_connector_pin_evidence(changed, report)
        changed = observed.model_copy(update={"pin_electrical_types": {"J1.1": "input"}})
        assert "J1.1" not in source_matched_connector_pin_evidence(changed, report)


def test_reviewed_metadata_must_name_mapped_component_pins() -> None:
    with pytest.raises(ValidationError, match="mapped component pins"):
        ConnectorInterfaceReview(
            reference="J1",
            disposition="interface",
            basis="Synthetic metadata",
            interface_id="uart",
            pin_map={"1": "4"},
            expected_pin_functions={"1": "TX"},
        )


def test_reviewed_pin_type_rejects_unknown_kicad_type() -> None:
    with pytest.raises(ValidationError):
        ConnectorInterfaceReview.model_validate(
            {
                "reference": "J1",
                "disposition": "interface",
                "basis": "Synthetic type",
                "interface_id": "uart",
                "pin_map": {"1": "1"},
                "expected_pin_electrical_types": {"1": "made_up"},
            }
        )


@pytest.mark.parametrize("reviewed_open", (False, True))
def test_connected_policy_rejects_no_connect_type_unless_reviewed_open(reviewed_open: bool) -> None:
    fields = {
        "reference": "J1",
        "disposition": "interface",
        "basis": "Synthetic type",
        "interface_id": "uart",
        "pin_map": {"1": "1"},
        "require_connected_mapped_contacts": True,
        "expected_pin_electrical_types": {"1": "no_connect"},
        "unconnected_pin_reasons": {"1": "Unused contact"} if reviewed_open else {},
    }
    if reviewed_open:
        assert ConnectorInterfaceReview.model_validate(fields).unconnected_pin_reasons
    else:
        with pytest.raises(ValidationError, match="reviewed no-connect type"):
            ConnectorInterfaceReview.model_validate(fields)
