"""Synthetic controls for source-bound plated pads omitted from D356."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.pcb_gerber_x2_contact_checks import add_contact_findings_and_connections
from kicad_tooling.hwrepo.pcb_gerber_x2_island_checks import uncontacted_copper_findings
from kicad_tooling.hwrepo.pcb_gerber_x2_native_pad_connections import connect_source_native_pads
from kicad_tooling.hwrepo.pcb_gerber_x2_topology_graph import build_copper_connectivity_graph
from tests.pcb_gerber_x2_support import topology_fixture_evidence

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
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
OMITTED_PADS = {"J5.1", "J6.1"}


def _pad_part(graph, pad: str) -> int:
    return next(
        index for index in graph.parts_for_pad(pad) if graph.parts[index].feature.net == "RETURN_B"
    )


def _contacts_without_plated_pad_records(contacts):
    return tuple(
        contact for contact in contacts if not contact.is_via and contact.pad not in OMITTED_PADS
    )


@pytest.mark.design_lint_rule(rule_id="pcb.export_copper_open")
@pytest.mark.design_lint_rule(rule_id="pcb.export_uncontacted_copper")
def test_native_pth_pad_evidence_joins_full_stack_copper_without_d356_pad_records() -> None:
    inputs, drills, contacts = topology_fixture_evidence(FIXTURE_ROOT, COPPER_FILES)
    pad_contacts = _contacts_without_plated_pad_records(contacts)
    graph = build_copper_connectivity_graph(inputs.copper_layers)
    _, net_parts = add_contact_findings_and_connections(
        graph,
        pad_contacts,
        drills,
        inputs.authorization,
        (),
    )

    assert graph.root(_pad_part(graph, "J3.1")) != graph.root(_pad_part(graph, "J4.1"))
    connect_source_native_pads(graph, drills, inputs.authorization)
    assert graph.root(_pad_part(graph, "J3.1")) == graph.root(_pad_part(graph, "J4.1"))
    findings = uncontacted_copper_findings(graph, pad_contacts, net_parts, ())
    assert not any(finding.nets == ("RETURN_B",) for finding in findings)


@pytest.mark.design_lint_rule(rule_id="pcb.export_copper_open")
@pytest.mark.design_lint_rule(rule_id="pcb.export_uncontacted_copper")
def test_native_pad_without_matching_pth_hit_does_not_join() -> None:
    inputs, _, contacts = topology_fixture_evidence(FIXTURE_ROOT, COPPER_FILES)
    pad_contacts = _contacts_without_plated_pad_records(contacts)
    graph = build_copper_connectivity_graph(inputs.copper_layers)
    _, net_parts = add_contact_findings_and_connections(
        graph,
        pad_contacts,
        (),
        inputs.authorization,
        (),
    )

    connect_source_native_pads(graph, (), inputs.authorization)

    assert graph.root(_pad_part(graph, "J3.1")) != graph.root(_pad_part(graph, "J4.1"))
    findings = uncontacted_copper_findings(graph, pad_contacts, net_parts, ())
    assert any(finding.nets == ("RETURN_B",) for finding in findings)


@pytest.mark.design_lint_rule(rule_id="pcb.export_copper_open")
@pytest.mark.design_lint_rule(rule_id="pcb.export_uncontacted_copper")
def test_native_pad_without_componentpad_on_every_layer_does_not_join(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    inputs, drills, contacts = topology_fixture_evidence(FIXTURE_ROOT, COPPER_FILES)
    pad_contacts = _contacts_without_plated_pad_records(contacts)
    graph = build_copper_connectivity_graph(inputs.copper_layers)
    _, net_parts = add_contact_findings_and_connections(
        graph,
        pad_contacts,
        drills,
        inputs.authorization,
        (),
    )
    native_parts_at = graph.parts_at

    def without_back_copper_pads(layer_index: int, point: object, tolerance_mm: float):
        parts = native_parts_at(layer_index, point, tolerance_mm)
        if graph.layers[layer_index].layer != "B.Cu":
            return parts
        return tuple(
            index
            for index in parts
            if not (
                graph.parts[index].feature.aperture_function.casefold() == "componentpad"
                and graph.parts[index].feature.pad in OMITTED_PADS
            )
        )

    monkeypatch.setattr(graph, "parts_at", without_back_copper_pads)
    connect_source_native_pads(graph, drills, inputs.authorization)

    assert graph.root(_pad_part(graph, "J3.1")) != graph.root(_pad_part(graph, "J4.1"))
    findings = uncontacted_copper_findings(graph, pad_contacts, net_parts, ())
    assert any(finding.nets == ("RETURN_B",) for finding in findings)
