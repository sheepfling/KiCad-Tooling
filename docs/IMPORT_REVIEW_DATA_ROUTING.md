# Import-review data route

## Purpose and boundary

Import review previews one selected external KiCad project and reports the
files, exclusions, project identity, declared toolchain, diagnostics, and CAD
dependencies. It does not copy project files or authorize a build. CLI and MCP
use the same `build_import_review` operation; applying a clear saved review is
a separate explicit operation.

## Route

| Stage             | Owner and input                                                                                                        | Contract and boundary                                                                                                                                                                                                                                                                                                           |
| ----------------- | ---------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Selection         | CLI `import-review` or MCP `export_import_review`; source path, project ID, and toolchain ID                           | The adapter checks its existing source-root and export permissions, then builds the same typed service request.                                                                                                                                                                                                                 |
| Preview           | `import_project(..., dry_run=True)` returns `ProjectImportReport`; `diagnose_import_request` consumes the same preview | The source project is not copied. `ProjectImportReport` freezes the included path/digest inventory and excluded-path reasons while preserving path-keyed JSON objects. `Sheetfile` relationships use stable captured schematic bytes. Before return, the importer rechecks source-tree membership and every included file hash. |
| Repository inputs | `import_review._repository_inputs`                                                                                     | Captures the discovery document, selected toolchain catalog, and optional repository layout as an immutable `SourceHashInventory`.                                                                                                                                                                                              |
| Typed freshness   | `ImportReviewFreshnessEvidence`                                                                                        | Retains the selected root, source, project/toolchain selectors, and complete typed `ImportReviewReport`. `verify()` repeats the preview and rejects any difference in source or repository evidence.                                                                                                                            |
| Rendering         | `render_import_review`                                                                                                 | The HTML uses the final receipt path recorded in `ImportReviewReport`; its digest is retained in `artifacts_sha256`.                                                                                                                                                                                                            |
| Publication       | `staged_source_bound_receipt`                                                                                          | HTML and `review.json` are written under a hidden same-filesystem stage. The captured inputs are rechecked after both writes; success atomically publishes the directory, and failure removes the stage and reserved final path.                                                                                                |
| Apply             | `apply_reviewed_import` and `import_project(expected_preview=...)`                                                     | Requires a `PREVIEW_CLEAR` receipt whose selected project, HTML digest, repository inputs, source file set, and copied hashes still match. The importer checks each copied byte during its own staged apply.                                                                                                                    |

## Result semantics

The report schema remains version `1` and retains `PREVIEW_CLEAR`, `NEEDS_WORK`,
and `UNSUPPORTED_FORMAT`. Only `PREVIEW_CLEAR` can enter the apply route.
Missing or nonportable dependencies remain visible in the review and do not
become an approval. A stale input fails review publication; the report is not
rewritten to look current.

The source preview's `copied_sha256` and `excluded` inventories are defensive
read-only maps after validation. JSON receipts preserve their existing object
shape, and the separate `ImportReviewReport` keeps the project, repository,
freshness, and publication identities needed by reviewed apply.

The source-mutation regression changes a selected schematic while HTML is
rendered. It verifies that the operation rejects the stale capture and leaves
neither a final receipt nor a staging directory. Existing CLI/MCP parity and
apply checks continue to exercise the same typed service and report contract.
The canonical preview also rejects source-tree membership or included-file
drift during its dry-run boundary, before an import review can be assembled.
