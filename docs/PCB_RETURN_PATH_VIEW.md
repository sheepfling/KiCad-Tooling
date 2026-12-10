# Review an authored PCB return domain

Select one saved electrical analysis receipt and exact domain ID from its
project-owned `pcb_return_paths` requirements:

```sh
kicad-team pcb-return-path-view --root /path/to/project-checkout \
  --receipt build/electrical/<run>/electrical.json \
  --domain-id serial-returns --format json
```

The command writes a fresh ignored `build/pcb-return-path-view/` receipt with
an offline, layer-colored copper map and structured JSON. MCP
`export_pcb_return_path_view` calls the same typed service with `receipt`,
`domain_id`, and a fresh `view_id` when exports are enabled.

The view joins one authored return domain to its retained electrical report,
requirements, PCB snapshot, native probe, command receipt, and selected board
source. It shows exact endpoint identity, fitted state, captured copper
components, track layers and widths, via layer spans, and filled-zone islands.
An open domain appears as separate copper groups. Authored net-tie pad groups
remain distinct and are shown with their retained native check.

Missing PCB evidence stays `UNREVIEWED`. A snapshot that no longer matches the
selected board, native probe, KiCad version, pinned image, or source checkout
stays visible as `STALE`; its captured connectivity result is shown separately.
The view does not run KiCad or alter the design.

Pad circles mark native centers, not pad outlines. Captured tracks and filled
zones describe KiCad connectivity at capture time; they do not establish
manufactured continuity, current capacity, thermal performance, or engineering
approval. For schematic-level rail membership and budgets, see
[the power-tree view](POWER_TREE_VIEW.md).

For the contributor-owned evidence and publication route, see
[PCB Return Path View data routing](PCB_RETURN_PATH_VIEW_DATA_ROUTING.md).
