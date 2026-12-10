# Product visualization data routing

## User decision and authored intent

Product visualization renders one explicitly selected product and variant. It
shows authored assembly, relationship, and harness data. An optional mapping
of project IDs to retained electrical receipts adds project-local board
endpoint observations. The view does not establish cable continuity, physical
fit, manufacturing readiness, or release approval.

The selected product index entry and `product.json` define the product and
variant. The configured parts and interfaces catalogs define validation
references. The discovery registry and captured project configurations define
related board identities and source scopes. Selected electrical receipt paths
are explicit inputs; the operation never chooses a latest run implicitly.

`PcbConnectivityEvidenceStatus` distinguishes an exact current capture, a
changed captured source, a missing source-hash baseline, an unavailable source
inspection, and a missing native snapshot. These native freshness states remain
separate from the product project's report disposition.

## Route

| Stage                       | Owner and input                                                                                                             | Contract and boundary                                                                                                                                                                                                                                                                                                |
| --------------------------- | --------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Request                     | CLI and MCP pass product ID, variant ID, optional output, and optional project-to-receipt mapping to `build_product_visual` | Both adapters use the same typed service. Product and variant IDs resolve against the captured product index and record.                                                                                                                                                                                             |
| Authored product sources    | `ProjectRegistrySnapshot`, `ProductIndexDocument`, `ProductSourceIdentity`, and `ProductCatalogInputs`                      | The index, product, parts catalog, interfaces catalog, and discovery configuration retain exact repository paths and captured digests. Product, selected index, and parts-catalog bytes are retained beside the report; the interface catalog is source-bound by path and digest.                                    |
| Supporting product files    | `product_validation_inputs.capture_product_supporting_files`; `ProductSupportingFileCapture`                                | Every referenced evidence document and mechanical drawing has a stable digest or an explicit `MISSING`/`UNAVAILABLE` state. The same capture feeds policy checks and final freshness. Present support-file digests are included in report source hashes.                                                             |
| Related project sources     | `ProjectConfigurationSelection` and `ProductProjectIdentity`                                                                | Selected configurations share one registry and toolchain capture. Each project reports `CURRENT`, `MISSING`, or `UNAVAILABLE`; source inventories remain project-scoped.                                                                                                                                             |
| Optional board observations | `ProductHarnessObservationCapture`                                                                                          | Only explicitly selected receipts are inspected. The `pcb_connectivity_status.py` owner supplies the closed `PcbConnectivityEvidenceStatus`; missing, stale, ambiguous, unavailable, and external endpoints remain distinct, and board-local net names are not joined across projects.                               |
| Freshness                   | Frozen `ProductVisualFreshnessEvidence`                                                                                     | Retains the registry, catalog pair, index, product identity, project selection and identities, and observation capture. `verify()` rechecks every source and selected receipt. No native status is stored when the selected receipt cannot be checked for a PCB snapshot.                                            |
| Projection                  | `ProductVisualReport`, `system_view`, and `harness_schedule`                                                                | `CURRENT` means the authored projection has no blocking product issues; `REVIEW` keeps an authored review page while canonical projections are unavailable. Neither value is engineering approval.                                                                                                                   |
| Publication                 | `staged_source_bound_receipt`                                                                                               | Retained source files, optional projections, HTML, and `product-visual.json` are written under a private same-filesystem stage. The report records the final path and artifact digests. A final freshness check runs after serialization; a stale input or write failure removes the stage and reserved destination. |

## Output and consumers

The receipt contains `product.json`, `product-index.json`, and
`parts-catalog.json`; `system.json` and `harness-schedule.json` are included
only when the authored product validates for projection. `index.html` and
`product-visual.json` are generated from the same captured values. The report
schema, CLI arguments, MCP operation name, output layout, and authored status
semantics remain unchanged.

The downstream variant and revision BOM comparisons consume saved typed
product-visual reports and recheck their recorded source identities. CLI/MCP
parity remains covered by `tests/test_product_visual.py`.

`product_source_inputs.capture_product_source` returns a named
`ProductSourceCapture` containing `source` and the exact `content` bytes. The
capture checks that the bytes match the source digest. Product visualization
retains both fields; variant and revision BOM comparisons consume the source
identity from the same owner. `read_product_source` remains a tuple-returning
compatibility adapter for existing callers.

Synthetic mutation controls verify that a catalog edit during rendering rejects
publication without a final receipt or staging residue. The opt-in exact-native
acceptance remains under `tests/test_product_visual_native.py`; it establishes
only board-local native observations for its selected template fixture.

The supporting-file capture is shared with `ProductRepository` validation and
is retained by `ProductVisualFreshnessEvidence`. The staged publisher rechecks
the same evidence and drawing paths after serialization. Missing or unreadable
references remain visible as `REVIEW` issues; a change during rendering rejects
publication without leaving a final receipt or staging directory.

## Digest-map contract

`ProductProjectIdentity.source_hashes` and `ProductVisualReport.source_hashes`
use the shared `SerializedPathDigestInventory`. `ProductVisualReport` also uses
that contract for `artifacts_sha256`, whose keys are relative artifact paths.
The models defensively copy and freeze these maps, including project maps
nested in a report. Their JSON representation remains a path-keyed object, and
authored source identity stays separate from generated artifact identity.

The builder supplies its rendered artifact inventory through
`model_copy(update=...)`, so it freezes that replacement map before writing the
receipt. Downstream variant and revision BOM comparisons can then recheck the
same immutable source and artifact inventories retained in the saved report.
