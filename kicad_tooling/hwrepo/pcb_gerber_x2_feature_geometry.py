"""Read a deliberately bounded subset of source-attributed Gerber X2 copper."""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from typing import Protocol, cast

from .contracts import read_regular_bytes
from .pcb_gerber_x2_arc_geometry import arc_primitive_geometries
from .pcb_gerber_x2_errors import IncompleteGerberEvidence
from .pcb_gerber_x2_geometry_types import GerberX2Geometry as _Geometry
from .pcb_gerber_x2_models import PcbGerberX2NetTieAuthorization
from .pcb_gerber_x2_polarity import GerberX2PolarityObject, compose_object_polarity
from .pcb_gerber_x2_region_geometry import region_primitive_geometries
from .pcb_gerber_x2_regions import region_object_attributes
from .pcb_gerber_x2_runtime import require_pcb_gerber_x2_runtime

MAX_GERBER_FILE_BYTES = 128 * 1024 * 1024
MAX_GERBER_FEATURES = 100_000
MAX_GERBER_PRIMITIVES = 500_000
MAX_GERBER_ARC_SEGMENTS = 1_000_000
ROUND_QUADRANT_SEGMENTS = 128


class _CirclePrimitive(Protocol):
    x: float
    y: float
    r: float


class _RectanglePrimitive(Protocol):
    x: float
    y: float
    w: float
    h: float
    rotation: float


class _LinePrimitive(Protocol):
    x1: float
    y1: float
    x2: float
    y2: float
    width: float


class _Aperture(Protocol):
    attrs: Sequence[tuple[str, tuple[str, ...]]]


class _GerberObject(Protocol):
    polarity_dark: bool
    attrs: dict[str, tuple[str, ...]]
    aperture: _Aperture

    def to_primitives(self) -> Iterable[object]: ...


class _GerberFile(Protocol):
    file_attrs: dict[str, tuple[str, ...]]
    objects: Sequence[_GerberObject]


class _GerberParser(Protocol):
    @classmethod
    def from_string(
        cls,
        data: str,
        enable_include_dir: Path | None = None,
        filename: Path | None = None,
        override_settings: object | None = None,
    ) -> _GerberFile: ...


class _SpatialIndex(Protocol):
    def query(self, geometry: _Geometry) -> Iterable[int]: ...


def _outer_round_radius(radius: float) -> float:
    """Bound round-shape polygonization outward by at most 19 ppm in radius."""
    return radius / math.cos(math.pi / (4 * ROUND_QUADRANT_SEGMENTS))


@dataclass(frozen=True, slots=True)
class GerberX2CopperFeature:
    """One dark X2 object with inner definite copper and outer candidate geometry."""

    feature_id: str
    net: str
    pad: str | None
    aperture_function: str | None
    geometry: _Geometry
    definite_geometry: _Geometry | None = None

    @property
    def is_pad(self) -> bool:
        """Only X2 aperture functions explicitly identifying a pad can authorize a tie."""
        return self.aperture_function is not None and "pad" in self.aperture_function.casefold()


@dataclass(frozen=True, slots=True)
class GerberX2CopperLayer:
    """Parsed features bound to one exact source Gerber file and X2 layer identity."""

    source_sha256: str
    file_function: tuple[str, ...]
    file_polarity: tuple[str, ...]
    parser_version: str
    geometry_version: str
    features: tuple[GerberX2CopperFeature, ...]


@dataclass(frozen=True, slots=True)
class GerberX2CrossNetIntersection:
    """A definite or approximation-only overlap between distinct copper nets."""

    left_feature_id: str
    right_feature_id: str
    left_net: str
    right_net: str
    left_pad: str | None
    right_pad: str | None
    overlap_area_mm2: float
    approximation_only: bool
    authorized_by_source_bound_tie: bool


