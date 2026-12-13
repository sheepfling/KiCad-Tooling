"""Reject curved region contours whose chord error can change topology."""

from __future__ import annotations

from collections.abc import Callable, Sequence

Point2 = tuple[int, int]
Segment2 = tuple[Point2, Point2]
SegmentDistanceCheck = Callable[[Point2, Point2, Point2, Point2, int], bool]


def validate_arc_chord_separation(
    contours: Sequence[Sequence[Point2]],
    arc_edges: Sequence[Segment2],
    cut_edges: Sequence[Segment2],
    boundary_error2: int,
    *,
    segment_within: SegmentDistanceCheck,
) -> None:
    """Require each uncertain chord to stay clear of unrelated boundaries."""
    if boundary_error2 <= 0 or not arc_edges:
        raise ValueError("Curved region topology needs an arc error and chord edges")
    boundaries = tuple(
        (
            ring_index,
            edge_index,
            len(contour),
            (contour[edge_index], contour[(edge_index + 1) % len(contour)]),
        )
        for ring_index, contour in enumerate(contours)
        for edge_index in range(len(contour))
    )
    by_edge = {
        frozenset(edge): (ring_index, edge_index, ring_size, edge)
        for ring_index, edge_index, ring_size, edge in boundaries
    }
    if len(by_edge) != len(boundaries):
        raise ValueError("Region contours repeat an undirected edge")
    margin2 = 2 * boundary_error2
    for arc_edge in arc_edges:
        arc_owner = by_edge.get(frozenset(arc_edge))
        if arc_owner is None:
            raise ValueError("Arc chord does not match a retained region contour edge")
        ring_index, edge_index, ring_size, _edge = arc_owner
        for other_ring, other_index, _other_size, (start, end) in boundaries:
            if (other_ring, other_index) == (ring_index, edge_index):
                continue
            adjacent = other_ring == ring_index and (
                abs(other_index - edge_index) == 1 or abs(other_index - edge_index) == ring_size - 1
            )
            shares_endpoint = bool(set(arc_edge) & {start, end})
            if adjacent:
                continue
            if shares_endpoint or segment_within(*arc_edge, start, end, margin2):
                raise ValueError("Arc chord is too close to another region boundary")
        for cut_start, cut_end in cut_edges:
            if set(arc_edge) & {cut_start, cut_end} or segment_within(
                *arc_edge, cut_start, cut_end, margin2
            ):
                raise ValueError("Arc chord is too close to a cut-in seam")
