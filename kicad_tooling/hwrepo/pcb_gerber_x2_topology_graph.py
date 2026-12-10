"""Build net-aware connected copper components from X2 layer geometry."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from importlib import import_module
from typing import Protocol, cast

from .pcb_gerber_x2_errors import IncompleteGerberEvidence
from .pcb_gerber_x2_feature_geometry import GerberX2CopperFeature
from .pcb_gerber_x2_release_inputs import PcbGerberX2ReleaseCopperLayer


class _Geometry(Protocol):
    geom_type: str
    geoms: Sequence[_Geometry]
    is_empty: bool

    def distance(self, other: object) -> float: ...

    def intersects(self, other: object) -> bool: ...


class _Tree(Protocol):
    def query(
        self,
        geometry: object,
        predicate: str | None = None,
        distance: float | None = None,
    ) -> Iterable[int]: ...


@dataclass(frozen=True, slots=True)
class CopperPart:
    """One inscribed, definite-copper polygon piece of an attributed X2 feature."""

    layer_index: int
    layer: str
    feature: GerberX2CopperFeature
    geometry: _Geometry


class CopperConnectivityGraph:
    """Same-net connected components; distinct nets remain separate for short checks."""

    def __init__(
        self,
        layers: Sequence[PcbGerberX2ReleaseCopperLayer],
        parts: Sequence[CopperPart],
        trees: Sequence[_Tree | None],
        layer_part_indexes: Sequence[Sequence[int]],
    ) -> None:
        self.layers = tuple(layers)
        self.parts = tuple(parts)
        self._trees = tuple(trees)
        self._layer_part_indexes = tuple(tuple(indexes) for indexes in layer_part_indexes)
        self._parents = list(range(len(self.parts)))
        pad_parts: dict[str, list[int]] = {}
        for index, part in enumerate(self.parts):
            if part.feature.pad is not None:
                pad_parts.setdefault(part.feature.pad.casefold(), []).append(index)
        self._pad_parts = {pad: tuple(indexes) for pad, indexes in pad_parts.items()}

    def _find(self, index: int) -> int:
        parent = self._parents[index]
        while parent != self._parents[parent]:
            self._parents[parent] = self._parents[self._parents[parent]]
            parent = self._parents[parent]
        self._parents[index] = parent
        return parent

    def _union(self, left: int, right: int) -> None:
        left_root, right_root = self._find(left), self._find(right)
        if left_root != right_root:
            self._parents[max(left_root, right_root)] = min(left_root, right_root)

    def connect_same_net(self, indexes: Iterable[int]) -> None:
        """Join the supplied plated-barrel contacts only when their nets agree."""
        ordered = tuple(sorted(set(indexes)))
        representatives: dict[str, int] = {}
        for index in ordered:
            net = self.parts[index].feature.net.casefold()
            representative = representatives.setdefault(net, index)
            self._union(representative, index)

    def join_same_layer_intersections(self) -> None:
        """Join definite inner-geometry overlap only for matching source X2 nets."""
        for layer_index, tree in enumerate(self._trees):
            if tree is None:
                continue
            indexes = self._layer_part_indexes[layer_index]
            for local_left, global_left in enumerate(indexes):
                candidates = sorted(
                    tree.query(self.parts[global_left].geometry, predicate="intersects")
                )
                for local_right in candidates:
                    if local_right <= local_left:
                        continue
                    global_right = indexes[local_right]
                    left = self.parts[global_left]
                    right = self.parts[global_right]
                    if left.feature.net.casefold() == right.feature.net.casefold():
                        self._union(global_left, global_right)

    def root(self, index: int) -> int:
        """Return a stable representative for one same-net component."""
        return self._find(index)

    def parts_for_pad(self, pad: str) -> tuple[int, ...]:
        """Return all geometric pieces carrying this exact X2 reference.pad identity."""
        return self._pad_parts.get(pad.casefold(), ())

    def parts_for_feature(self, feature_id: str) -> tuple[int, ...]:
        """Return all geometric pieces belonging to one parsed X2 feature."""
        return tuple(
            index for index, part in enumerate(self.parts) if part.feature.feature_id == feature_id
        )

    def parts_at(self, layer_index: int, point: object, tolerance_mm: float) -> tuple[int, ...]:
        """Return sorted copper pieces within one fixed distance of an authored contact."""
        tree = self._trees[layer_index]
        if tree is None:
            return ()
        local_indexes = sorted(tree.query(point, predicate="dwithin", distance=tolerance_mm))
        global_indexes = self._layer_part_indexes[layer_index]
        return tuple(
            global_indexes[local]
            for local in local_indexes
            if self.parts[global_indexes[local]].geometry.distance(point) <= tolerance_mm
        )


def _polygon_parts(geometry: _Geometry) -> tuple[_Geometry, ...]:
    if geometry.is_empty:
        return ()
    if geometry.geom_type == "Polygon":
        return (geometry,)
    if geometry.geom_type not in {"MultiPolygon", "GeometryCollection"}:
        raise IncompleteGerberEvidence(f"Unsupported X2 copper geometry type: {geometry.geom_type}")
    return tuple(part for item in geometry.geoms for part in _polygon_parts(item))


def build_copper_connectivity_graph(
    layers: Sequence[PcbGerberX2ReleaseCopperLayer],
) -> CopperConnectivityGraph:
    """Split disconnected object geometry and union only intersecting same-net copper."""
    parts: list[CopperPart] = []
    trees: list[_Tree | None] = []
    layer_part_indexes: list[tuple[int, ...]] = []
    strtree = cast(type, import_module("shapely.strtree").STRtree)

    for layer_index, layer in enumerate(layers):
        indexes: list[int] = []
        for feature in layer.geometry.features:
            feature_geometry = (
                feature.definite_geometry
                if feature.definite_geometry is not None
                else feature.geometry
            )
            for part_geometry in _polygon_parts(cast(_Geometry, feature_geometry)):
                indexes.append(len(parts))
                parts.append(CopperPart(layer_index, layer.layer, feature, part_geometry))
        layer_part_indexes.append(tuple(indexes))
        if indexes:
            trees.append(cast(_Tree, strtree([parts[index].geometry for index in indexes])))
        else:
            trees.append(None)

    graph = CopperConnectivityGraph(layers, parts, trees, layer_part_indexes)
    graph.join_same_layer_intersections()
    return graph


def make_contact_point(x_mm: float, y_mm: float) -> object:
    """Create a lazy Shapely point without importing the optional package at module load."""
    point_type = cast(type, import_module("shapely.geometry").Point)
    return point_type(x_mm, y_mm)
