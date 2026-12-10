# Parts order-review data routing

Order review turns a selected project and observed native netlist into a
non-authorizing purchasing plan. It is a separate capability from choosing
catalog identities in the parts picker and from submitting a reviewed supplier
handoff.

## Route ownership

| Stage                 | Owner                                                                     | Responsibility                                                                                                                                                                                       |
| --------------------- | ------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Request               | `PartsPreparationRequest` in `parts_operation_models.py`                  | Bind project, output, optional saved native summary, preferences, quantity overrides, and runner selection.                                                                                          |
| Destination           | `planned_receipt` or MCP `fresh_output`; `publish_parts_order_review`     | Select a new ignored `build/` path, reserve it, and publish from a private same-filesystem stage.                                                                                                    |
| Input identity        | `PartsPreparationFreshnessEvidence` in `parts_preparation_publication.py` | Capture declared project-source hashes, repository/config/catalog/preference hashes, and selected saved-summary/netlist/command identity.                                                            |
| Native observation    | `contract_coach.capture` or `inspect_summary`                             | Admit a fresh exact-version export or a saved source-bound summary. Preserve failed native checks as reviewable evidence when the netlist admission succeeds.                                        |
| Purchasing projection | `parts_workflow.prepare`                                                  | Read components and approved catalog records, apply preferences, and build a metadata-only `PurchasingPlan`.                                                                                         |
| Publication           | `publish_parts_order_review`                                              | Rebind final paths, serialize report/text/page/CSV/manifest in staging, then check captured source and input freshness, validate exact serialized projections and inventory, and publish atomically. |
| Surfaces              | CLI `parts.py`, MCP `mcp_parts.py`, local `Assistant.prepare_order`       | Validate surface-specific permissions and call the same typed operation.                                                                                                                             |

The CLI, MCP, and assistant do not create the final order-review directory or
write report files themselves. The typed operation owns capture through final
publication. `parts_workflow.prepare` remains available as the lower-level
planning compatibility entry point for existing callers.

## Data and status contract

The freshness owner captures the project source inventory and the separate
repository inputs used by planning: discovery, part and toolchain catalogs,
project configuration, checks policy, and selected preferences. If a saved
native summary is selected, its summary, netlist, and netlist-command identity
are captured together. A fresh capture retains the exact netlist and command
records in the stage.

Before publication, the owner rechecks those identities after report, text,
HTML, CSV, and manifest serialization. The canonical `parts_workflow.prepare`
operation computes the plan. The publisher checks report hashes against the
captured inputs, checks generated CSV against the typed plan, verifies the
report and rendered views, and checks the complete staged file inventory.
Typed `PartsPreparationOperations` dependencies keep publication independent
from the planning module. Serialized report and nested evidence paths name the
final receipt, never its temporary stage.

The persisted `PurchasingReport` keeps `source_hashes` for authored project
bytes separate from `input_hashes` for catalogs, configuration, and selected
preferences. Both path-to-digest maps are defensively copied and frozen by the
report model, then serialized as the same JSON objects. Publication compares
them with the separately captured freshness evidence; staged artifacts remain
in their own receipt-relative inventory.

`PurchasingPreferences.digikey_skus` is an explicit `DigiKeySkuInventory`
keyed by component reference. Validation checks exact, unpadded supplier IDs
before the model freezes a defensive copy. The JSON field remains an object,
and preference writes, readback, and order review share that same contract.

`READY_FOR_ORDER_REVIEW` means catalog metadata and quantities are complete
enough for a human to inspect supplier results. It never authorizes purchase,
build, electrical approval, stock availability, price, or fit. A native
validation `FAIL` remains visible; it does not by itself suppress a plan when
the contract coach admits the source-bound netlist for review.

`NEEDS_PARTS` retains the incomplete plan and review BOM, but no supplier
order CSV. `BLOCKED` carries no plan or purchasing CSV. If inputs drift during
rendering, the publisher rewrites a coherent blocked receipt and retains
available native command/netlist diagnostics. If serialized bytes or the
artifact inventory do not match the bound report, publication fails and
removes both stage and reserved destination.

The manifest binds `report.json`, `report.txt`, `index.html`, and the CSVs.
The freshness owner separately binds copied native evidence and command files
and rejects unexpected files, directories, and symlinks.

`PartsPreparationFreshnessEvidence.captured_assets` keeps that receipt-relative
native-file inventory as the shared `PathDigestInventory` (path to digest).
The publisher freezes the map when it captures the staged files, then rechecks
each named file before publication. This map is separate from the project
source and planning-input inventories and does not change the serialized report.

## Verification

The existing parts workflow and CLI/MCP tests cover plan semantics, failed
native-check visibility, quantity preferences, and the shared typed operation.
The staged-publication regressions cover renderer-time preference drift,
blocked diagnostic retention, exact report inventory, and cleanup after staged
page tampering. Architecture tests guard the publisher's size and keep
publication out of the three surface adapters.

Full focused validation and the pinned Alphus re-sniff are recorded in the
[architecture execution plan](ARCHITECTURE_EXECUTION_PLAN.md) and
[Alphus quality-gate guide](ALPHUS_QUALITY_GATES.md).

The receipt-relative native, command, and generated files are captured as the
shared frozen `PathDigestInventory`; this remains separate from project-source
hashes. The updated architecture regression passes with the parts-picker owner
in the same test. The current v0.0.3 resniff found no new non-coverage
finding identity or gate; the source-test profile records both publication
owners as unverified on this dirty checkout.
