# Product variant BOM data route

This route compares two declared variants of one current authored product.
Each nested product-visual receipt retains the same product source revision,
while its variant population differs. The comparison is an authored BOM view;
it does not claim observed board population or authorize purchasing/building.

## Route stages

| Stage        | Owner                                                                                                       | Captured or derived data                                                                                                                 | State and failure meaning                                                                                                                                                                     |
| ------------ | ----------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Selection    | CLI `product-variant-bom`; MCP `compare_product_variant_bom`                                                | Product ID, two distinct declared variant IDs, optional output path                                                                      | Both surfaces call `compare_product_variants`; MCP additionally requires export permission and selects a fresh `view_id`.                                                                     |
| View capture | `product_variant_bom._capture_variant_views`; `product_visual.build_product_visual`                         | Two product-visual reports and retained product, index, catalog, projections, page, and source hashes                                    | Both views must bind the same product source revision and source-hash inventory. A mismatch rejects the comparison.                                                                           |
| Path binding | `product_variant_bom._capture_variant_view`                                                                 | Each report's final `before/` or `after/` output path, re-rendered HTML, and updated artifact hashes                                     | Nested outputs are physically staged under the outer receipt. The report records the final path so the saved identity remains correct after the outer directory is renamed.                   |
| Comparison   | `compare_product_variants`; `instance_states`; `part_differences`                                           | Retained product record, one parts repository capture, per-instance population/revision changes, and canonical BOM row changes           | Unknown catalog parts and unresolved product data keep the instance visible but block canonical BOM projection.                                                                               |
| Freshness    | Frozen `ProductVariantBomFreshnessEvidence` and `ProductVariantBomViewEvidence` in `product_variant_bom.py` | Checkout root, shared source hashes, both nested report digests, staged receipt paths, and each nested report's retained artifact hashes | The nested report bytes, every declared artifact, and current source hashes are rechecked after the outer report is serialized. A mismatch rejects publication.                               |
| Publication  | `source_bound_receipt_publication.staged_source_bound_receipt_from_factory`                                 | `before/`, `after/`, outer `index.html`, and typed `comparison.json`                                                                     | All files are created in one same-filesystem private stage. Freshness is rechecked before the complete directory is atomically published. Failure removes the stage and reserved output path. |

## State and authority boundary

The product and parts catalog remain authored repository inputs. Variant
population comes from the product's declared assembly hierarchy. `CURRENT`
means the selected source-backed data supports the canonical BOM projection;
`REVIEW` preserves the comparison while explaining why projection is
unavailable. These states do not establish actual PCB population, electrical
approval, purchase authorization, or manufacturing readiness.

The nested reports retain their own product-visual status and source hashes.
The outer report binds the exact serialized nested receipts. Moving the staged
directory into its final location does not rewrite their output identity.
Report schemas, filenames, output selection, and CLI/MCP operation contracts
remain unchanged.

The comparison reloads the staged `product.json` through
`product_source_inputs.capture_product_source`. Its named
`ProductSourceCapture` keeps the parsed source identity paired with the exact
bytes; variant comparison consumes `.source`. The tuple-returning
`read_product_source` remains available as a compatibility adapter.

## Digest-map contract

`ProductVisualReport`, its nested `ProductProjectIdentity` records, and the
outer `ProductVariantBomReport` retain source and artifact hashes as the shared
`SerializedPathDigestInventory` contract. Each model copies its input maps
into read-only views while the serialized fields remain ordinary JSON objects
keyed by the same repository-relative paths. Source hashes remain distinct
from staged artifact hashes.

`ProductVariantBomFreshnessEvidence` also takes a defensive read-only copy of
the shared source map. The product-visual and variant-BOM builders replace
artifact maps through `model_copy(update=...)`, which skips Pydantic model
validators, so those replacement maps are frozen explicitly before the report
is serialized or used by the final freshness check.

## Verification evidence

The focused product-visual and variant-BOM selection passed 29 tests,
including read-only map, serialization round-trip, staged-receipt mutation,
and CLI/MCP parity checks. Ruff and format checks passed; project-aware
Pyright reported zero diagnostics. The latest full 12-profile scan used the
pinned Alphus v0.0.3 and is recorded in the architecture execution plan and
Alphus gate log. Full consumer CI and exact native KiCad were not run.