def _primitive_geometry_details(primitive: object) -> tuple[_Geometry, _Geometry, int]:
    """Return definite geometry, outer candidate geometry, and tessellation cost."""
    kind = type(primitive).__name__
    if kind == "Circle":
        circle = cast(_CirclePrimitive, primitive)
        if circle.r <= 0:
            raise IncompleteGerberEvidence("Gerber circle has non-positive radius")
        point = cast(_Geometry, import_module("shapely.geometry").Point(circle.x, circle.y))
        definite = point.buffer(circle.r, quad_segs=ROUND_QUADRANT_SEGMENTS)
        outer = point.buffer(_outer_round_radius(circle.r), quad_segs=ROUND_QUADRANT_SEGMENTS)
        return definite, outer, 0
    if kind == "Rectangle":
        rectangle = cast(_RectanglePrimitive, primitive)
        if rectangle.w <= 0 or rectangle.h <= 0:
            raise IncompleteGerberEvidence("Gerber rectangle has non-positive dimensions")
        geometry = cast(
            _Geometry,
            import_module("shapely.geometry").box(
                rectangle.x - rectangle.w / 2,
                rectangle.y - rectangle.h / 2,
                rectangle.x + rectangle.w / 2,
                rectangle.y + rectangle.h / 2,
            ),
        )
        # Gerbonara's Rectangle primitive stores its angle in radians.
        geometry = cast(
            _Geometry,
            import_module("shapely.affinity").rotate(
                geometry,
                rectangle.rotation,
                origin=(rectangle.x, rectangle.y),
                use_radians=True,
            ),
        )
        return geometry, geometry, 0
    if kind == "Line":
        line_primitive = cast(_LinePrimitive, primitive)
        if line_primitive.width <= 0:
            raise IncompleteGerberEvidence("Gerber line has non-positive width")
        line = cast(
            _Geometry,
            import_module("shapely.geometry").LineString(
                ((line_primitive.x1, line_primitive.y1), (line_primitive.x2, line_primitive.y2))
            ),
        )
        if line.is_empty:
            raise IncompleteGerberEvidence("Gerber line has no geometry")
        if line_primitive.x1 == line_primitive.x2 and line_primitive.y1 == line_primitive.y2:
            point = cast(
                _Geometry,
                import_module("shapely.geometry").Point(line_primitive.x1, line_primitive.y1),
            )
            definite = point.buffer(
                line_primitive.width / 2,
                quad_segs=ROUND_QUADRANT_SEGMENTS,
            )
            outer = point.buffer(
                _outer_round_radius(line_primitive.width / 2),
                quad_segs=ROUND_QUADRANT_SEGMENTS,
            )
            return definite, outer, 0
        definite = line.buffer(
            line_primitive.width / 2,
            cap_style="round",
            join_style="round",
            quad_segs=ROUND_QUADRANT_SEGMENTS,
        )
        outer = line.buffer(
            _outer_round_radius(line_primitive.width / 2),
            cap_style="round",
            join_style="round",
            quad_segs=ROUND_QUADRANT_SEGMENTS,
        )
        return definite, outer, 0
    if kind == "Arc":
        return arc_primitive_geometries(primitive, _outer_round_radius)
    if kind == "ArcPoly":
        return region_primitive_geometries(primitive)
    raise IncompleteGerberEvidence(f"Unsupported Gerber primitive: {kind}")


def _object_pad(attrs: dict[str, tuple[str, ...]]) -> str | None:
    values = attrs.get(".P")
    if values is None:
        return None
    if len(values) != 2 or any(not value for value in values):
        raise IncompleteGerberEvidence("Gerber X2 pad identity is incomplete")
    return f"{values[0]}.{values[1]}"


