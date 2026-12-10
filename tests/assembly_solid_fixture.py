"""Minimal closed-box GLB geometry used by assembly-solid review tests."""

from __future__ import annotations

import json
import struct
from pathlib import Path

from kicad_tooling.hwrepo.three_d_glb import Point3, Triangle3

_FACES = (
    (0, 3, 2, 1),
    (4, 5, 6, 7),
    (0, 1, 5, 4),
    (1, 2, 6, 5),
    (2, 3, 7, 6),
    (3, 0, 4, 7),
)


def box_vertices(lower: Point3, upper: Point3) -> tuple[Point3, ...]:
    """Return the eight corners of one axis-aligned box."""
    x0, y0, z0 = lower
    x1, y1, z1 = upper
    return (
        (x0, y0, z0),
        (x1, y0, z0),
        (x1, y1, z0),
        (x0, y1, z0),
        (x0, y0, z1),
        (x1, y0, z1),
        (x1, y1, z1),
        (x0, y1, z1),
    )


def box_triangles(lower: Point3, upper: Point3, *, reverse: bool = False) -> tuple[Triangle3, ...]:
    """Return a closed triangulated box with coherent face winding."""
    vertices = box_vertices(lower, upper)
    triangles = tuple(
        triangle
        for face in _FACES
        for triangle in (
            (vertices[face[0]], vertices[face[1]], vertices[face[2]]),
            (vertices[face[0]], vertices[face[2]], vertices[face[3]]),
        )
    )
    return (
        tuple((first, third, second) for first, second, third in triangles)
        if reverse
        else triangles
    )


def write_box_glb(path: Path, lower: Point3, upper: Point3) -> None:
    """Write one compact indexed GLB box for end-to-end clearance tests."""
    vertices = box_vertices(lower, upper)
    indices = tuple(
        index for face in _FACES for index in (face[0], face[1], face[2], face[0], face[2], face[3])
    )
    vertex_bytes = b"".join(struct.pack("<3f", *vertex) for vertex in vertices)
    index_bytes = struct.pack(f"<{len(indices)}H", *indices)
    binary = vertex_bytes + index_bytes
    document = {
        "asset": {"version": "2.0"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1, "mode": 4}]}],
        "buffers": [{"byteLength": len(binary)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(vertex_bytes), "target": 34962},
            {
                "buffer": 0,
                "byteOffset": len(vertex_bytes),
                "byteLength": len(index_bytes),
                "target": 34963,
            },
        ],
        "accessors": [
            {
                "bufferView": 0,
                "byteOffset": 0,
                "componentType": 5126,
                "count": len(vertices),
                "type": "VEC3",
                "min": list(lower),
                "max": list(upper),
            },
            {
                "bufferView": 1,
                "byteOffset": 0,
                "componentType": 5123,
                "count": len(indices),
                "type": "SCALAR",
            },
        ],
    }
    json_bytes = json.dumps(document, separators=(",", ":")).encode("utf-8")
    json_bytes += b" " * (-len(json_bytes) % 4)
    binary += b"\0" * (-len(binary) % 4)
    total_length = 12 + 8 + len(json_bytes) + 8 + len(binary)
    path.write_bytes(
        struct.pack("<4sII", b"glTF", 2, total_length)
        + struct.pack("<I4s", len(json_bytes), b"JSON")
        + json_bytes
        + struct.pack("<I4s", len(binary), b"BIN\0")
        + binary
    )
