"""Typed evidence retained by generic connector footprint-peer findings."""

from __future__ import annotations

from dataclasses import replace
from typing import cast

import pytest

from kicad_tooling.hwrepo.connector_footprint_peer_pin_types import (
    ConnectorFootprintPeerPinAllOpen,
    ConnectorFootprintPeerPinDivergence,
    ConnectorFootprintPeerPinNamedAllOpen,
    ConnectorFootprintPeerPinNamedDivergence,
    ConnectorFootprintPeerPinOpenOutlier,
    ConnectorFootprintPeerPinScanSource,
)
from kicad_tooling.hwrepo.connector_footprint_peer_pins import (
    scan_connector_footprint_peer_pin_assignments,
)
from kicad_tooling.hwrepo.design_lint_connector_footprint_candidate_evidence import (
    ConnectorFootprintPeerPinCandidate,
    ConnectorFootprintPeerPinScanEvidence,
    project_connector_footprint_peer_pin_evidence,
    project_connector_footprint_peer_pin_scan_evidence,
)
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.connector_footprint_peer_support import (
    FOOTPRINT_OPEN_RULE_ID,
    FOOTPRINT_PEER_RULE_ID,
    peer_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.evidence_lint]


def test_all_footprint_peer_scan_records_freeze_assignments() -> None:
    assignments: dict[str, tuple[str, ...]] = {"J1.2": ()}
    source = ConnectorFootprintPeerPinScanSource(
        observed=NetlistContract(components={}, nets={}),
        declared_references=(),
        peer_assignment_groups=None,
    )
    records = (
        ConnectorFootprintPeerPinDivergence(
            footprint="Synthetic:Connector_2x1",
            value="Synthetic connector",
            pin_number="2",
            pin_function="Pin_2",
            assignments=assignments,
            symbols=("Synthetic:Port",),
            common_anchor_pin_numbers=("1",),
        ),
        ConnectorFootprintPeerPinNamedDivergence(
            footprint="Synthetic:Connector_2x1",
            value="Synthetic connector",
            pin_number="2",
            pin_function="UART_RX",
            pin_electrical_type="input",
            assignments=assignments,
            symbols=("Synthetic:Port",),
            common_anchor_pin_numbers=("1",),
            source=source,
        ),
        ConnectorFootprintPeerPinOpenOutlier(
            footprint="Synthetic:Connector_2x1",
            value="Synthetic connector",
            pin_number="2",
            pin_function="Pin_2",
            pin_electrical_type="passive",
            assignments=assignments,
            open_pins=("J1.2",),
            symbols=("Synthetic:Port",),
            common_anchor_pin_numbers=("1",),
        ),
        ConnectorFootprintPeerPinAllOpen(
            footprint="Synthetic:Connector_2x1",
            value="Synthetic connector",
            pin_number="2",
            pin_function="Pin_2",
            assignments=assignments,
            symbols=("Synthetic:Port",),
            common_anchor_pin_numbers=("1",),
        ),
        ConnectorFootprintPeerPinNamedAllOpen(
            footprint="Synthetic:Connector_2x1",
            value="Synthetic connector",
            pin_number="2",
            pin_function="UART_RX",
            pin_electrical_type="input",
            assignments=assignments,
            symbols=("Synthetic:Port",),
            common_anchor_pin_numbers=("1",),
        ),
    )

    assignments["J1.2"] = ("CHANGED",)
    for record in records:
        assert record.assignments["J1.2"] == ()
        with pytest.raises(TypeError):
            cast(dict[str, tuple[str, ...]], record.assignments)["J1.2"] = ("CHANGED",)