def read_x2_copper_layer(
    path: Path,
    expected_file_function: Sequence[str],
) -> GerberX2CopperLayer:
    """Parse positive-file-polarity X2 copper, failing closed outside a profile.

    The accepted profile is one positive Gerber X2 copper layer with unique
    per-object `.N` attributes and aperture `.AperFunction` metadata where an
    aperture exists. Dark and clear Circle, Rectangle, Line, circular Arc, and
    simple single-contour ArcPoly objects are supported. Gerber region statements
    with multiple contours are supported when Gerbonara 1.5.0 emits one object
    per contour. Region attributes are recovered from the same bounded source
    snapshot because Gerbonara omits them. Object-level polarity is composed in
    source order, so clear objects erase all earlier copper and later dark
    objects can refill cleared areas. Clear masks need no net; dark copper must
    retain a unique `.N` attribute.
    Hash and geometry bind to that snapshot. Approximate curved shapes keep an
    inscribed geometry for confirmed same-net joins and an outward candidate
    bound for conservative cross-net review. This prevents polygon expansion
    from bridging a small same-net gap; true near-tangent joins can remain
    open REVIEW candidates. Incremental-coordinate files, negative file
    polarity, Excellon layer spans, and current-path freshness after snapshot
    capture remain outside this profile. Arc tessellation is
    limited to 4,096 segments per arc and 1,000,000 segments across one layer.
    """
    gerbonara_version, shapely_version = require_pcb_gerber_x2_runtime()
    try:
        source_bytes = read_regular_bytes(path, maximum=MAX_GERBER_FILE_BYTES).content
    except (OSError, ValueError) as exc:
        raise IncompleteGerberEvidence(f"Cannot read Gerber evidence: {path.name}") from exc
    source_hash = sha256(source_bytes).hexdigest()
    try:
        source_text = source_bytes.decode("utf-8")
        parser = cast(_GerberParser, import_module("gerbonara").GerberFile)
        gerber = parser.from_string(source_text, filename=path)
    except Exception as exc:
        raise IncompleteGerberEvidence(f"Cannot parse Gerber evidence: {path.name}") from exc

    function = gerber.file_attrs.get(".FileFunction")
    polarity = gerber.file_attrs.get(".FilePolarity")
    expected = tuple(expected_file_function)
    if function is None or function != expected or not expected or expected[0] != "Copper":
        raise IncompleteGerberEvidence("Gerber X2 FileFunction does not match the expected layer")
    if polarity is None or polarity != ("Positive",):
        raise IncompleteGerberEvidence("Gerber X2 FilePolarity must be explicitly positive")
    if len(gerber.objects) > MAX_GERBER_FEATURES:
        raise IncompleteGerberEvidence("Gerber exceeds the supported feature-count limit")

    region_count = sum(type(item).__name__ == "Region" for item in gerber.objects)
    region_attributes = iter(region_object_attributes(source_text, region_count))
    polarity_objects: list[GerberX2PolarityObject] = []
    primitive_count = 0
    arc_segment_count = 0
    for index, item in enumerate(gerber.objects, start=1):
        is_region = type(item).__name__ == "Region"
        if is_region:
            attrs = next(region_attributes)
        else:
            raw_attrs: object = getattr(item, "attrs", None)
            if not isinstance(raw_attrs, dict):
                raise IncompleteGerberEvidence("Gerber X2 object has no per-feature attribute map")
            attrs = cast(dict[str, tuple[str, ...]], raw_attrs)
        nets = attrs.get(".N")
        net: str | None = None
        if item.polarity_dark:
            if nets is None or len(nets) != 1 or not nets[0]:
                raise IncompleteGerberEvidence("Gerber X2 object has no unique net attribute")
            net = nets[0]
        elif nets is not None and (len(nets) != 1 or not nets[0]):
            raise IncompleteGerberEvidence("Clear Gerber object has an ambiguous net attribute")
        aperture = getattr(item, "aperture", None)
        if aperture is None and not is_region:
            raise IncompleteGerberEvidence("Gerber X2 object has no aperture function metadata")
        aperture_function: str | None = None
        if not is_region:
            raw_aperture_metadata: object = getattr(aperture, "attrs", None)
            if not isinstance(raw_aperture_metadata, (tuple, list)):
                raise IncompleteGerberEvidence(
                    "Gerber X2 aperture function metadata is unavailable"
                )
            aperture_metadata = cast(Sequence[tuple[str, tuple[str, ...]]], raw_aperture_metadata)
            aperture_attrs = dict(aperture_metadata)
            aperture_functions = aperture_attrs.get(".AperFunction")
            if aperture_functions is None or not aperture_functions or not aperture_functions[0]:
                raise IncompleteGerberEvidence("Gerber X2 aperture has no AperFunction")
            aperture_function = aperture_functions[0]
        primitives = tuple(item.to_primitives())
        primitive_count += len(primitives)
        if not primitives or primitive_count > MAX_GERBER_PRIMITIVES:
            raise IncompleteGerberEvidence("Gerber exceeds the supported primitive profile")
        try:
            primitive_shapes_list: list[tuple[_Geometry, _Geometry]] = []
            for primitive in primitives:
                definite, outer, segments = _primitive_geometry_details(primitive)
                arc_segment_count += segments
                if arc_segment_count > MAX_GERBER_ARC_SEGMENTS:
                    raise IncompleteGerberEvidence(
                        "Gerber exceeds the supported arc-tessellation budget"
                    )
                primitive_shapes_list.append((definite, outer))
            primitive_shapes = tuple(primitive_shapes_list)
            unary_union = import_module("shapely.ops").unary_union
            shape = cast(_Geometry, unary_union(tuple(item[1] for item in primitive_shapes)))
            has_round_approximation = any(
                definite is not outer for definite, outer in primitive_shapes
            )
            definite_shape = (
                cast(_Geometry, unary_union(tuple(item[0] for item in primitive_shapes)))
                if has_round_approximation
                else shape
            )
        except IncompleteGerberEvidence:
            raise
        except Exception as exc:
            raise IncompleteGerberEvidence("Gerber primitive geometry is invalid") from exc
        if (
            shape.is_empty
            or not shape.is_valid
            or definite_shape.is_empty
            or not definite_shape.is_valid
        ):
            raise IncompleteGerberEvidence("Gerber object geometry is empty or invalid")
        polarity_objects.append(
            GerberX2PolarityObject(
                object_index=index,
                polarity_dark=item.polarity_dark,
                net=net,
                pad=_object_pad(attrs) if item.polarity_dark else None,
                aperture_function=aperture_function,
                geometry=shape,
                definite_geometry=definite_shape,
                approximate=has_round_approximation,
            )
        )
    features_list: list[GerberX2CopperFeature] = []
    for item in compose_object_polarity(tuple(polarity_objects)):
        if item.net is None:
            raise IncompleteGerberEvidence("Dark Gerber copper has no unique net attribute")
        features_list.append(
            GerberX2CopperFeature(
                feature_id=f"object-{item.object_index:06d}",
                net=item.net,
                pad=item.pad,
                aperture_function=item.aperture_function,
                geometry=item.geometry,
                definite_geometry=item.definite_geometry if item.approximate else None,
            )
        )
    features = tuple(features_list)
    return GerberX2CopperLayer(
        source_sha256=source_hash,
        file_function=tuple(function),
        file_polarity=tuple(polarity),
        parser_version=gerbonara_version,
        geometry_version=shapely_version,
        features=features,
    )


