# Supplier analysis and timeline data route

This route covers comparison of saved supplier snapshots with a selected
purchasing receipt and the rendering of an ordered supplier-price timeline.
It does not fetch live quotes, convert currencies, or authorize purchasing or
build activity.

## Route stages

| Stage             | Owner                                                                                                                                                                                             | Captured or derived data                                                                                                                                                                                                                                                                      | State and failure meaning                                                                                                                                                                                                                                                   |
| ----------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Request           | CLI supplier-analysis and supplier-timeline commands; MCP compare-supplier-offers and export-supplier-timeline adapters                                                                           | Project ID, parts receipt, selected snapshots, timeline labels/order, as-of date, and maximum offer age                                                                                                                                                                                       | Both surfaces call the same typed service; export permission is checked by the adapter.                                                                                                                                                                                     |
| Input capture     | `supplier_analysis_inputs.load_supplier_inputs`; `project_source_identity.current_project_source_identity`; `project_source_hashes.capture_source_inventory_comparison`; `SupplierAnalysisInputs` | Parsed purchasing report and receipt digest; each selected snapshot's canonical path, parsed record, and digest; current source hashes and manifest digest from `CurrentProjectSourceIdentity`; typed expected/observed/missing/unavailable states for every recorded parts source/input path | At least two snapshots with unique paths and IDs are required. Receipts must be inside the configured build scope. CURRENT, STALE, and UNAVAILABLE source outcomes remain distinct and can be replayed from the retained comparison basis.                                  |
| Evaluation        | supplier_analysis.compare_supplier_snapshots; supplier_timeline.build_supplier_timeline; supplier_offer_calculations                                                                              | BOM quantities, currency-separated costs, snapshot freshness, validation issues, differences, ordered history, and unresolved references                                                                                                                                                      | STALE and FUTURE offer observations remain distinct. One-sided pairwise records are `NOT_RECORDED_BEFORE` or `NOT_RECORDED_AFTER`: snapshots do not declare complete offer coverage, so absence does not prove an addition or removal. Multiple currencies remain separate. |
| Freshness         | SupplierInputsFreshnessEvidence in supplier_analysis_inputs.py                                                                                                                                    | Root, project ID, selected parts receipt and ordered snapshot paths, plus the full captured SupplierAnalysisInputs value                                                                                                                                                                      | Re-reading inputs must equal the captured typed values. A change during report construction rejects publication; a source that was already stale at capture remains an explicit report issue.                                                                               |
| Retained evidence | read_regular_bytes in each supplier report service                                                                                                                                                | Exact parts receipt and snapshot bytes with their captured digests                                                                                                                                                                                                                            | A digest mismatch while copying rejects the report. The retained inputs are the bytes used by the report.                                                                                                                                                                   |
| Publication       | source_bound_receipt_publication.staged_source_bound_receipt                                                                                                                                      | Retained inputs, HTML, and the supplier-analysis.json or supplier-timeline.json report                                                                                                                                                                                                        | All files are written under a same-filesystem staging directory. Freshness is checked after serialization, then the directory is atomically published. Failure removes the stage and reserved final path.                                                                   |

## Report contract

Supplier-analysis schema version 4 persists the full parts-source freshness record and retains
`parts_source_current` as a consistency-checked compatibility field. Its
`SupplierSourceComparisonBasis` stores the current project manifest digest, current declared-source
hashes, and a `SourceInventoryComparisonBasis` with the exact expected and observed input hashes
plus missing or unavailable paths. The report validator verifies that the expected map is the
selected parts report's source/input map and replays the recorded freshness state. Supplier-timeline
schema version 3 uses the same basis. Analysis schema versions 1 through 3 and timeline versions 1
and 2 remain readable without a comparison basis. Analysis version 4 continues to record
one-sided offer presence without inferring that an offer was added or removed; older labels remain
available only when reading legacy reports. File names, output selection, and CLI/MCP inputs are
unchanged. Report artifact digests cover retained inputs and HTML; the JSON report records those
digests and the final output directory. Neither report grants purchasing, build, or design approval.

Timeline publication builds its retained-artifact index as
`dict[RepositoryPath, Digest]` while adding the HTML digest. The serialized
`parts_source_hashes`, `parts_input_hashes`, and `artifacts_sha256` fields use
the shared `SerializedPathDigestInventory` contract. Both report models copy
and freeze all three inventories during validation; their builders also freeze
the artifact map explicitly when installing it through `model_copy(update=...)`,
which skips Pydantic validators. The serialized fields remain ordinary
path-keyed JSON objects, and the report schema versions are unchanged.

The timeline preserves the caller's ordered labels and points. An absent offer
at a point stays absent in the series rather than being treated as zero or as
a stale value. Freshness is calculated from the selected as-of date and
maximum-age policy. Currency scopes remain separate in both services.

## Verification

The route's focused regressions prove that changing a selected snapshot during
HTML rendering rejects publication and leaves neither a final receipt nor a
staging directory. CLI/MCP parity and report-artifact digest checks continue to
exercise the existing consumer contracts. A shared regression checks that the
source, input, and artifact maps detach from caller-owned values, reject
mutation, and retain their JSON object shape after round trip. The typed
freshness owner and both uses of the shared staging publisher are guarded by
test_supplier_analysis_publication_architecture.py.

The supplier-analysis, supplier-timeline, and publication-architecture
selection passed 17 tests. Ruff check and format, targeted Pyright for the
four supplier modules, and Rumdl for this route page passed. A full project
Pyright run initially exposed four `RepositoryPath | None` values used to
rebuild catalog identities in hosted connector-return fixtures; those paths
now come from their captured catalog inputs, and the full project run reports
zero diagnostics. Alphus `pydantic-practices` and `input-contracts` are clear;
`runtime-types` retains its 39 existing errors. Full CI and the exact native
connector lane were not run.

## Current source-comparison basis

`project_source_hashes.capture_source_inventory_comparison` is the canonical
capture used here and by existing freshness checks. Expected-path comparisons
retain the source/input digest expected by the parts receipt, the current digest
when readable, and explicit missing or unavailable states. The supplier wrapper
also retains the selected project's current manifest digest and declared-source
inventory. It does not turn a stale parts receipt into a failure to render the
offer review: the status and issue remain visible, while the structured JSON
receipt contains the comparison needed to reproduce that status. The HTML gives
a count and manifest digest and links to the complete JSON basis.