@pytest.mark.design_lint_rule(rule_id=FOOTPRINT_PEER_RULE_ID)
def test_divergence_candidate_retains_exact_scan_and_rejects_source_drift() -> None:
    observed = peer_netlist()
    scan = scan_connector_footprint_peer_pin_assignments(observed)
    source = scan.divergences[0]
    candidate = ConnectorFootprintPeerPinCandidate.from_scan(
        scan,
        source,
        subject="Synthetic connector [Synthetic:Connector_2x1] pin 2",
        message="Review the approved pinout.",
    )

    assert candidate.source_evidence is source
    assert candidate.scan_evidence is not None
    assert candidate.scan_evidence.scan is scan
    assert candidate.rule_id == FOOTPRINT_PEER_RULE_ID
    assert candidate.evidence == {
        "value": ("Synthetic two-contact connector",),
        "footprint": ("Synthetic:Connector_2x1",),
        "pin_number": ("2",),
        "pin_function": ("Pin_2",),
        "assignments": ("J1.2=DATA_A", "J2.2=DATA_B"),
        "symbols": ("Synthetic:GenericPort", "Synthetic:GenericPortAlias"),
        "common_anchor_pin_numbers": ("1",),
    }

    with pytest.raises(ValueError, match="typed projection"):
        replace(candidate, evidence={**candidate.evidence, "assignments": ("J1.2=OTHER",)})

    detached = replace(source)
    with pytest.raises(ValueError, match="exact source scan"):
        ConnectorFootprintPeerPinScanEvidence(scan, detached)

    observed.nets["DATA_A"] = ()  # pyright: ignore[reportIndexIssue]
    with pytest.raises(ValueError, match="stale against its source netlist"):
        project_connector_footprint_peer_pin_scan_evidence(candidate.scan_evidence)


@pytest.mark.design_lint_rule(rule_id=FOOTPRINT_OPEN_RULE_ID)
def test_open_outlier_candidate_retains_exact_scan_and_rejects_source_drift() -> None:
    observed = peer_netlist(assignments=(("GND", "GND"), ("DATA_A", None)))
    scan = scan_connector_footprint_peer_pin_assignments(observed)
    finding = scan.open_outliers[0]
    candidate = ConnectorFootprintPeerPinCandidate.from_scan(
        scan,
        finding,
        subject="Synthetic connector [Synthetic:Connector_2x1] pin 2",
        message="Review the approved pinout.",
    )

    assert candidate.source_evidence is finding
    assert candidate.scan_evidence is not None
    assert candidate.scan_evidence.scan is scan
    assert candidate.rule_id == FOOTPRINT_OPEN_RULE_ID
    assert candidate.evidence["open_pins"] == ("J2.2",)

    with pytest.raises(ValueError, match="exact source scan"):
        ConnectorFootprintPeerPinCandidate.from_source_evidence(
            finding,
            subject="Synthetic connector [Synthetic:Connector_2x1] pin 2",
            message="Review the approved pinout.",
        )

    detached = replace(finding)
    with pytest.raises(ValueError, match="exact source scan"):
        ConnectorFootprintPeerPinScanEvidence(scan, detached)

    observed.nets["DATA_A"] = ()  # pyright: ignore[reportIndexIssue]
    with pytest.raises(ValueError, match="stale against its source netlist"):
        project_connector_footprint_peer_pin_scan_evidence(candidate.scan_evidence)


@pytest.mark.design_lint_rule(rule_id="connector.footprint_peer_pin_unanchored_open_outlier")
def test_unanchored_open_candidate_retains_exact_scan_and_rejects_source_drift() -> None:
    observed = peer_netlist(assignments=(("PORT_A", "PORT_B"), ("DATA", None)))
    scan = scan_connector_footprint_peer_pin_assignments(observed)
    finding = scan.unanchored_open_outliers[0]
    candidate = ConnectorFootprintPeerPinCandidate.from_scan(
        scan,
        finding,
        subject="Synthetic connector [Synthetic:Connector_2x1] pin 2",
        message="Review the approved pinout.",
    )

    assert candidate.source_evidence is finding
    assert candidate.scan_evidence is not None
    assert candidate.scan_evidence.scan is scan
    assert candidate.rule_id == "connector.footprint_peer_pin_unanchored_open_outlier"
    assert candidate.evidence["common_anchor_pin_numbers"] == ()
    with pytest.raises(ValueError, match="exact source scan"):
        ConnectorFootprintPeerPinCandidate.from_source_evidence(
            finding,
            subject="Synthetic connector pin 2",
            message="Review the approved pinout.",
        )

    observed.nets["DATA"] = ()  # pyright: ignore[reportIndexIssue]
    with pytest.raises(ValueError, match="stale against its source netlist"):
        project_connector_footprint_peer_pin_scan_evidence(candidate.scan_evidence)


