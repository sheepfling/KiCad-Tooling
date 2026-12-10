# Authored box clearance review

`assembly-clearance` measures the retained board GLB against a rectangular
free-space region declared in a selected project's enclosure frame. It builds
on the [assembly review](ASSEMBLY_REVIEW.md): the board receipt, placement
contract, enclosure model, units, source hashes, and board model coverage must
be current before a margin is reported.

```sh
kicad-team assembly-clearance --project <project-id> \
  --board-receipt build/visualize/<run>/visualization.json \
  --placement-contract examples/projects/<project-id>/docs/assembly-placement.json \
  --clearance-contract examples/projects/<project-id>/docs/assembly-clearance.json
```

MCP `export_assembly_clearance` accepts `project_id`, `board_receipt`,
`placement_contract`, `clearance_contract`, and a fresh `view_id` when exports
are enabled. Both surfaces call the same service. The output is an ignored
`build/assembly-clearance/` directory with `assembly-clearance.json`, a local
HTML margin and surface table, and a nested offline 3D assembly viewer.

The clearance contract belongs to the selected project island:

```json
{
  "schema_version": "1",
  "project_id": "controller",
  "placement_contract_sha256": "<SHA-256 of assembly-placement.json>",
  "free_space": {
    "lower": [-0.014, 0.003, -0.003],
    "upper": [-0.010, 0.005, -0.001],
    "basis": "Reviewed enclosure interior free-space region"
  },
  "required_margin_mm": 0.4
}
```

The box bounds use the **enclosure model's declared unit** (`mm` or `m`), and
its axes and origin use the **enclosure model frame**. In this example the unit
is meters. The placement contract maps enclosure coordinates into board
coordinates. The service applies its inverse to every referenced board
triangle vertex, then computes signed distances to all six box faces in
millimeters. Negative face margin means board geometry extends beyond that
declared face. `LOW_CLEARANCE` means the smallest margin is below the authored
requirement; `BOX_INTERFERENCE` means at least one margin is negative. Missing
placement, incomplete model coverage, or unsupported geometry yields
`UNASSESSED` with an issue. No margin is inferred from an absent input.

The same receipt also compares the static triangles in both retained GLBs
after placement and unit conversion. It reports a minimum Euclidean
**surface-to-surface gap** in millimeters, or `MESH_SURFACE_INTERSECTION` when
surfaces touch or cross within a 0.000001 mm numeric contact tolerance.
`LOW_SURFACE_GAP` means separated surfaces fall below
`required_margin_mm`. Triangle-pair comparison is bounded to two million
pairs; unsupported, degenerate, or larger geometry leaves the surface result
`UNASSESSED` with an issue. The box result remains separately visible.

When the enclosure GLB is a supported closed solid, the report also classifies
each connected board mesh component against its enclosed material volume. A
component inside that volume produces `ENCLOSURE_SOLID_INTERFERENCE`; a board
outside the modeled solid reports `BOARD_OUTSIDE_SOLID`. For hollow shells,
inner surfaces need reverse winding so their contribution cancels in the
cavity. Open or non-manifold meshes, inconsistent orientation, zero-volume
components, non-adjacent self-intersections, ambiguous winding, and geometry
over the 4,000-triangle or two-million-pair limits leave solid containment
`UNASSESSED` with an issue. A surface intersection remains a separate and
higher-priority result.

`BOARD_OUTSIDE_SOLID` means only that the sampled connected board components
are outside the modeled mesh material. It does not distinguish an enclosure
cavity from space beyond the enclosure, measure a minimum solid clearance, or
prove a board fits an enclosure interior. The box remains a project-authored
assertion of free space. The service does not inspect fasteners, mating
features, flexible parts, or physical tolerances and never certifies fit. A
clear box result applies only to that declared box and supported static board
triangle geometry. Project reviewers must establish that the box and mesh
represent the intended mechanical region and that both exports have the
required coverage. The report always records `fit_certified=false` and
`enclosure_mesh_clearance_assessed=false`.

## Pinned native acceptance fixture

The tooling regression suite includes an opt-in end-to-end KiCad 10.0.0 check
for a separate project-owned training fixture. Its idealized closed shell and
filled block exercise a hollow-cavity control and a contained-solid fault after
a native board export reports `models.status=READY`. The fixture's own
`assembly-clearance-fixture.md` states that these geometries are synthetic and
are not manufacturing models or mechanical approval. The check writes only to
a temporary copy of the fixture checkout:

```sh
KICAD_TEMPLATE_ROOT=/path/to/KiCAD-Test-assembly-clearance \
KICAD_ASSEMBLY_NATIVE_ACCEPTANCE=1 \
python -I -m pytest tests/test_assembly_clearance_native.py -q
```

The native acceptance confirms integration with the pinned exporter and the
declared synthetic cases. Use independently reviewed project geometry,
placement, and free-space requirements for any product review; a passing
fixture does not certify physical fit.
