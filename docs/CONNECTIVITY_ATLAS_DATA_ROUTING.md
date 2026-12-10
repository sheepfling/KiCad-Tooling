# Connectivity Atlas data routing

## Purpose and boundary

Connectivity Atlas builds an offline searchable inventory from one selected
native netlist export. It preserves exact connected and unconnected pin
membership. It does not infer electrical paths, power topology, external
wiring, PCB copper continuity, approval, or build readiness.

## Route

| Stage           | Owner and input                                                                                               | Contract and boundary                                                                                                                                                                                                       |
| --------------- | ------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Request         | CLI `connectivity_atlas` or MCP `export_connectivity_atlas`; project ID, native summary path, optional output | Both adapters call `build_connectivity_atlas` and return the same typed report.                                                                                                                                             |
| Configuration   | `capture_project_configuration_by_id`                                                                         | Captures the selected registry entry, project manifest, checks contract, and toolchain catalog.                                                                                                                             |
| Native evidence | `read_bound_native_netlist`                                                                                   | Binds the selected summary, exact netlist bytes, command record, toolchain catalog, and declared project-source hashes.                                                                                                     |
| Projection      | `_atlas_records`                                                                                              | Produces bounded component and pin rows from the admitted `NetlistContract`; malformed references and oversized atlases fail closed.                                                                                        |
| Freshness       | `ConnectivityAtlasFreshnessEvidence`                                                                          | Retains the configuration capture, native summary path, and typed bound native evidence. `verify()` rechecks configuration, declared project sources, summary, netlist, and command bytes.                                  |
| Rendering       | `render_connectivity_atlas`                                                                                   | Renders the report with the final receipt path and retains the HTML digest.                                                                                                                                                 |
| Publication     | `staged_source_bound_receipt`                                                                                 | Writes HTML and `connectivity-atlas.json` into a private same-filesystem stage. After serialization, it verifies captured inputs and atomically publishes the directory. Failure removes the stage and reserved final path. |

## Result semantics

The report schema and CLI/MCP operation remain unchanged. Native summary
`PASS` or `FAIL` and exact pin-membership rows remain observations of the
captured native export; they do not become electrical or physical approval.
A source or artifact mutation during rendering rejects publication without
leaving a partial atlas.

The regression changes the selected toolchain catalog during rendering and
checks that both the final receipt and staging directory are absent after
rejection. Existing source and native-evidence checks continue to guard
admission before rendering.
