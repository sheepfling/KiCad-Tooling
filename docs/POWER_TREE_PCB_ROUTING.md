# Power-tree PCB copper route

This route adds a source-bound PCB panel to the authored power-tree view. It
joins one selected authored rail to one retained native PCB capture; it does
not infer an electrical path from names or geometry.

## Route

1. The caller selects a project, saved electrical-analysis receipt, and exact
   authored rail ID. `load_electrical_view_evidence` validates the receipt and
   provides its captured requirements, analysis, source state, and optional
   observed netlist.
2. `load_pcb_connectivity_evidence` admits the optional PCB snapshot only from
   the receipt's declared artifacts. It checks the report's native command,
   project identity, current board, retained probe, toolchain, and zone-refill
   state. `CURRENT` means those identities match. `STALE` means a captured
   source or identity differs; `UNKNOWN` means the electrical receipt has no
   source-hash baseline; `UNAVAILABLE` means current source inspection failed.
   Missing native capture is `UNREVIEWED`.
3. `build_power_tree_pcb_overlay` receives the exact authored rail and typed
   `PcbConnectivityEvidence`. It joins each authored reference/pad to the
   snapshot, compares net, footprint, and DNP state, finds retained copper
   groups through `copper_components_for_pads`, and lists exact-net pads absent
   from the authored endpoint map. It returns one `PowerTreePcbOverlay`.
4. `build_power_tree_view` combines that projection with the existing netlist
   membership and authored budget records. Its `PowerTreeViewReport` keeps the
   snapshot, command, probe, and board identities plus the overlay rows and
   issues. CLI and MCP call the same operation.
5. Before the JSON receipt is written, the operation rechecks the analysis
   source and the captured PCB snapshot, probe, and command bytes. A freshness
   failure does not produce a completed JSON receipt.

## Native capture handoff

When a new PCB snapshot is produced, `pcb_return_path_capture.py` assembles the
ordered `native_pcb_probe*.py.in` fragments and runs them with the selected
KiCad 10 image. It captures the board and optional probe-request digests around
the command, requires an object-root JSON payload, adds image and probe
identity, and strictly validates `PcbConnectivitySnapshot`. The producer then
checks the board and request digests from typed snapshot fields. A failed
command does not produce a parsed snapshot; invalid JSON, schema data, or
source bindings fail capture. Saved-receipt admission remains the separate
`pcb_connectivity_evidence.py` owner described in step 2.

## Ownership

| Data or decision                                        | Owner                          |
| ------------------------------------------------------- | ------------------------------ |
| Analysis receipt and authored configuration             | `electrical_view_evidence.py`  |
| Native PCB probe capture                                | `pcb_return_path_capture.py`   |
| PCB capture admission and source freshness              | `pcb_connectivity_evidence.py` |
| Native connectivity freshness values                    | `pcb_connectivity_status.py`   |
| Snapshot-native pad, track, via, and zone relationships | `pcb_connectivity_snapshot.py` |
| Bounded copper-group projection                         | `pcb_copper_components.py`     |
| Authored rail to exact PCB endpoint comparison          | `power_tree_pcb_overlay.py`    |
| Power-tree orchestration and JSON report assembly       | `power_tree_view.py`           |
| Offline presentation                                    | `power_tree_view_html.py`      |

Keep authored endpoint matching out of the snapshot parser: the parser owns
native relationship integrity, while the overlay owns comparison with one
project's rail contract. Keep budget evaluation on the existing electrical
analysis owner. The report shows saved KiCad evidence and does not establish
manufactured continuity, current capacity, engineering approval, or permission
to build.

## Acceptance evidence

The view regressions cover a current capture, disconnected copper groups,
stale board identity, missing and mismatched pads, exact-net undeclared pads,
and CLI/MCP parity. A missing capture remains unreviewed. Broader physical
layout changes should extend this route only when a concrete user decision
needs them; they do not justify moving unrelated power or grounding behavior.
