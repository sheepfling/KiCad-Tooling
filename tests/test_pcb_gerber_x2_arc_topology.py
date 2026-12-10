"""Graph-level controls for Gerber arcs joining exported copper features."""

from __future__ import annotations

from importlib import import_module
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.pcb_gerber_x2_feature_geometry import (
    GerberX2CopperFeature,
    GerberX2CopperLayer,
    _primitive_geometry_details,
    cross_net_feature_intersections,
)
from kicad_tooling.hwrepo.pcb_gerber_x2_release_inputs import (
    PcbGerberX2ReleaseArtifact,
    PcbGerberX2ReleaseCopperLayer,
)
from kicad_tooling.hwrepo.pcb_gerber_x2_runtime import GERBONARA_VERSION, SHAPELY_VERSION
from kicad_tooling.hwrepo.pcb_gerber_x2_topology_graph import (
    CopperConnectivityGraph,
    build_copper_connectivity_graph,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]


def _primitive(kind: str, *values: object) -> object:
    primitive_type = getattr(import_module("gerbonara.graphic_primitives"), kind)
    return primitive_type(*values)


def _feature(feature_id: str, net: str, primitive: object) -> GerberX2CopperFeature:
    definite, candidate, _ = _primitive_geometry_details(primitive)
    return GerberX2CopperFeature(
        feature_id=feature_id,
        net=net,
        pad=None,
        aperture_function="Conductor",
        geometry=candidate,
        definite_geometry=definite,
    )


def _arc() -> GerberX2CopperFeature:
    return _feature("arc", "RETURN_A", _primitive("Arc", 10, 0, 0, 10, 0, 0, False, 0.2))


def _graph(
    features: tuple[GerberX2CopperFeature, ...],
) -> tuple[CopperConnectivityGraph, GerberX2CopperLayer]:
    geometry = GerberX2CopperLayer(
        source_sha256="a" * 64,
        file_function=("Copper", "L1", "Top"),
        file_polarity=("Positive",),
        parser_version=GERBONARA_VERSION,
        geometry_version=SHAPELY_VERSION,
        features=features,
    )
    layer = PcbGerberX2ReleaseCopperLayer(
        layer="F.Cu",
        artifact=PcbGerberX2ReleaseArtifact(
            path=Path("synthetic-F_Cu.gbr"),
            sha256="a" * 64,
        ),
        geometry=geometry,
    )
    return build_copper_connectivity_graph((layer,)), geometry


def _feature_root(graph: CopperConnectivityGraph, feature_id: str) -> int:
    parts = graph.parts_for_feature(feature_id)
    assert parts
    return graph.root(parts[0])


@pytest.mark.design_lint_rule(rule_id="pcb.export_copper_open")
def test_definite_arc_endpoint_overlap_connects_same_net_route() -> None:
    arc = _arc()
    line = _feature("line", "RETURN_A", _primitive("Line", 0.05, 10, -1, 10, 0.2))
    graph, _ = _graph((arc, line))

    assert _feature_root(graph, "arc") == _feature_root(graph, "line")


@pytest.mark.design_lint_rule(rule_id="pcb.export_copper_open")
def test_one_micrometre_arc_endpoint_gap_remains_disconnected() -> None:
    arc = _arc()
    line = _feature(
        "line",
        "RETURN_A",
        _primitive("Line", -0.200001, 10, -1.200001, 10, 0.2),
    )
    graph, _ = _graph((arc, line))

    assert _feature_root(graph, "arc") != _feature_root(graph, "line")


@pytest.mark.design_lint_rule(rule_id="pcb.export_copper_short")
def test_definite_arc_crossing_is_reported_without_merging_distinct_nets() -> None:
    arc = _arc()
    line = _feature(
        "cross-net-line",
        "SIGNAL_B",
        _primitive("Line", 6, 10 / 2**0.5, 8, 10 / 2**0.5, 0.2),
    )
    graph, geometry = _graph((arc, line))

    intersections = cross_net_feature_intersections(geometry)

    assert len(intersections) == 1
    assert not intersections[0].approximation_only
    assert intersections[0].overlap_area_mm2 > 0
    assert _feature_root(graph, "arc") != _feature_root(graph, "cross-net-line")
