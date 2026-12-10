# Product revision BOM data route

This route compares two explicitly selected saved product-visual receipts.
Each receipt owns a historical product record, parts catalog, instance list,
and source-hash inventory. The comparison never rebuilds an older BOM from the
live product or parts catalogs.

## Route stages

| Stage           | Owner                                                                                     | Captured or derived data                                                                                                                                        | State and failure meaning                                                                                                                                                                                                                                           |
| --------------- | ----------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Selection       | CLI `product-revision-bom`; MCP `compare_product_revision_bom`                            | Explicit baseline and candidate product-visual receipt paths                                                                                                    | Both surfaces call `compare_product_revisions`; MCP additionally requires export permission and chooses a fresh `view_id`.                                                                                                                                          |
| Receipt loading | `product_revision_bom._load_view`; `SavedProductView`                                     | Receipt digest and report; retained product, parts catalog, page, and other declared artifact hashes; product/variant identities; occurrence index; saved parts | The selected receipt must remain under the checkout build scope. Missing or changed artifacts, mismatched identities, or a different product ID reject comparison.                                                                                                  |
| Source relation | `product_revision_bom._source_relation`; `ProductRevisionSnapshot`                        | Each saved view's own source-hash inventory compared with current authored source                                                                               | `CURRENT` means all recorded source hashes match. `HISTORICAL` means a recorded source differs or is missing. `UNAVAILABLE` means the comparison cannot establish the live relation. These values do not replace the saved view's own `CURRENT` or `REVIEW` status. |
| Comparison      | `compare_product_revisions`; `product_variant_bom.instance_states` and `part_differences` | Added/removed/changed instance paths and, when both saved views permit it, canonical part quantity and revision differences                                     | Historical saved inputs stay paired with their own saved revisions. If either saved view lacks its catalog, both sides are compared without catalog-derived IDs or revisions; instance deltas remain, but canonical BOM projection is unavailable.                  |
| Freshness       | Frozen `ProductRevisionBomFreshnessEvidence` in `product_revision_bom.py`                 | Checkout root, exact selected receipt paths, and both fully loaded `SavedProductView` values                                                                    | The same receipts and retained artifacts are reloaded before staging and after serialization. A receipt, artifact, identity, or source-relation change rejects publication; an already historical view remains valid if its captured state is unchanged.            |
| Publication     | `source_bound_receipt_publication.staged_source_bound_receipt`                            | `index.html` and typed `comparison.json`, with the HTML digest in the report                                                                                    | Both files are serialized under a same-filesystem staging directory. Freshness is rechecked before the staged directory is atomically published. Failure removes the stage and reserved output path.                                                                |

## State and authority boundary

The saved view's `view_status` describes the original visual review. Its
`source_relation` separately describes how that saved source inventory relates
to the current checkout. A `HISTORICAL` or `UNAVAILABLE` live-source relation
does not erase the retained data or relabel it as current. Canonical projection
uses the exact product and parts catalog retained by each selected view, never
the live catalogs.

When either saved view lacks its retained parts catalog, both sides omit
catalog-derived part identifiers and revisions. The comparison still uses the
saved instance path, item, quantity, and population on each side, so catalog
availability on only one side cannot make an unchanged instance appear
`CHANGED`. Such a report remains `REVIEW` and contains no canonical BOM part
rows. `ProductRevisionSnapshot` requires the optional catalog path and digest
to be present or absent together; a report may claim `bom_projection` only when
both saved views are current and retain their catalogs.

`COMPARED` means the requested saved inputs support the authored BOM
comparison. `REVIEW` means one or more saved-view issues prevent canonical
projection. Neither state validates observed board population, approves part
substitutes, or authorizes purchasing or builds.

The report schema, artifact names, output selection, CLI/MCP contract, and
serialized instance-path strings remain unchanged.

## Output digest inventory

`ProductRevisionBomReport.artifacts_sha256` uses the shared
`SerializedPathDigestInventory`. Model validation copies and freezes the map;
the serialized `comparison.json` remains a path-keyed JSON object. The service
installs the generated `index.html` digest through `model_copy(update=...)`,
which skips Pydantic validators, so it freezes that replacement explicitly.
The output-page digest remains separate from each saved view's receipt digest,
source hashes, and retained artifact digests.

`product_revision_bom._load_view` reloads the retained `product.json` through
`product_source_inputs.capture_product_source`. The named
`ProductSourceCapture` pairs the parsed source identity with those exact bytes;
the revision comparison uses `.source` to verify the saved view's product
identity. The tuple-returning `read_product_source` remains available as a
compatibility adapter.

## Verification evidence

The revision-BOM and publication-architecture selection passed eleven tests,
including CLI/MCP parity, a mutation-during-render regression, and typed frozen
artifact-map construction and serialization. Changing a selected saved-view
receipt after rendering begins rejects publication and leaves neither the final
receipt nor staging residue. The architecture selection guards the frozen
typed freshness owner, immutable digest inventory, and use of the shared
publisher.
