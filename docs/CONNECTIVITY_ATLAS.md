# Whole-design connectivity atlas

Export an offline, searchable view of every pin membership in a saved native
KiCad netlist:

```sh
kicad-team connectivity-atlas --root /path/to/project-checkout \
  --project controller \
  --native-summary build/native/controller/summary.json
```

The native summary may also be passed as its containing directory. The exporter
requires a current project source match, a retained KiCad version, and a
successful native netlist export command. It keeps the overall native summary
status and netlist-check findings visible because another native check can fail
while the netlist itself was exported successfully. MCP
`export_connectivity_atlas` calls the same typed service with `project_id`,
`native_summary`, and a fresh `view_id` when exports are enabled.

The page lists connected nets, individual connected pins, unconnected pins,
component identity, symbol and footprint names, DNP state, and any retained pin
function or electrical type. Search and state filters work offline. The JSON
receipt binds the page to the exact native summary, netlist, export command,
project source hashes, and selected KiCad version. Changed source or native
evidence stops export.

This is a native netlist membership view. Pins on the same component do not
establish a conductive path between its nets; the atlas does not infer power
topology, schematic intent, PCB copper continuity, external wiring, or
electrical approval. Use the single-net
[connectivity view](CONNECTIVITY_VIEW.md) when authored ground or power roles
and a selected component neighborhood are needed.
