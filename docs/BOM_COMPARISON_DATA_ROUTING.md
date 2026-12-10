# Saved parts BOM comparison data route

This route compares two explicitly selected, saved parts-planning receipts.
It preserves the plans and source hashes recorded by each receipt, including
historical inputs. It does not rerun parts capture or require either saved
source inventory to match the current project.

## Route stages

### Selection and admission

The CLI and MCP operation both call `bom_compare.compare_bom`. The service
resolves the selected project and loads each report through
`parts_receipts.read_parts_receipt`. Admission binds the exact report bytes,
project ID, receipt directory, saved plan, source/input hash inventories, and
the receipt's retained `netlist.xml` digest. A present parts-artifact manifest
is also checked. Both selections must identify distinct reports under this
checkout's `build/` tree.

### Comparison

`_references` derives per-reference population, part identity, revision,
value, footprint, and issue codes from each saved plan. `_compare` keeps these
reference changes available independently from grouped purchasing quantities.
Grouped quantity deltas are available only when every fitted component in both
plans maps exactly once to a consistent purchasing line: the line's references,
part identity, footprint, value group, per-board count, required count, spares,
and total must agree with the retained plan. `quantity_comparison_status` is
`AVAILABLE` when both plans satisfy that contract. If a fitted reference is
unresolved, omitted, duplicated, or inconsistent, the report uses
`INCOMPLETE_PLAN` and emits no grouped quantity deltas; it does not reinterpret
an omitted line as a part removal. This availability is independent of the
overall `NEEDS_PARTS` status, which may reflect other review findings.

The comparison report schema is now version 2. Schema-1 reports remain
readable with an unrecorded quantity-coverage status; new schema-2 reports
require that status and reject quantity rows when coverage is incomplete. The
report retains each receipt's own source-hash inventory and labels whether the
recorded path sets match.

`PurchasingReportStatus` is owned by the purchasing-report model and reused by
`BomComparisonReport.before_status` and `after_status`. The serialized
comparison therefore preserves the closed `BLOCKED`, `NEEDS_PARTS`, and
`READY_FOR_ORDER_REVIEW` values; it cannot widen them to arbitrary text.

The HTML view escapes authored values and groups fitted, excluded/DNP, and
unresolved references. It identifies the saved receipt digests and states,
shows the recorded source hashes, and labels the comparison as review-only.

### Freshness and publication

Frozen `BomComparisonFreshnessEvidence` retains both `LoadedReportReceipt`
values, the derived report, checkout root, and staged directory. Immediately
before publication it reloads both receipts through the same admission path,
which rechecks report bytes and each retained netlist. It also confirms that
the report still represents the selected plans and receipt identities, then
checks the exact rendered HTML, serialized JSON, artifact digest, and complete
two-file stage inventory.

`staged_source_bound_receipt_from_factory` keeps `index.html` and
`comparison.json` in a private same-filesystem directory and atomically
publishes them only after verification. A late input change or staged artifact
mutation removes both the stage and reserved final output. The report records
the final output path before serialization.

## State and authority boundary

Recorded `source_hashes` describe the source revisions used to create each
saved plan. They are comparison data, not a claim that either revision is
current. This allows an unchanged historical receipt to be compared without
silently rebuilding it from today's source or catalog.

The report has `variant_scope: NOT_RECORDED` because parts receipts do not
carry the product-variant context needed to assert a variant comparison. BOM
comparison does not validate observed board population, approve substitutions,
authorize purchases, authorize builds, or establish manufacturing readiness.

## Verification evidence

The focused BOM comparison, publication, purchasing, and model-ownership
selection passed 34 tests and 69 subtests. It includes CLI/MCP parity, late
saved-receipt mutation, staged-page tampering, historical source hashes, and
rejection of unknown serialized status on either side of the comparison. Ruff,
project-aware Pyright, and Rumdl on this route page passed. The complete
Alphus v0.0.2 re-sniff and
current gate review are recorded in
[`ALPHUS_QUALITY_GATES.md`](ALPHUS_QUALITY_GATES.md); the architecture
execution plan and backlog record this route's dated results.

## Quantity coverage update (2026-12-05)

Schema-2 comparison receipts now expose quantity coverage explicitly. A fitted
reference that lacks a consistent purchasing line makes grouped quantity deltas
unavailable while leaving per-reference changes visible. Complete plans still
permit quantity comparison even when an unrelated purchasing finding leaves a
plan at `NEEDS_PARTS`. Schema-1 saved reports remain readable, with their
quantity-coverage status left unrecorded.

The BOM comparison, publication, and architecture selection passed 12 tests
after the final regression-fixture update. A broader BOM and surface selection
passed 45 tests before that fixture-only refinement. Ruff and project-aware
Pyright passed, and the updated route page passed Rumdl.