def cross_net_feature_intersections(
    layer: GerberX2CopperLayer,
    authorization: PcbGerberX2NetTieAuthorization | None = None,
) -> tuple[GerberX2CrossNetIntersection, ...]:
    """Return distinct-net intersections authorized only by current source evidence.

    The authorization adapter binds exact project requirements and fitted
    native net-tie groups to current source and command evidence. Without that
    record, every cross-net Gerber feature intersection remains unapproved.
    """
    authorized_pairs: set[frozenset[str]] = set()
    authorized_nets = (
        {}
        if authorization is None
        else {pad.casefold(): net.casefold() for pad, net in authorization.authorized_pad_nets}
    )
    if authorization is not None:
        authorized_pairs = {
            frozenset(item.casefold() for item in pair)
            for pair in authorization.authorized_pad_pairs
        }
    features = layer.features
    if len(features) < 2:
        return ()
    tree = cast(
        _SpatialIndex,
        import_module("shapely.strtree").STRtree([item.geometry for item in features]),
    )
    intersections: list[GerberX2CrossNetIntersection] = []
    for left_index, left in enumerate(features):
        try:
            candidate_indexes = sorted(int(item) for item in tree.query(left.geometry))
            for right_index in candidate_indexes:
                if right_index <= left_index:
                    continue
                right = features[right_index]
                if left.net.casefold() == right.net.casefold():
                    continue
                overlap = left.geometry.intersection(right.geometry)
                if overlap.is_empty:
                    continue
                left_definite = (
                    left.definite_geometry if left.definite_geometry is not None else left.geometry
                )
                right_definite = (
                    right.definite_geometry
                    if right.definite_geometry is not None
                    else right.geometry
                )
                approximation_only = left_definite.intersection(right_definite).is_empty
                left_pad = left.pad
                right_pad = right.pad
                is_declared_pair = False
                if left.is_pad and right.is_pad and left_pad is not None and right_pad is not None:
                    is_declared_pair = (
                        not approximation_only
                        and frozenset((left_pad.casefold(), right_pad.casefold()))
                        in authorized_pairs
                        and authorized_nets.get(left_pad.casefold()) == left.net.casefold()
                        and authorized_nets.get(right_pad.casefold()) == right.net.casefold()
                    )
                area = float(round(overlap.area, 12))
                if not math.isfinite(area):
                    raise IncompleteGerberEvidence("Gerber intersection area is not finite")
                intersections.append(
                    GerberX2CrossNetIntersection(
                        left_feature_id=left.feature_id,
                        right_feature_id=right.feature_id,
                        left_net=left.net,
                        right_net=right.net,
                        left_pad=left.pad,
                        right_pad=right.pad,
                        overlap_area_mm2=area,
                        approximation_only=approximation_only,
                        authorized_by_source_bound_tie=is_declared_pair,
                    )
                )
        except IncompleteGerberEvidence:
            raise
        except Exception as exc:
            raise IncompleteGerberEvidence(
                "Gerber feature intersection could not be evaluated"
            ) from exc
    return tuple(
        sorted(
            intersections,
            key=lambda item: (item.left_feature_id, item.right_feature_id),
        )
    )