@pytest.mark.parametrize(
    ("source", "rule_id", "expected_assignments", "expected_open_pins"),
    [
        (
            ConnectorFootprintPeerPinOpenOutlier(
                footprint="Synthetic:Connector_2x1",
                value="Synthetic connector",
                pin_number="2",
                pin_function="Pin_2",
                pin_electrical_type="passive",
                assignments={"J1.2": ("SIGNAL_A",), "J2.2": ()},
                open_pins=("J2.2",),
                symbols=("Synthetic:Port", "Synthetic:PortAlias"),
                common_anchor_pin_numbers=("1",),
            ),
            "connector.footprint_peer_pin_open_outlier",
            ("J1.2=SIGNAL_A", "J2.2=<unassigned>"),
            ("J2.2",),
        ),
        (
            ConnectorFootprintPeerPinAllOpen(
                footprint="Synthetic:Connector_2x1",
                value="Synthetic connector",
                pin_number="2",
                pin_function="Pin_2",
                assignments={"J1.2": (), "J2.2": ()},
                symbols=("Synthetic:Port", "Synthetic:PortAlias"),
                common_anchor_pin_numbers=("1",),
            ),
            "connector.footprint_peer_pin_all_open",
            ("J1.2=<unassigned>", "J2.2=<unassigned>"),
            ("J1.2", "J2.2"),
        ),
    ],
)
def test_open_candidates_keep_their_rule_specific_projection(
    source: ConnectorFootprintPeerPinOpenOutlier | ConnectorFootprintPeerPinAllOpen,
    rule_id: str,
    expected_assignments: tuple[str, ...],
    expected_open_pins: tuple[str, ...],
) -> None:
    projection = project_connector_footprint_peer_pin_evidence(source)

    assert projection.rule_id == rule_id
    assert projection.evidence["assignments"] == expected_assignments
    assert projection.evidence["open_pins"] == expected_open_pins
    assert projection.evidence["symbols"] == ("Synthetic:Port", "Synthetic:PortAlias")
    assert projection.evidence["common_anchor_pin_numbers"] == ("1",)


def test_projection_rejects_source_records_that_do_not_support_the_rule() -> None:
    source = ConnectorFootprintPeerPinOpenOutlier(
        footprint="Synthetic:Connector_2x1",
        value="Synthetic connector",
        pin_number="2",
        pin_function="UART_RX",
        pin_electrical_type="input",
        assignments={"J1.2": ("RX_A",), "J2.2": ()},
        open_pins=("J2.2",),
        symbols=("Synthetic:Port", "Synthetic:PortAlias"),
        common_anchor_pin_numbers=("1",),
    )

    with pytest.raises(ValueError, match="generic pin function"):
        project_connector_footprint_peer_pin_evidence(source)


def test_candidate_rejects_evidence_that_does_not_match_its_source() -> None:
    source = ConnectorFootprintPeerPinAllOpen(
        footprint="Synthetic:Connector_2x1",
        value="Synthetic connector",
        pin_number="2",
        pin_function="Pin_2",
        assignments={"J1.2": (), "J2.2": ()},
        symbols=("Synthetic:Port", "Synthetic:PortAlias"),
        common_anchor_pin_numbers=("1",),
    )

    with pytest.raises(ValueError, match="typed projection"):
        ConnectorFootprintPeerPinCandidate(
            rule_id="connector.footprint_peer_pin_all_open",
            subject="Synthetic connector pin 2",
            message="Review the approved pinout.",
            evidence={},
            source_evidence=source,
        )
