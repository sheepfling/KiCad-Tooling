# Parts picker data routing

The parts picker projects reviewed catalog choices for the current project,
retains source-bound native netlist evidence, and publishes a local choice
page. It ends before a user submits a selection map to the separate preview
and apply operations.

## Route ownership

| Stage                | Owner                                                                      | Responsibility                                                                                                                                                                                                         |
| -------------------- | -------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Destination          | `parts_workflow.planned_receipt` or MCP `fresh_output`                     | Reserve a fresh path below ignored `build/` without creating the visible receipt.                                                                                                                                      |
| Source capture       | `capture_part_cad_source_snapshot` in `part_selection_sources.py`          | Capture project configuration and declared source hashes, discovery/catalog/toolchain/interface/release-policy inputs, project manifests, optional purchasing preferences including absence, and eligible CAD sources. |
| Native observation   | `contract_coach.capture` or `inspect_summary`                              | Capture a fresh native export or admit a saved summary and sibling netlist. Retain command records, summary/netlist identity, native status, and diagnostic artifacts.                                                 |
| Candidate projection | `create_picker` and `picker_choices` in `part_picker.py`                   | Require matching editable/native component inventories; offer exact symbol/value matches with approved catalog identity, reviewed CAD binding, and a resolvable model.                                                 |
| Shared publication   | `prepare_picker_receipt` in `part_picker_publication.py`                   | Run CLI, MCP, and local-assistant requests through one private same-filesystem stage, bind final paths, recheck captured inputs and projection, verify all staged bytes and inventory, then publish atomically.        |
| Presentation         | `save_picker`, `picker_text`, and `render_picker` in `part_picker_view.py` | Serialize the typed report, text summary, browser page, and empty selection draft from the same report. Browser choices download a selection map; they do not edit project files.                                      |
| Apply lifecycle      | Existing selection preview/apply services                                  | Independently validate source preconditions and locked assignments before project edits.                                                                                                                               |

CLI, MCP, and the local assistant call `prepare_picker_receipt`; they do not
own separate capture-to-render sequences. `create_picker` accepts the source
snapshot captured by the publication owner so initial candidate evaluation
and final freshness validation use the same captured preconditions.

## Data and status contract

The source snapshot binds project configuration, manifests, declared project
files, catalog state, preferences, and eligible CAD sources. Native netlist
evidence binds the report to the observed netlist and retained command or saved
summary. The report and nested evidence paths name the final receipt even
though all writes happen in a temporary sibling directory.

`READY` retains reviewed choices and an empty `selection-draft.json`.
`NEEDS_CATALOG` retains the empty selection template and explains which
component identities lack usable catalog choices. `BLOCKED` contains no
selection template or draft. A native `FAIL` can remain reviewable when the
existing contract coach admits the captured evidence as `READY_FOR_REVIEW`;
it does not grant electrical or purchasing approval.

If captured inputs change during rendering, the publisher removes all
interactive choices and publishes a coherent `BLOCKED` receipt. Captured
native and command artifacts remain only as diagnostics. A mismatch in the
staged report, page, draft, or exact artifact inventory aborts publication and
removes both stage and reserved destination. Unexpected writer failures take
the same cleanup path.

`PartPickerFreshnessEvidence.captured_assets` retains the staged native,
command, and selection-draft files in the shared `PathDigestInventory` (path
to digest). The owner freezes the map at capture and rechecks each file before
publication. It remains distinct from authored project-source hashes and does
not add fields to the public report.

No picker status authorizes purchasing, electrical approval, or a build.
Selection preview and apply remain separate operations with their own source
precondition and locked-plan checks.

## Verification

`tests/test_part_picker_publication.py` covers successful inventory and final
path binding, source drift during render, saved-summary mutation, staged-page
tampering, render failure cleanup, retained native diagnostics for blocked
capture, and path validation. The CLI/MCP semantics remain covered by
`tests/test_parts_extensions.py`; MCP safety and capability registration are
covered by the dedicated parts selectors.

The picker, CLI/MCP, assistant, capability, and parity selection passed 137
tests and 167 subtests. After adopting the shared `PathDigestInventory`, the
parts-operation architecture selection passes 10 tests; Ruff and project-aware
Pyright report no issues for the touched modules. The current v0.0.3 resniff
found no new non-coverage finding identity or gate. Its source-test profile
records both publication owners as unverified on this dirty checkout. Exact
native KiCad and full CI were not run. The scan is
recorded in [`ALPHUS_QUALITY_GATES.md`](ALPHUS_QUALITY_GATES.md).
