# Review an authored power rail

Select one saved electrical analysis receipt and the exact rail ID from its
project-owned `power_connectivity` requirements:

```sh
kicad-team power-tree-view --root /path/to/project-checkout \
  --receipt build/electrical/<run>/electrical.json \
  --rail supply --format json
```

The command writes a fresh ignored `build/power-tree-view/` receipt with an
offline source → rail → load page and structured JSON. MCP
`export_power_tree_view` uses the same typed service with `receipt`, exact
`rail`, and a fresh `view_id` when exports are enabled.

The view reads the authored source groups, their `all` or `any` selection rule,
load endpoints, and exact net from the saved requirements. It checks every
retained artifact hash. If a ready native netlist observation is available, it
uses the existing power-connectivity checks for each source group and load and
shows each declared pin as matched, different, missing, unconnected, or
ambiguous. Pins observed on the selected rail but absent from its authored map
appear separately as undeclared. Without a usable native observation, the
relationships and pins remain `UNREVIEWED`.
Each endpoint also shows the authored and observed symbol and footprint, plus
the observed DNP flag when available. An `any` source group can pass while an
unused alternative is disconnected or DNP; that alternative stays visible.

When that same electrical receipt retains `pcb-connectivity/snapshot.json`, the
view also shows a native PCB copper panel. Each authored endpoint is joined by
its exact reference/pad to the snapshot and checked against the authored net and
footprint. The panel shows DNP state, exact-net pads outside the authored map,
and layer-aware SVGs and inventories for captured connected copper groups. The
board identity, native KiCad version/image, snapshot freshness, and capture
issues are shown with the groups. Missing snapshots remain `UNREVIEWED`; stale
snapshots remain visible with their stale status. This panel is available only
for a rail with an authored `power_connectivity` endpoint map. Its endpoint
table scrolls within the panel on narrow screens to keep the page itself within
the viewport.

If the same saved contract has an authored power budget, the page also shows
the nominal voltage, steady and startup demand, limits, and the existing budget
check calculations. These are calculated from declared loads; they are not measured
current. The page shows whether the analysis's recorded source inventory still
matches the current checkout, is stale, was not recorded, or is unavailable.
Historical netlist evidence remains labeled as such when the source has changed.
The saved analysis's overall status is shown separately from the selected rail.

This review compares authored source/load intent, schematic netlist membership,
exact project-scoped PCB copper observations when available, and authored budget
math. Copper groups describe KiCad's retained board model; they do not prove
manufactured continuity, current capacity, component behavior, thermal margin,
or engineering approval. The view does not infer a required power path from a
signal name.
