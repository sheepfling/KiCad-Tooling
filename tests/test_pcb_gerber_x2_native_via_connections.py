"""Synthetic controls for source-bound vias omitted from D356 contacts."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.pcb_gerber_x2_contact_checks import add_contact_findings_and_connections
from kicad_tooling.hwrepo.pcb_gerber_x2_island_checks import uncontacted_copper_findings
from kicad_tooling.hwrepo.pcb_gerber_x2_native_via_connections import (
    connect_source_native_vias,
)
from kicad_tooling.hwrepo.pcb_gerber_x2_topology_graph import build_copper_connectivity_graph
from tests.pcb_gerber_x2_support import topology_fixture_evidence

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.return_path_lint,
    pytest.mark.evidence_lint,
]

FIXTURE_ROOT = Path(__file__).parent / "fixtures" / "pcb-gerber-topology-4layer"
COPPER_FILES = tuple(
    (layer, FIXTURE_ROOT / f"synthetic-{filename}.gbr")
    for layer, filename in (
        ("F.Cu", "F_Cu"),
        ("In1.Cu", "In1_Cu"),
        ("In2.Cu", "In2_Cu"),
        ("B.Cu", "B_Cu"),
    )
)


def _pad_part(graph, pad: str) -> int:
    return next(
        index for index in graph.parts_for_pad(pad) if graph.parts[index].feature.net == "RETURN_A"
    )


@pytest.mark.design_lint_rule(rule_id="pcb.export_copper_open")
@pytest.mark.design_lint_rule(rule_id="pcb.export_return_domain")
@pytest.mark.design_lint_rule(rule_id="pcb.export_uncontacted_copper")
def test_native_via_evidence_joins_copper_when_d356_omits_via_contacts() -> None:
    inputs, drills, contacts = topology_fixture_evidence(FIXTURE_ROOT, COPPER_FILES)
    pad_contacts = tuple(contact for contact in contacts if not contact.is_via)
    graph = build_copper_connectivity_graph(inputs.copper_layers)
    _, net_parts = add_contact_findings_and_connections(
        graph,
        pad_contacts,
        drills,
        inputs.authorization,
        (),
    )

    assert graph.root(_pad_part(graph, "J1.1")) != graph.root(_pad_part(graph, "J2.1"))
    connect_source_native_vias(graph, drills, inputs.authorization)
    assert graph.root(_pad_part(graph, "J1.1")) == graph.root(_pad_part(graph, "J2.1"))
    findings = uncontacted_copper_findings(graph, pad_contacts, net_parts, ())
    assert not any(finding.nets == ("RETURN_A",) for finding in findings)


@pytest.mark.design_lint_rule(rule_id="pcb.export_copper_open")
@pytest.mark.design_lint_rule(rule_id="pcb.export_uncontacted_copper")
def test_native_via_without_matching_drill_does_not_join_the_copper_graph() -> None:
    inputs, _, contacts = topology_fixture_evidence(FIXTURE_ROOT, COPPER_FILES)
    pad_contacts = tuple(contact for contact in contacts if not contact.is_via)
    graph = build_copper_connectivity_graph(inputs.copper_layers)
    _, net_parts = add_contact_findings_and_connections(
        graph,
        pad_contacts,
        (),
        inputs.authorization,
        (),
    )

    connect_source_native_vias(graph, (), inputs.authorization)

    assert graph.root(_pad_part(graph, "J1.1")) != graph.root(_pad_part(graph, "J2.1"))
    findings = uncontacted_copper_findings(graph, pad_contacts, net_parts, ())
    assert any(finding.nets == ("RETURN_A",) for finding in findings)


@pytest.mark.design_lint_rule(rule_id="pcb.export_copper_open")
@pytest.mark.design_lint_rule(rule_id="pcb.export_uncontacted_copper")
def test_native_via_without_x2_pad_on_each_span_layer_does_not_join(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    inputs, drills, contacts = topology_fixture_evidence(FIXTURE_ROOT, COPPER_FILES)
    pad_contacts = tuple(contact for contact in contacts if not contact.is_via)
    graph = build_copper_connectivity_graph(inputs.copper_layers)
    _, net_parts = add_contact_findings_and_connections(
        graph,
        pad_contacts,
        drills,
        inputs.authorization,
        (),
    )
    native_parts_at = graph.parts_at

    def without_inner_layer_via_pads(layer_index: int, point: object, tolerance_mm: float):
        if graph.layers[layer_index].layer == "In1.Cu":
            return ()
        return native_parts_at(layer_index, point, tolerance_mm)

    monkeypatch.setattr(graph, "parts_at", without_inner_layer_via_pads)
    connect_source_native_vias(graph, drills, inputs.authorization)

    assert graph.root(_pad_part(graph, "J1.1")) != graph.root(_pad_part(graph, "J2.1"))
    findings = uncontacted_copper_findings(graph, pad_contacts, net_parts, ())
    assert any(finding.nets == ("RETURN_A",) for finding in findings)
