# Architecture execution plan

**Current as of 2026-12-10 10:24 UTC.** This is the active queue for the
architecture goal. The [architecture backlog](ARCHITECTURE_BACKLOG.md) retains
dated decisions and verification records; the [capability map](ARCHITECTURE_MAP.md)
describes current owners. Route-specific contracts remain in the linked
data-routing documents.

Project inspection now emits schema 65 when it retains per-violation PCB DRC
exclusions. Schema 65 replays the complete exclusion projection and carries
the schema-64 custom-rule and schema-63 global-severity scans. Schema 64
replays all seven custom-rule finding families from the typed `.kicad_dru`
declaration inventory and binds paired project and board sources for supported
text-variable review; schema 63 replays all eight global-severity families
from typed, source-bound `.kicad_pro` settings. Schema 60 preserves existing
generic report contracts; schema 59 reuses retained
normalized netlist and source-matched connector coverage to replay seven
netlist-backed return rule families through their existing candidate owners;
`connector.return_distribution` keeps its authored-coverage replay route.
Schema 58 retains the USB peer and Ethernet replay sources; schema 57 remains
readable with its legacy I3C source field and replay contract. Schema 56 also
replays connector return-scope singleton findings from retained normalized
netlist input. Earlier report routes retain their own schema contracts. See
the [design-lint data-routing record](DESIGN_LINT_DATA_ROUTING.md)
and the latest dated checkpoint below. Module movement follows explicit
evidence ownership; no line-count-driven split was made.

The DRC routes use schema versions 63, 64, and 65 because schema 60 already
protects existing saved-report replay contracts. Schema versions 60 through
62 remain readable; the route change does not discard earlier reports.

The custom PCB DRC report route is implemented with schema-64 replay and preserves current per-rule
version eligibility, distinguishes absent and authored-empty files, and binds supported
text-variable findings to both project and board sources. See the
[custom DRC route](DESIGN_LINT_DATA_ROUTING.md#custom-pcb-drc-rule-scan-and-replay-schema-64).

Schema 65 now retains and replays the per-violation exclusion inventory through
the existing predicate owner. The schema-55 PCB measurement cohort maps its
five active predicate owners directly to catalogued fault, control,
metamorphic, and saved-report replay tests. A new cross-rule source-map
integrity test derives expected test modules from every active rule's
catalogued fault, control, and metamorphic references, then checks them against
the direct implementation-owner rows in `quality-gates.toml`. The focused
source-map and selector selection passed 46 tests on this checkout and
supersedes the stale note that five active PCB owners lacked source rows. This
verifies declared routes, not that those tests executed
against a revision-matched source tree. The differential-pair and signal-path
DRC coverage owners also map to catalogued tests and exact-version native
fault/control lanes. See the [exclusion replay
contract](DESIGN_LINT_DATA_ROUTING.md#pcb-drc-exclusion-report-replay-schema-65)
and [PCB replay](DESIGN_LINT_DATA_ROUTING.md#pcb-measurement-saved-report-replay-schema-55).

## Current route status — native runtime replay (implemented 2026-12-10)

The native-runtime receipt now retains a hash-locked wheelhouse and the
verification manifest selectively indexes it as `native-runtime` artifacts.
The installed `policy-deps/` overlay remains excluded from the review
inventory. Receipt schema 2 captures wheel identity, exact ABI tags, hashes,
lock identity, and preparation pip version; the existing manifest wire schema
and environment integrity checks remain intact. The bundle cap is 64 MiB, and
the replay contract is documented in
[`DIAGNOSTICS_DATA_ROUTING.md`](DIAGNOSTICS_DATA_ROUTING.md).

The route is limited to reconstructing third-party dependencies inside the
same digest-pinned image with the exact source checkout. It does not capture
the image layers or source tree. The next route priority is still SA-09
project-owned part-review evidence: `PartRecord.status=APPROVED` is authored
input, not independent review proof. Do not add generic reviewer fields to
`PartRecord` without a real consuming project's evidence record, named
reviewer, and project/cohort scope.

## Decision order

For each capability change, establish this route before considering code
movement:

1. Name the user decision and project-authored intent.
2. Name the source and tool evidence, including capture identity and freshness.
3. Define the typed handoff, result, and meanings for absent, pending, blocked,
   stale, and observed states.
4. Trace evaluation into the report, disposition, receipt, and CLI/MCP/CI
   consumers.
5. Implement at the owner that follows from the route, then add the narrowest
   regression that proves its boundary.

The dependency order is **SA-01 / SA-03 / SA-04 → SA-05 / SA-06 → SA-07 →
SA-08**. SA-09 journeys validate each stable tranche and provide end-to-end
acceptance evidence. This is an order of decisions and evidence, not a demand
to finish every audit in one pass.

The 3D export receipt route now defensively freezes its captured source,
command, and retained-artifact indexes while preserving the schema-v1 JSON
objects. See [3D export data routing](THREE_D_EXPORT_DATA_ROUTING.md).

The foreign PCB import route now freezes retained command evidence through
the shared command inventory while preserving its JSON object shape, schema
hash, and review-required disposition. See
[foreign PCB conversion data routing](FOREIGN_PCB_CONVERSION_DATA_ROUTING.md).

`ProductRepository` now verifies that its derived product-to-project scope
matches the captured `ProductIndexDocument` before generation or release
consumers can route projects from it. The scope map uses the shared
`Identifier` type and is frozen after validation. See the
[generation output route](GENERATION_OUTPUT_DATA_ROUTING.md) and the latest
architecture backlog checkpoint.

## Workstream status

| Workstream                     | State                        | Current evidence and next condition                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| ------------------------------ | ---------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| SA-01 — data routes            | Active                       | project_source_identity.current_project_source_identity owns shared project identity capture; report_receipt_access.selected_report_receipt_path owns safe generated-report selection and bind_report_receipt_directory returns typed MATCHED, DIFFERENT, or INVALID path identity; project_source_hashes.compare_source_inventory_freshness returns typed CURRENT, STALE, or UNAVAILABLE evidence for explicit exact-inventory or expected-path comparisons. Repository static pipeline, native validation, retained native evidence, hosted candidate CI, and test expectations use typed source capture with consumer-owned policies. Selected-project portable reports carry a full checkout-input comparison and require STABLE for PASS; `ProjectTestsReport.commands` freezes the shared command-evidence inventory; `ProductPolicyReport.open_items` and authored `Variant.board_variants` are defensive read-only object indexes; see [project static pipeline route](PROJECT_STATIC_PIPELINE_DATA_ROUTING.md). Project-verification schema 2 now closes PASS over stable checkout evidence and all stages required by portable, native, or electrical depth; schema 1 remains readable. See [project verification route](PROJECT_VERIFICATION_DATA_ROUTING.md). Review handoff preserves findings-integrity separately from current-checkout source relation. Prepared-corpus runs preserve stage labels and validate closed lifecycle receipts; see CORPUS_REHEARSAL.md. Supplier analysis and timeline reports freeze source, input, and artifact digest inventories, retain the comparison basis that replays CURRENT, STALE, or UNAVAILABLE, and keep path-keyed JSON maps; parts order review and parts picker retain receipt-relative staged artifacts through the shared `PathDigestInventory`; product visual, variant BOM, measured-series imports and comparisons, and connectivity views freeze report maps; Connectivity View passes immutable `ConnectivityViewRequest` from CLI and MCP adapters into one service and retains the selected receipt path and digest; physical voltage and thermal reviews freeze artifact maps while preserving their JSON object shapes; electrical charts and AC comparisons freeze output and per-run input maps with the same JSON compatibility; Grounding View freezes its generated-page digest and keeps source freshness separate from observation state; PCB Return Path View freezes its generated-page map while preserving source, native, and connectivity status as distinct facts; Product Revision BOM freezes its generated-page digest map while preserving saved-view identities; Findings View freezes source/output digest inventories, captures typed source freshness, and rechecks inputs after staged publication; ProjectImportReport freezes copied-source digests and excluded-path reasons for import review and diagnostics; retained generation snapshots freeze check/source/artifact inventories while preserving schema and artifact-integrity-only verification; 3D model-population reports freeze captured model-source digest inventories while keeping per-footprint assignment identity in the locked map. See [3D model population routing](MODEL_POPULATION_DATA_ROUTING.md). See [Findings View data routing](FINDINGS_VIEW_DATA_ROUTING.md), [product revision BOM data routing](PRODUCT_REVISION_BOM_DATA_ROUTING.md), [PCB Return Path View data routing](PCB_RETURN_PATH_VIEW_DATA_ROUTING.md), [supplier route](SUPPLIER_ANALYSIS_DATA_ROUTING.md), [parts order-review route](PARTS_ORDER_REVIEW_DATA_ROUTING.md), [parts picker route](PART_PICKER_DATA_ROUTING.md), [product visual route](PRODUCT_VISUAL_DATA_ROUTING.md), [variant BOM route](PRODUCT_VARIANT_BOM_DATA_ROUTING.md), [connectivity view route](CONNECTIVITY_VIEW_DATA_ROUTING.md), [measured-series route](MEASURED_SERIES_DATA_ROUTING.md), [physical voltage route](PHYSICAL_VOLTAGE_DATA_ROUTING.md), and [thermal review route](THERMAL_REVIEW_DATA_ROUTING.md), plus [electrical analysis routing](ELECTRICAL_ANALYSIS_DATA_ROUTING.md) and [Grounding View data routing](GROUNDING_VIEW_DATA_ROUTING.md). STM32/CubeMX schema 39 replays each retained candidate projection; schema 38 remains compatible. Mapped power-sequence replay uses schema 40; regulator-feedback projection replay uses schema 41, with schema 40 preserving evidence-only compatibility. Schema 55 now replays saved PCB measurement findings from typed retained coverage through the live translator; schema 54 remains readable. Schema 60 replays differential-pair and signal-path DRC findings from typed source-bound coverage; schema 59 remains compatible. Continue the dependency-ranked route audit by decision facts lost, replayability, ownership, and consumers; do not split by line count. |
| SA-02 — capability map         | Complete at documented level | The map has live owner and representative-route checks. Extend it when an owner or operation changes; do not duplicate the full `tool-surfaces.json` inventory.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           |
| SA-03 — evidence lifecycle     | Active                       | Retained evidence, simulator invocation, artifact identity, command-result capture, and report freshness have named owners. Simulator setup distinguishes missing executable, exact match, version mismatch, command failure, timeout, and startup failure; its typed probe evidence is retained in hosted logs before source-build fallback. Staged publication spans product views/BOM comparisons, connectivity views, parts selection/order, supplier and measured-data reviews, assemblies, verification, import, release, findings-view output through typed FindingsViewFreshnessEvidence, and named-variant PCB population; retained generation snapshots freeze check/source/artifact maps at the manifest owner; import preview maps are frozen before the shared review and diagnosis routes consume them; `ProjectTestsReport` freezes captured command-result indexes before portable aggregation; product-policy and authored variant maps also freeze at their contract owners. `command_evidence_models.command_evidence_for_timeout` standardizes code 124 and partial-stream decoding while capability owners retain required/optional and report policy. Netlist, position CSVs, and board-presence probe artifacts are checked against captured bytes before `COMPLETE`. Continue where input capture or downstream freshness remains unreconciled. See [command evidence routing](COMMAND_EVIDENCE_DATA_ROUTING.md), [simulator setup routing](SIMULATOR_SETUP_DATA_ROUTING.md), [connectivity-view routing](CONNECTIVITY_VIEW_DATA_ROUTING.md), and [measured-comparison routing](MEASURED_COMPARISON_DATA_ROUTING.md).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| SA-04 — status and disposition | Active                       | Design-lint status precedence, blocked-result visibility, authored policy transitions, and CLI/MCP reconciliation are documented and covered. Verification-history issue-code deltas require complete readiness checks; release artifact and approval deltas require two readable selected manifests. Schema 5 preserves raw selected status/approval values while representing unavailable approval comparison explicitly. Review-handoff findings integrity remains separate from current-checkout source relation. Supplier handoff outcomes now validate their attempt, URL, and issue evidence together; a BLOCKED receipt may retain a supplier URL after a response followed by a freshness failure. `SourcingSnapshotReport`, `ProductPolicyReport`, `RepositoryPolicyReport`, and `DocumentationPolicyReport` statuses now close over their retained issues without changing their schemas; `ProductPolicyReport.open_items` remains separate review guidance and does not determine PASS. See [report status route](REPORT_STATUS_DATA_ROUTING.md). `TemplateAdoptReport.status` now closes over preflight, initialization, and portable-stage outcomes without changing its JSON schema.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| SA-05 — sniffer extension      | Active                       | The catalog-wide static route audit covers all 291 active design-lint rules across seven themes: every implementation owner has a direct source row, every catalogued fixture resolves, and no owner-to-fixture edge is missing (3,210 fixture references). The current source/test map declares 742 owners, 2,683 edges, and 1,044 unique test modules; these are declared routes, not test-execution evidence. The 09:53 source-test-coverage profile reports 986 unverified relationships and one incomplete aggregate with no missing-route or error findings; the dirty checkout does not prove revision-matched test execution. Supplier-handoff service and model owners now map to the behavior/parity suite; the source/test profile reports both unverified on this dirty checkout. Continue ranking cross-domain routes by decision facts lost, replayability, ownership, and consumers; do not split by source-family or line-count prompts alone.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| SA-06 — shared operations      | Complete at documented level | Major CLI/MCP/CI paths use capability-owned requests and services. Surface inventory has an executed CLI/MCP report-equality regression; the revision-bound CI source-test evidence runner is classified as a CLI-only administration adapter. The complete `parity_lint` run passes 363 tests, skips one, and passes 58 subtests; all 160 catalogued dual-surface references are selected. Maintain this selector when surfaces change.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| SA-07 — contract owners        | Active                       | `models.py` remains a shrink-only compatibility registry; internal services import from owner modules. `SourcingSnapshotReport`, `ProductPolicyReport`, `RepositoryPolicyReport`, and `DocumentationPolicyReport` validate their producer-defined status/issue contracts at owner models. `TemplateAdoptReport` validates composite adoption status from its three retained stage outcomes. Native product identity comparison has `product_netlist_identity.py` as its direct owner, with `product.py` retaining stable compatibility exports. Keep identity checks, wire schemas, and source/test relationships guarded.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| SA-08 — quality gates          | Active                       | `pyproject.toml` and installed metadata remain pinned to Alphus v0.0.2 commit `3435f81aff7abac7716a5780d26319e8f314d61d`. The latest qualified full scan is the v499 fixed-input snapshot at 09:00 UTC: all twelve pinned profiles returned valid JSON with empty stderr on 3,692 captured inputs. Its synthetic Git commit does not prove mapped tests ran on a revision-matched checkout. The current map is 742 owners, 2,683 edges, and 1,044 test modules; `quality-gates.toml` SHA-256 is `d43c2153e40f8d1f7933cf3545af75a1152439f3fa1661a31d48047bb846bcf4`. The 09:53 targeted source-test profile reports 986 unverified relationships and one incomplete aggregate, with no missing-route or error findings. The v0.0.3 catalog still matches v0.0.2 at 62 selectors, so no new released gate is ready. Complaint evidence remains external in v499. See [Alphus gate record](ALPHUS_QUALITY_GATES.md).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| SA-09 — product journeys       | Active                       | Onboarding/verification, source-bound design lint, and release/package journeys have been exercised. The reviewed-parts success path still needs real reviewed catalog/CAD data and independent reviewer/cohort evidence.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 |

## Current architecture checkpoint — netlist identity owner (2026-12-09 20:11 UTC)

Native product identity comparison now lives in `hwrepo/product_netlist_identity.py`,
separate from product repository composition and product-policy reporting. The
owner consumes the existing captured netlist bytes and exact project
configuration selection. Native validation and saved-evidence verification
import the owner directly; `hwrepo/product.py` re-exports the established
function names for Python callers. The owner is 174 lines, its source/test
relationship names four focused suites, and no report schema or electrical
policy changed. This is a responsibility boundary identified by tracing the
native identity route, not a line-count split.

The focused selection passed 98 tests and 66 subtests. Ruff check/format and
strict scoped Pyright passed. Full CI and exact native KiCad were not run.
The recent full Alphus profile sweeps had unstable selected inputs, so they do
not establish a post-change baseline; the release catalog still has no new
selector to enable.

**Route decision (2026-12-09 20:44 UTC):** the direct hardware check is an
ephemeral `PRODUCT_POLICY` diagnostic. `product.check` verifies freshness for
the product inputs it reads; the outer selected-project pipeline owns
full-checkout stability. Keep those contracts separate and leave
`ProductPolicyReport` unchanged. See the hardware-check boundary in
`PROJECT_STATIC_PIPELINE_DATA_ROUTING.md`.

**Next route audit:** trace `hardware.snapshot` and `verify-snapshot` to keep
retained source identity separate from artifact-integrity verification.

## Active checkpoint — pinned Alphus re-sniff and complaint refresh (2026-12-09 18:52 UTC)

The installed development dependency and `pyproject.toml` remain pinned to
the exact v0.0.2 tag commit `3435f81aff7abac7716a5780d26319e8f314d61d`. The
latest released v0.0.3 catalog remains identical at 62 selectors; current main
has three previously reviewed unreleased candidates. No new released selector
is ready to enable.

The fresh scan completed all twelve profile plans and runs plus catalog with
25 valid JSON outputs, empty stderr, and a stable 3,619-path source snapshot.
Finding identities match the previous same-HEAD scan. The source/test profile
has 945 unverified routes and one incomplete aggregate, including the new
`product_repository_models.py` route; the dirty checkout makes this freshness
metadata rather than test-execution evidence. APL-KT-002, APL-KT-007, and
APL-KT-033 were refreshed in the separate feedback ledger. APL-KT-016's
behavior-level `default` versus `default_factory` question was not tested by
this scan. No new complaint ID or upstream contact resulted.

Raw profiles are under
`build/alphus-v0.0.2/user-requested-full-resniff-20261209T1847Z/`; the separate
cumulative complaint bundle is the v477 Alphus feedback archive. Continue the
SA-01 route inventory by reviewer decision facts lost, replayability,
capability ownership, and CLI/MCP/report consumers. Do not choose work from
line-count findings.

## Completed checkpoint — regulator report finding replay (2026-12-08 05:05 UTC)

Schema 41 replays regulator-feedback findings through the canonical live
candidate owner. The power report coordinator owns the schema gate and
rule-family dispatch; the regulator validator owns candidate replay. Complete
schema-41 findings must match rule, subject, message, evidence, and fingerprint.
Schema 40 and earlier retain evidence-only compatibility. Blocked reports keep
partial-result behavior. No serialized fields, electrical predicate,
disposition, or approval meaning changed.

The focused report and architecture selection passed 296 tests. Ruff check and
format passed, project-configured strict Pyright reported zero diagnostics, and
`git diff --check` passed. Full consumer CI and exact native KiCad were not run.
No module was split by size. See the [design-lint routing contract](DESIGN_LINT_DATA_ROUTING.md)
and dated [architecture backlog](ARCHITECTURE_BACKLOG.md).

The corrected pinned Alphus v0.0.2 scan completed all twelve profile plans and
runs. Runtime-types and python-style remain at 54 and 237 findings with
identities unchanged from v411; the other ten profiles exited zero. The source
test map has 359 owners, 981 edges, and 277 test files; its profile reports 367
unverified relationships and one incomplete aggregate on this dirty checkout.
The v0.0.2 and v0.0.3 tag catalogs each have 62 selectors. Current main has 65
with the same three untagged additions; no newly released gate is ready to
enable. See the [Alphus gate record](ALPHUS_QUALITY_GATES.md); no new complaint
ID was added and no upstream contact was made.

This historical checkpoint was superseded by the schema-55 PCB measurement
route below. Keep module movement tied to demonstrated responsibility
conflicts.

## Current checkpoint — PCB measurement report replay (schema 55, 2026-12-08 17:24 UTC)

The active design-lint report route replays five PCB measurement families from
typed retained coverage through the canonical live candidate projection.
Schema 54 remains readable. `PcbCoverageEvidence` owns the typed evidence group;
the shared evidence validator only coordinates the route. Predicates,
requirements, dispositions, and approval semantics are unchanged. No module
was moved to satisfy line counts.

The focused report/architecture/catalog selection passed 338 tests with native
KiCad tests excluded. Ruff check and format passed. Focused Pyright passed with
zero diagnostics. Alphus v0.0.2 ran all twelve profile plans and runs against
stable HEAD `499c8c029bb9cda13158b3dbb16690f9554b7de1`. Its source/test coverage
result is unverified on this dirty tree and does not establish revision-matched
tests. No newly released Alphus gate is ready to enable. See the [Alphus gate
record](ALPHUS_QUALITY_GATES.md) and keep complaint evidence in the separate
external ledger.

Next, continue the saved-report source inventory by reviewer decision facts
lost, replayability, capability owner, and every consuming surface.

## Earlier work queue (2026-12-05 12:11 UTC)

Physical Voltage and Thermal Review now type their report artifact hashes as
`SerializedPathDigestInventory`. Model construction freezes a defensive copy;
the physical-voltage publisher, thermal publisher, and thermal freshness
verifier also freeze maps passed through `model_copy(update=...)`. Existing
path-keyed JSON remains unchanged. Voltage and temperature limits, statuses,
and acceptance meaning remain separate. The route contracts are recorded in
[physical-voltage routing](PHYSICAL_VOLTAGE_DATA_ROUTING.md) and
[thermal-review routing](THERMAL_REVIEW_DATA_ROUTING.md).

The focused route selection passed 17 tests across the behavior and publication
architecture suites. Ruff passed, and project-aware Pyright reported zero
diagnostics. Full CI and exact native KiCad were not run.

The corrected 12:11 re-sniff completed all twelve Alphus v0.0.3 profile plans
and runs with Python 3.11.18 and the pinned Ruff 0.16.1 backend. It reports 39
runtime-type errors, 234 Python-style errors, 53 architecture warnings, 24
complexity warnings, three initializer advisories, and 129 source-test
information records. Non-coverage finding identities and severities match
11:46; architecture-family identities are unchanged and parser context grew
from 7,657,702 to 7,658,624 bytes (+922). The source-test map remains at 127
owners, 278 edges, and 108 unique test files; 128 relationships remain
unverified, zero were checked or missing, and one aggregate is incomplete on
this dirty checkout.

Installed metadata and `pyproject.toml` resolve Alphus v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1`; live tags confirm v0.0.2 is prior
and v0.0.3 is newest. The joined consumer catalog is identical to 11:46 at 62
selectors (12 configured, 50 unconfigured); no gate is newly available to
enable. `package-boundaries` remains a useful unconfigured candidate pending
explicit distribution roots, allowed dependency edges, and dynamic-loading
paths. No new complaint candidate was confirmed; APL-KT-034 remains provisional
in the separate complaint ledger.

The receipt is under `build/alphus-v0.0.3/physical-thermal-map-resniff-20261205T1211Z/`.

**Next:** continue from the dependency base and close the `MeasuredSeriesReport`
artifact-map boundary. Its mutable path-to-digest map feeds both voltage and
thermal review freshness; type and freeze it at model construction while
preserving its existing report shape and import policy.

Historical note: the first workstream table was consolidated at 03:30 UTC; the
active queue was refreshed at 11:46 UTC. Dated implementation records below
preserve earlier snapshots.

Earlier paragraphs in this plan are retained as dated route and gate
snapshots; current state is summarized in the table and work queue above.

Since then, the 04:03 Alphus scan completed all twelve profiles on 3,136 Python
paths. Main counts match v281; source-test coverage contains seven informational
records on this dirty checkout. The release/v0.1.0 candidate adds no selectors,
removes two, and rejects the current policy. Both CAD apply flows now publish their receipt inside
the source-edit rollback.

Detailed evidence and dates for these states are in the corresponding
`SA-01`–`SA-09` sections of the architecture backlog and in
[Alphus quality gates](ALPHUS_QUALITY_GATES.md).

Current route decisions: [design lint](DESIGN_LINT_DATA_ROUTING.md),
[component-map coverage](COMPONENT_MAP_COVERAGE_ROUTING.md),
[electrical analysis](ELECTRICAL_ANALYSIS_DATA_ROUTING.md),
[physical voltage](PHYSICAL_VOLTAGE_DATA_ROUTING.md),
[reviewed parts](PART_SELECTION_DATA_ROUTING.md),
[power-tree PCB copper](POWER_TREE_PCB_ROUTING.md),
[findings view](FINDINGS_VIEW_DATA_ROUTING.md),
[import review](IMPORT_REVIEW_DATA_ROUTING.md),
[connectivity atlas](CONNECTIVITY_ATLAS_DATA_ROUTING.md),
[product visualization](PRODUCT_VISUAL_DATA_ROUTING.md),
[project verification](PROJECT_VERIFICATION_DATA_ROUTING.md),
[product revision BOM](PRODUCT_REVISION_BOM_DATA_ROUTING.md),
[supplier analysis and timeline](SUPPLIER_ANALYSIS_DATA_ROUTING.md),
[review handoff](REVIEW_HANDOFF_DATA_ROUTING.md), and
[verification manifest](VERIFICATION_MANIFEST_DATA_ROUTING.md),
[release approval](RELEASE_APPROVAL_DATA_ROUTING.md),
[assembly review](ASSEMBLY_REVIEW_DATA_ROUTING.md), and
[assembly clearance](ASSEMBLY_CLEARANCE_DATA_ROUTING.md), and
[saved parts-BOM comparison](BOM_COMPARISON_DATA_ROUTING.md), and
[named-variant parts review](VARIANT_PARTS_REVIEW_DATA_ROUTING.md), and
[board-variant comparison](BOARD_VARIANT_COMPARISON_DATA_ROUTING.md), and
[parts picker](PART_PICKER_DATA_ROUTING.md), and
[parts order review](PARTS_ORDER_REVIEW_DATA_ROUTING.md), and
[named PCB variant population](PCB_VARIANT_POPULATION_DATA_ROUTING.md), and
[product generation output](GENERATION_OUTPUT_DATA_ROUTING.md).
[Supplier analysis and timeline](SUPPLIER_ANALYSIS_DATA_ROUTING.md) now reuse the shared
source-bound publication boundary with a captured-input freshness owner. The
[native netlist identity route](NATIVE_NETLIST_IDENTITY_ROUTING.md) and
[native project-check summary route](NATIVE_PROJECT_CHECK_SUMMARY_ROUTING.md) are implemented and
validated; the current catalogued shared-operation parity audit is complete at its registered scope.
Verification history now captures its selected evidence in a typed freshness owner and publishes
both report files through the shared staging publisher. Product visualization now carries the same
staging boundary across authored product inputs and selected board-observation receipts. Continue
the remaining SA-01 and SA-03 data/evidence routes, and retain the SA-05 clean-revision coverage
receipt as a prerequisite. See the
[verification-history route](VERIFICATION_HISTORY_DATA_ROUTING.md).

### SA-03 — stage saved parts-BOM comparison publication (2026-11-16 23:53 UTC)

The saved parts-BOM comparison now reopens both selected `PurchasingReport`
receipts and their retained netlists through one frozen freshness owner before
publishing. It verifies that the report still represents those historical
plans, checks the exact HTML/JSON and two-file inventory, and uses the shared
staging publisher. Historical source hashes are preserved without requiring a
match to current project sources. The route map is
[`BOM_COMPARISON_DATA_ROUTING.md`](BOM_COMPARISON_DATA_ROUTING.md).

The comparison, publication, and architecture selection passed nine tests.
Ruff and project-aware Pyright passed; Rumdl passed on the route and updated
architecture documents. The full pinned Alphus re-sniff is recorded in
[`ALPHUS_QUALITY_GATES.md`](ALPHUS_QUALITY_GATES.md). Full CI and exact native
KiCad were not run.

**Next:** trace the variant-parts review route from its selected cross-probe
receipt, source identity, project configuration, native variant evidence,
catalog inputs, output inventory, and final publication.

The `test-layout` assessment is a consumer-layout fit result, not a request to
reorganize KiCad tests.

### SA-03 — stage physical-voltage review receipts (2026-11-16 20:54 UTC)

Physical-voltage review already captured its measured-series report, retained
artifacts, capture record, optional requirement state, and exact decimal
samples in `VoltageInputs`, then reloaded them after HTML rendering. It wrote
copied inputs and both report files directly into the final receipt, however.
The route now has frozen `PhysicalVoltageFreshnessEvidence` and publishes via
`staged_source_bound_receipt`. The owner rechecks captured inputs after all
receipt files are serialized; a change removes staging and the reserved output.
An unchanged stale measurement or omitted, missing, or invalid optional
requirement remains reportable; a missing required receipt or capture still
fails input admission.

The report schema, exact-sample evaluation, artifact hashes, final output path,
and CLI/MCP service parity are preserved. The route contract is in
[physical voltage data routing](PHYSICAL_VOLTAGE_DATA_ROUTING.md). The focused
publication selection passed six tests, including CLI/MCP parity and a
renderer-time requirement mutation that leaves no final or staging receipt.
Ruff check/format, project-aware Pyright (zero diagnostics), Rumdl for the six
edited documents, and `git diff --check` passed. Full CI and exact native KiCad
were not run. The final Alphus result is recorded below and in
[Alphus quality gates](ALPHUS_QUALITY_GATES.md).

### SA-03 — stage release-readiness receipts (2026-11-16 20:36 UTC)

The release-readiness view already compared source hashes, release artifact
inventory, and commit around readiness evaluation, but then wrote its HTML and
JSON directly into the final receipt without a post-serialization check. It
now uses frozen `ReleaseReadinessFreshnessEvidence` and the shared staged
publisher. A stable evaluation rechecks the exact manifest bytes, checkout
hashes, dependency inventory, and commit after both files are serialized; a
mismatch removes the stage and final reservation. An evaluation that detected
source changes earlier remains reportable with `source_stable: false`, without
claiming one stable snapshot.

The release-readiness, freshness, approval-history, and publication-architecture
selection passed 16 tests, including a renderer-time dependency mutation that
leaves no receipt. Ruff check/format passed for the three changed Python
modules, and project-aware Pyright reported zero diagnostics. The route
contract is in [release approval data routing](RELEASE_APPROVAL_DATA_ROUTING.md).
Full CI and exact native
KiCad were not run.

### SA-03 — stage source-bound review-handoff packets (2026-11-16 20:21 UTC)

Review handoff already captured two selected snapshots, exact copied evidence
bytes, and reviewer notes, then checked the inputs again after rendering. It
wrote directly to the final receipt directory before that last check, however,
so a source mutation could leave a partial packet. The route now has a frozen
`ReviewHandoffFreshnessEvidence` owner and writes all packet files under
`StagedReceiptDirectory.staging_directory`. Serialized reports retain the final
output path. The shared publisher rechecks selected snapshots, notes, and
evidence after serialization, atomically publishes on success, and removes the
stage and reserved final path on failure. Missing-at-capture evidence remains
an explicit issue and is not linked as copied evidence.

The focused handoff and publication architecture selection passed 9 tests,
including a renderer-time notes mutation that confirms both output paths are
removed. Ruff check/format passed for the three touched Python modules, and
project-aware Pyright reported zero diagnostics. The final Alphus v0.0.2 scan
completed all twelve plans and runs on a stable 3,122-path manifest. The
focused results, report-family comparison, and gate review are recorded in
[Alphus quality gates](ALPHUS_QUALITY_GATES.md). Full CI and exact native KiCad
were not run.

The route contract is in [review handoff data routing](REVIEW_HANDOFF_DATA_ROUTING.md).

### SA-03 — stage supplier analysis and timeline receipts (2026-11-16 16:52 UTC)

Supplier comparison and timeline services shared the same typed source input
capture and rechecked it before and after rendering, but wrote retained inputs,
HTML, and JSON directly into the final receipt directory. A source mutation or
serialization failure could leave partial output. Both services now use the
frozen SupplierInputsFreshnessEvidence owner in supplier_analysis_inputs.py
and the shared staged_source_bound_receipt publisher. Captured parts and
ordered supplier snapshot inputs are reloaded after all receipt files are
serialized; a mismatch rejects publication and removes the reserved output and
staging directory. Existing report models, file names, output paths, and
CLI/MCP operations remain unchanged.

The supplier comparison, timeline, and publication architecture selection
passed 10 tests. The selection includes both CLI/MCP parity cases and
renderer-time snapshot mutation regressions. Ruff check/format passed and
project-aware Pyright reported zero diagnostics. No native KiCad or full CI
run was made.

Alphus v0.0.2 completed all twelve profile plans and runs on a stable 3,115-path
manifest (3,108 .py files and seven .py.in templates), SHA-256
ca7b2069af49ffbd6bd4f884dd82fd35a9a3a5be1c62381cbb7f70bff8d8e9ab. Counts
remain 39 runtime-types errors, 240 Python-style errors, 51 architecture
warnings, 26 complexity warnings, three module-size warnings, and six
informational source-test-coverage records. Against the 16:32 scan, exact
diagnostic text is unchanged in eleven profiles. Architecture has 51 text
replacements with family labels, structured identities, and all member lists
unchanged.

The current catalog remains at 62 selectors and the live refs at 82 with no
changes. No new release-backed gate is ready; path-discovery and the
unpublished feature/test-layout-gate remain disabled.

**Next route:** trace product-variant BOM publication. Its outer report embeds
two nested product-visual receipts; capture the exact selected receipt paths,
report digests, and retained artifact identities before staging the outer
comparison. Keep the nested views' own source-relation states intact.

### SA-03 / SA-08 — stage import-review receipt publication (2026-11-16 14:51 UTC)

Import review now writes its HTML and JSON receipt to a private staging area,
revalidates the captured project inputs, and publishes atomically. Its mutation
regression proves a stale report leaves no partial final output. The typed
freshness owner and route are documented in
[`IMPORT_REVIEW_DATA_ROUTING.md`](IMPORT_REVIEW_DATA_ROUTING.md). Ten focused
import-review/publication tests passed, as did the source-hash and diagnostic
request architecture selections. Ruff check/format and project-aware Pyright
passed; no full CI or native KiCad run was made.

The pinned Alphus v0.0.2 re-sniff completed all twelve profiles on a stable
3,108-path manifest. The non-architecture diagnostics did not change from the
14:22 scan. The live ref set is
unchanged and no new release-backed gate is ready. Keep `path-discovery` and
the unpublished `feature/test-layout-gate` disabled.

### SA-03 / SA-08 — stage Connectivity Atlas publication and re-sniff (2026-11-16 15:09 UTC)

Connectivity Atlas now carries the captured project configuration and bound
native-summary/netlist evidence through a typed freshness owner. It writes the
HTML and JSON report into the shared same-filesystem stage, rechecks the
captured registry, project sources, summary, netlist, and command after
serialization, then publishes atomically. The report schema and CLI/MCP
operation are unchanged. A catalog mutation during rendering now proves the
rejected export leaves neither final output nor staging residue. The route is
documented in [`CONNECTIVITY_ATLAS_DATA_ROUTING.md`](CONNECTIVITY_ATLAS_DATA_ROUTING.md).

The 15:08 UTC Alphus v0.0.2 scan completed all twelve profiles on a stable 3,109-path source
manifest. Counts match 14:49. The live refs remain unchanged and no new gate is ready. Current
evidence is in external bundle v262.

### SA-01 / SA-08 — type the isolated native PCB API boundary (2026-11-16 06:05 UTC)

The standalone native PCB prelude now models the KiCad 10 operations used by
capture: pad numbers, filled zone polygon results, polygon-set construction
from line chains or polygon sets, and the native shapes/points passed to
collision calls. Zone-island extraction returns no touch evidence when KiCad
has no effective pad shape. A focused architecture assertion records these
protocol signatures, and the native-probe regression covers the missing-shape
case. Pytest was not run for this slice.

Ruff check/format and `git diff --check` passed. All twelve pinned Alphus v0.0.2 profile runs
reproduced the prior scan's complete finding records. The 3,100 source paths were stable during the
scan; compared with the earlier 05:30 inventory, six Python or template paths changed as part of the
intervening architecture work. The Python profiles still select 3,093 `.py` files and omit seven
`.py.in` templates. The current catalog has 62 selectors, and the latest release-ref comparison
found no new gate to enable. Full CI, exact native KiCad, and clean-revision source-test coverage
were not run. Receipts are under `build/alphus-v0.0.2/post-native-pcb-api-boundary-20261116T0605Z/`.

### SA-03 implementation slice — reviewed-parts configuration route (2026-11-15 10:12 UTC)

The picker source snapshot now carries one typed `ProjectConfigurationSources`
capture through netlist inspection, component inventory, candidate resolution,
footprint checks, and CAD preview. The selection preview uses the same capture
for its freshness barriers; `resume_selection` reuses the snapshot's capture.
The persisted `PartSelectionMap.preconditions` shape is unchanged. A focused
regression blocks silent configuration recapture across the route.

A release-readiness follow-up now changes selected project configuration and
declared artifact inputs after evaluation returns. The saved view reports
`source_stable = false` and keeps the hashes from its original capture.

**Evidence:** focused part/CAD/contract-coach selection passed 130 tests and 74
subtests; Ruff and production Pyright passed. The release-readiness freshness
regression passed 1 test, and Ruff check/format plus `git diff --check` passed.
The final Alphus v0.0.2 scan completed all twelve profiles against 3,084 Python
paths with a stable source manifest. The 10:56 UTC re-sniff matched every
profile step payload to the prior scan and found no new released gate. The
reviewed-parts guidance owner initially triggered one runtime-types finding;
narrowing on the authored `kind` discriminator removed it without a
suppression. Profile counts and the gate decision are recorded in
[Alphus quality gates](ALPHUS_QUALITY_GATES.md). No full CI or native KiCad run
is included in this slice.

### Current SA-01 / SA-03 follow-up — package staging freshness (2026-11-15 11:52 UTC)

After staged restore succeeds, package creation rechecks the selected manifest
bytes and the captured manifest-declared artifact inventory before publishing.
The inventory comparison includes per-path digests and its independent
completeness and evidence-matching flags. Two fault cases mutate the manifest
or a declared review artifact during staged restore and prove that publication
stops. The broader release/package/configuration/evidence selection passed 26
tests and 21 subtests, including the three freshness regressions.

Configured Pyright reported zero diagnostics. Scoped Ruff check and format
passed. The pinned Alphus v0.0.2 scan completed all twelve profiles across
3,085 Python paths with a stable source manifest. Finding counts match the
prior full scan; all non-architecture profile payloads are unchanged, and the
architecture profile retains the same 51 source-family candidates. Published
v0.0.3 and current `main` have the same 62 selectors as the pinned v0.0.2.
The 63-selector `test-layout` check is on the separate live
`feature/test-layout-gate` branch at
`186323772564aab918a3519265b4043762f50200`. Its trial produced 1,341 errors
against behavior-organized tests, so it remains disabled.
Full CI and native KiCad were not run.

## Ordered queue

### 1. Keep native summary checks and full electrical replay in their owners

The check-by-check review found the predicates already have canonical domain
owners. `native_project_validation` records grounding in the native summary;
native verification keeps that recheck. A second handpicked list of I2C, CAN,
RS-485, control-input, test-access, and power checks duplicated part of the
full electrical contract replay. `verify_electrical` already owns that full
replay, and both release preparation and release verification require it for
every selected project with a declared electrical contract. The duplicate
partial list and its test-access adapter have been removed from native
verification. The route and evidence decision are recorded in
[`NATIVE_NETLIST_IDENTITY_ROUTING.md`](NATIVE_NETLIST_IDENTITY_ROUTING.md).

**Exit:** complete. Keep native-summary checks and authored electrical
contract checks in their named report owners. The regression guards this
boundary and verifies release routes still require full electrical replay.
No wire format or native KiCad execution was needed for this ownership change.

### 2. Audit the retained netlist replay stage boundaries

`electrical_netlist_contract_replay._retained_protocol_checks`,
`_retained_electrical_limit_checks`, `_retained_rs485_checks`,
`_retained_control_input_checks`, and
`_retained_power_connectivity_checks` translate authored contract states into
ordered checks. The electrical-limit stage owns digital-peer voltages,
component voltage and power ratings, connector contacts, and MOSFET stress.
RS-485, control inputs, and power connectivity keep their own named stages.
Each stage matches its typed contract field: active requirements use the
canonical predicate, not-applicable requirements emit a report check, and
absent optional requirements are omitted. Policy validation rejects authored
pending requirements before retained replay.

The report order is grounding, PCB return paths, protocol checks,
electrical-limit checks, RS-485, control inputs, power connectivity,
test-access, high-frequency, and power-budget checks. `verify_electrical`
still requires the replayed check tuple to equal the stored report tuple.
Keep explicit typed dispatch and the current module owner; the stage names
now match their field groups without changing behavior or report schema.

**Exit:** complete. Architecture regressions guard the stage order, exact
contract fields in each stage, shared netlist-demand policy, and replay owner.

## SA-01 / SA-03 / SA-08 — share native capture-and-parse ownership (2026-11-15 20:55 UTC)

`NativeNetlistObservation` now pairs one captured XML byte sequence and digest
with the `NetlistContract` parsed from those exact bytes. Live validation,
saved verification, and saved admission use this owner. Live and saved
operations keep their distinct structural, electrical, and product-policy
ordering; freshness and project-configuration identity remain owned by their
existing services.

The focused route selection passed 114 tests and 79 subtests. Ruff check and
format passed, and production Pyright reported zero diagnostics. The fresh
Alphus v0.0.2 scan completed all twelve profiles over a stable 3,090-file
inventory. Counts and complexity scores match the immediately prior scan;
the 51 architecture family labels are unchanged. No newly published or
candidate gate is ready to enable. Full CI and
exact native KiCad were not run. See [`ALPHUS_QUALITY_GATES.md`](ALPHUS_QUALITY_GATES.md)
for scan evidence and [`ARCHITECTURE_BACKLOG.md`](ARCHITECTURE_BACKLOG.md) for
the route audit.

### 3. Qualify source-to-test evidence on a clean revision

The coverage pilot has a declared owner map and records test execution plus
per-test source observation. A detached synthetic snapshot of the complete
current tracked and non-ignored tree (4,297 files) passed the nine mapped test
files: 89 tests and 28 subtests. Its receipt observed all 19 declared edges
across 11 source modules, with zero unverified or missing relationships. The
initial run identified three edges to architecture-only suites that did not
execute their mapped sources; those edges were removed. The suites remain in
the architecture selection and passed nine tests separately. The two receipt
owners, `diagnostic_journal.py` and `model_population_receipt.py`, are now
explicitly represented in the source-execution map.

The Alphus profile remains provisional: this is a synthetic commit, not a
normal clean CI revision. Raw JUnit, coverage data, the receipt, and all twelve
profile plans/runs are under
`build/alphus/source-test-audit-synthetic-d7f2a48/`. Reproduce the receipt on a
normal clean CI revision before changing enforcement status.

**Exit:** every mapped relationship is observed by selected tests on a normal
clean CI revision, unobserved subprocess paths remain explicitly unverified,
and CI retains the receipt for review.

### 4. Close the reviewed-parts journey when project evidence exists

The existing `NEEDS_CATALOG` case proves safe blocking only. Do not add
reviewer identity or CAD approval fields to reusable tooling until a project
defines that evidence contract. Resume this journey when a project supplies
real reviewed catalog/CAD records and a separate reviewer/cohort evaluation.

**Exit:** the valid and stale-source paths are both exercised, the chosen part
and CAD binding remain source-bound through PCB synchronization and release
population, and purchase/build authorization stays governed by project policy.

### 5. Revisit physical package organization after route evidence

Keep current owners in place while their dependencies or compatibility
contracts are still being established. When a stable owner group causes a
concrete navigation or dependency problem, propose a cohesive move with its
import graph, public compatibility path, and affected user journey. Treat
general module size as review context; do not split a file to satisfy a line
target before deciding what data crosses the boundary.

**Exit:** each moved group has one responsibility, imports point toward its
owner, supported imports and serialized contracts still work, and the affected
journey passes.

## Coordination rules

- Keep the feature lane responsible for new user behavior and the architecture
  lane responsible for stable owners and contracts. Integrate one tranche
  before both lanes edit a shared coordinator, schema, or catalog.
- Re-run Alphus against the pinned toolchain when a substantive architecture
  slice changes the selected files. A narrow synthetic pass is
  evidence for that route, not full CI, native KiCad validation, or engineering
  approval.

## Latest SA-03 / SA-08 checkpoint (2026-11-15 13:48 UTC)

Native PCB snapshot capture now narrows decoded JSON to a recursive JSON value
tree, validates it as the typed snapshot, and checks captured request digests
through typed model fields. The focused evidence/capture selection passed 68
tests and 2,763 subtests; exact native KiCad was not run. The pinned Alphus
v0.0.2 scan completed all twelve profiles over a stable 3,087-file inventory.
Correction to the gate comparison: published v0.0.3 and current `main` each
have the same 62 selectors as the pin. The 63-selector `test-layout` check is
on the separate live `feature/test-layout-gate` branch at
`186323772564aab918a3519265b4043762f50200`; its exact trial produced 1,341
path-layout errors on behavior-organized tests. It remains disabled.

The capability map and power-tree route now name the native PCB producer
(`pcb_return_path_capture.py`) separately from saved-receipt admission
(`pcb_connectivity_evidence.py`). A current code audit of retained electrical
verification confirms its existing typed handoffs: `LoadedReportReceipt`,
`ElectricalEvidenceAdmission`, verified `ElectricalArtifactModel`,
`BoundNativeNetlistEvidence`, `RetainedElectricalContractReplay`, and closeout.
No additional wrapper or optional evidence bag is warranted at this boundary.

The dev dependency and installed distribution remain Alphus v0.0.2 at
`3435f81aff7abac7716a5780d26319e8f314d61d`. Exact catalogs for v0.0.2,
published v0.0.3 (`997e4641c25339dcf31a510c3122aa50f8309ef1`), and current
`main` (`96a3b776d3fbb1d43e97488db86c7ad9b560723e`) each contain 62 selectors.
The separate `feature/test-layout-gate` candidate at
`186323772564aab918a3519265b4043762f50200` adds `test-layout`; its current
trial reports 1,341 path-layout findings, so it remains disabled.

The twelve pinned profiles were rerun with Ruff 0.16.1 and reproduced the same finding counts.
Source-test coverage remains informational because five relationships are unverified on this dirty
worktree. No new published gate was enabled. Receipts are under
`build/alphus-v0.0.2/recheck-20261115-current-worktree-venv-path/` and
`build/alphus-gate-recheck-2026-11-15/`.

## Latest SA-03 / SA-08 checkpoint (2026-11-15 15:04 UTC)

Named-variant PCB presence capture now uses strict PCB-theme request and
snapshot models. The isolated native probe checks its exact request fields;
the host binds the response to source digests and requested-name order, checks
request freshness across execution, and retains partial probe/request/command
receipts on failure. The report schema is unchanged. The focused probe,
capture, and architecture selection passed 21 tests; Ruff check/format and
production Pyright passed. Exact native KiCad was not run.

The current v0.0.2 Alphus catalog still has 62 selectors. All twelve pinned
profiles reproduced the preceding rule/path findings with a stable before and
after source inventory. Full CI was not run. Scan
receipts are under
`build/alphus-v0.0.2/pcb-variant-probe-route-resniff-20261115T1501Z/`.

## SA-06 selector boundary and SA-08 gate recheck (2026-11-15 15:36 UTC)

Diagnostic and rescue requests preserve malformed and unregistered project or
toolchain selectors so they can produce repair findings. The journal sanitizes
its directory prefix but retains the raw project selector in typed metadata
and scope; canonical identity begins after registry resolution. The focused
diagnostic and rescue selection passed 17 tests and 2 subtests. Ruff check and
format passed for the changed regression module.

The checkout and installed distribution still resolve to published Alphus v0.0.2 at
`3435f81aff7abac7716a5780d26319e8f314d61d`. The exact selector definitions remain identical across
v0.0.2, published v0.0.3, and current `main` (62 selectors). A separate unmerged
`argparse-precedence` candidate produced 59 informational unassessed notices and no risk findings
over the selected KiCad CLI sources; it is not ready to enable. The existing `test-layout` candidate
remains disabled. All twelve pinned profiles completed over a stable 3,094-file inventory
(`30676edce21fa917157f41753e182c48c2506241a5b491265811af368c9244e6`); rule/path finding identities
match the prior scan. Exact native KiCad and
full CI were not run. Receipts are under
`build/alphus-v0.0.2/user-requested-post-diagnostic-journal-test-resniff-20261115/` and
`build/alphus-candidate-argparse-precedence-20261115T1525Z/`.

## SA-01 / SA-03 — return-map identity (2026-11-15 16:30 UTC)

Configured connector return-distribution coverage now carries the authored-map
digest through both complete analysis and blocked-evidence routes. A configured
`BLOCKED` report without map identity is rejected; unavailable native netlist
evidence binds the configured map digest, while stale coverage preserves the
identity of the map it inspected. The legacy design-lint evaluator forwards
interface-catalog identity through its typed keyword bundle without changing
the established public signature.

The focused return-distribution, component-map identity, coverage-routing,
coverage-evidence, and evaluation-identity selection passed 82 tests. Ruff
check and formatting passed; package Pyright reported zero errors. The
post-change Alphus rescan completed all twelve plans and runs with a stable
3,094-file source manifest. Counts match the preceding scan, and the catalog
still exposes 62 selectors. Full CI and exact native KiCad were not run. This is a
source-route repair, not evidence of connector electrical approval. Receipts
are under
`build/alphus-v0.0.2/architecture-followup-resniff-20261115T1630Z/`.

## SA-01 / SA-03 / SA-08 — missing-netlist map route and gate re-sniff (2026-11-15 17:05 UTC)

The early missing-native-netlist path now uses the canonical typed component-map
coverage resolver. All six configured map families retain their authored map
digest and report `BLOCKED`; unconfigured families remain `NOT_REQUESTED`. The
resolver coordinates six map-owned typed helpers, removing its new C901
complexity finding without adding generic dictionary routing.

The focused design-lint selection passed 180 tests; Ruff check and formatting
passed, and Pyright reported zero diagnostics. All twelve pinned Alphus v0.0.2
plans and runs completed with a stable 3,094-file source inventory. The
complexity profile dropped from 28 to 27 warnings, with the resolver warning
removed; other profile totals are unchanged. The pinned and current `main`
catalogs both have 62 selectors. The separate `test-layout` candidate still
reports 1,341 path-layout errors on the current tree, so no new gate is ready
to enable. Full CI and exact native KiCad were not run.
Receipts are under
`build/alphus-v0.0.2/component-map-no-netlist-final-resniff-20261115T1705Z/`.

## Read-only mesh-topology contracts (2026-11-15 17:40 UTC)

The solid-containment helpers now declare the read-only contracts they use:
edge-to-face mappings contain sequences, and vertex indexes expose abstract
sets. The validation routine continues to own its mutable index builders. This
is a focused internal contract cleanup with no public route change or module
split.

The five focused containment tests passed; Ruff check/format and Pyright passed.
The full pinned Alphus scan covered a stable 3,094-file inventory. Its
input-contract profile fell from seven warnings to three, and Python-style
findings fell from 248 to 244. The remaining profile totals are recorded in
the [Alphus quality-gate log](ALPHUS_QUALITY_GATES.md).
No new route backlog item was exposed by this cleanup. Full CI and exact native
KiCad were not run. Receipts are under
`build/alphus-v0.0.2/assembly-contract-resniff-20261115T1740Z/`.

## SA-05 / SA-08 — read-only contracts and strict timeline model boundary (2026-11-15 17:54 UTC)

Two review-only helpers now accept the interfaces they consume: product
receipt labels take an `Iterable`, copper layer coloring takes an abstract
set, timeline label parsing takes an `Iterable`, and timeline table rendering
takes a `Sequence`. The connector alias cohort helper retains its mutable-map
contract because it adds cohorts with `setdefault`.

The timeline regression now validates typed nested points and transitions
when exercising Python-mode model construction. Serialized reports continue
through the strict JSON validation path; the typed `CatalogSourceIdentity`
dataclass is not flattened into an untrusted mapping at an in-memory boundary.

The product-visual, power-tree, copper-component, and timeline suites passed
38 tests with one skipped optional browser test. Ruff and Pyright passed. The
full pinned scan covered a stable 3,094-file inventory; the read-only
input-contract warnings are cleared and Python-style findings fell to 240.
One mutation finding remains on the intentionally mutable cohort accumulator.
The scan and profile totals are in the [Alphus quality-gate log](ALPHUS_QUALITY_GATES.md).
No new route or gate was introduced. The source-to-test evidence gate remains
provisional on this dirty worktree. Full CI and exact native KiCad were not
run. Receipts are under
`build/alphus-v0.0.2/read-only-contracts-resniff-20261115T1754Z/`.

## SA-08 — user-requested Alphus pin and gate re-sniff (2026-11-15 18:05 UTC)

The `pyproject.toml` development pin and installed metadata both resolve to
the published Alphus v0.0.2 commit. The published v0.0.3 and current `main`
catalogs still match the pinned 62 selectors. All twelve pinned profiles
reproduced the preceding findings exactly on a stable 3,094-file inventory;
Python-style is at 240 findings and input-contracts at one after the read-only
contract cleanup. No opaque-mapping or concrete-input finding appeared.

Both current unpublished candidates were rerun at their live branch commits.
`test-layout` still emits 1,341 path-layout errors on behavior-organized test
suites. `argparse-precedence` emits 59 informational unassessed notices and
no risk findings. Neither candidate is ready to enable. The pinned-profile receipt and
candidate trial are linked from the [Alphus quality-gate log](ALPHUS_QUALITY_GATES.md).

## SA-07 — compatibility registry boundary audit (2026-11-15 18:26 UTC)

`hwrepo/models.py` is 747 lines and contains no class or function definitions.
It consists of owner imports and re-export assignments; an AST scan found no
production imports of the registry. The architecture test now enforces the
import/export-only contract, alongside its existing production import-boundary
check. The focused registry selection passed three tests; Ruff check and format
passed. No model was moved and no compatibility export was removed because
there is no remaining internal registry dependency to route.

The separate `test_module_size_architecture.py` check currently fails because
24 Python modules exceed the 500-line review threshold without entries in
`python_module_line_ceilings.json`. No exceptions or line splits were added in
this audit. Reconcile those modules against the route backlog, then split only
where the ownership and data boundaries support it. After the registry guard,
the pinned Alphus `test-quality`, `source-test-coverage`, and
`module-size-candidates` profiles returned zero, six informational, and three
warning findings respectively; the receipt is under
`build/alphus-v0.0.2/models-registry-guard-resniff-20261115T1826Z/`.

## SA-08 — live pinned resniff and candidate gate review (2026-11-15 18:48 UTC)

The dependency and installed environment still resolve to published Alphus
v0.0.2 at `3435f81aff7abac7716a5780d26319e8f314d61d`. Fresh remote refs for
v0.0.3 and `main` match the exact commits already compared against v0.0.2;
their catalogs still expose the same 62 selectors. No new published gate is
ready to enable.

All twelve configured profiles were rerun with Python 3.11.18 and Ruff 0.16.1.
Their diagnostics match the preceding scan exactly: 51 runtime-type errors,
240 Python-style errors, 51 architecture warnings, one input-contract warning,
27 complexity warnings, three module-size warnings, and six informational
source-test-coverage findings. The other five profiles returned zero findings.
The input-contract warning remains the intentional mutable cohort accumulator.
This run did not capture a before/after source manifest; source-test coverage
is still informational and unverified on the dirty checkout.

Fresh trials of the current unpublished candidates produced the same result:
`test-layout` reports 1,341 path-layout errors, while `argparse-precedence`
reports 59 informational unassessed notices and no precedence-risk findings.
Neither candidate is ready to enable. Full CI and exact native
KiCad were not run. Receipts are under
`build/alphus-v0.0.2/user-requested-live-resniff-20261115/` and
`build/alphus-live-candidate-resniff-20261115/`.

## SA-06 / SA-07 — route MCP release workflows by capability (2026-11-15)

The source census found that `mcp_workflow.py` combined project diagnosis and
inspection adapters with release export, review preparation, readiness, and
package lifecycle operations. Those release operations now live in
`mcp_release_workflow.py`; `mcp_release.py` registers the same MCP operations
through that owner. `mcp_workflow.py` keeps the former operation names as
compatibility exports, while internal consumers of shared path and artifact
helpers import `mcp_workflow_paths` directly. The source-bound
`ProjectConfigurationSources`, `SourceState`, and typed
`ReleasePreparationRequest` handoffs remain in the same operation path.

The route does not change tool names, annotations, result models, or
`tool-surfaces.json`. Release preparation still shares
`releasing.prepare_request` with the CLI. The release-owner module is 347 lines
and the retained workflow adapter is 292 lines; no size exception was added.
The refreshed size census has 24 other modules without recorded ceilings;
those remain queued for route review, not automatic splits.

The focused MCP, release, CLI/MCP parity, and architecture selection passed 82
tests and 32 subtests using the clean public template checkout at
`ed89536f0dbbcb013145af2994fef41b2250143e`. Ruff check/format and
default and Windows Pyright both reported zero diagnostics; `git diff --check`
passed. Full CI and exact native KiCad were not run.

## SA-09 — post-route Alphus resniff (2026-11-15 19:16 UTC)

The v0.0.2 development pin remains at the exact published tag commit. The
current upstream `main` catalog still matches the pinned catalog at 62
selectors. A fresh run of all twelve configured profiles after the MCP route
found unchanged counts; eleven diagnostic sets match exactly, and the
architecture profile keeps the same 51 family labels with no new or removed
family finding. The two current unpublished candidates were also rerun and
remain unsuitable for this behavior-organized test layout and its argparse
surface. Scan evidence and the
gate decision are recorded in the [Alphus quality-gate log](ALPHUS_QUALITY_GATES.md).

## Current route — design-lint PCB candidate preparation (2026-11-15 19:46 UTC)

SA-01/SA-03: assigned PCB policy normalization, current-source binding, PCB
coverage resolution, and construction of `PcbCandidateInputs` to
`design_lint_pcb_evaluation_preparation.py`. Assigned final typed theme-input
assembly to `design_lint_candidate_input_preparation.py`. The evaluator keeps
cross-theme admission order and report assembly. This follows the data and
consumer boundary and does not create line-count exceptions.

Validation: 76 focused design-lint tests passed; Ruff check/format and
production Pyright passed. The fresh Alphus v0.0.2 run completed all twelve
profiles over a stable 3,090-file Python source inventory; the two candidate
gates were also rerun and remain disabled. See the latest entry in
`ALPHUS_QUALITY_GATES.md`. Full CI and exact native KiCad were not run.

## SA-01 / SA-03 / SA-08 — separate native and full electrical replay (2026-11-15 21:18 UTC)

Native verification now rechecks grounding, the electrical predicate recorded
in the native summary. It no longer maintains a second partial dispatcher for
I2C, CAN, RS-485, control-input, test-access, and power requirements. Those
authored requirements remain in `verify_electrical`'s full retained replay.
Release preparation and release verification both derive required electrical
evidence from declared project contracts and verify that evidence. The typed
netlist capture-and-parse route and serialized report shapes are unchanged.

The focused replay, electrical evidence, and release evidence selection
passed 30 tests and 21 subtests with `KICAD_TEMPLATE_ROOT` set to the clean
public template checkout. Ruff check/format and production Pyright passed. The
fresh Alphus v0.0.2 scan completed all twelve profiles with stable scope over
3,090 Python files. Counts remain unchanged; `verify_native` complexity moved
from 43 to 33 while the profile remains advisory with 27 findings overall.
The published catalogs still have 62 selectors, and no new gate is ready to
enable. Full CI and
exact native KiCad were not run. See the latest Alphus gate log and backlog
entry for receipts and the next route audit.

### SA-01 / SA-03 — canonical simulation-case projection (2026-11-15 22:25 UTC)

`electrical_simulation_cases.simulation_cases` now owns the projection from
`ElectricalAnalysisContract` to simulator cases. Hosted selection, fresh
analysis, retained verification, charts, source binding, AC comparison, setup,
and diagnostics import that owner directly. `electrical.py` keeps the legacy
projection and model names as compatibility exports. Case order remains power
startup, power steady state, high-frequency sweeps, then waveforms; retained
report checks still require exact tuple equality. No report shape changed.

Ruff check/format passed and production Pyright reported zero diagnostics. The
focused suite was not rerun after this final import adjustment; its prior run
had 67 passing tests and 23 passing subtests, plus one failure in an existing
setup test because `portable_findings` now requires captured project-
configuration arguments. Full CI and exact native KiCad were not run.

The fresh Alphus scan completed all twelve v0.0.2 profile plans and runs over
3,099 Python files in `kicad_tooling/`, `scripts/`, and `tests/`; the
path/content manifest was stable. Continue the SA-03 audit with
retained simulation artifact identity and freshness against the authored case
list.

### SA-03 — bind retained simulator commands to authored replay inputs (2026-11-15 23:26 UTC)

**Complete:** a shared helper now requires each retained report to identify
the directory containing its artifacts. Fresh simulation models require an
exact version probe and exact case flags; the evaluation aggregate and replay
also require one executable across the version probe and every case. Replay
derives each generated-deck argument from the admitted receipt and authored
case ID, then compares those captured bytes with current authored inputs. The
serialized report and case order did not change.

**Evidence:** 43 focused tests passed with the clean public template checkout.
Ruff check/format and production Pyright reported zero issues, and
`git diff --check` passed. No new published gate appeared. Full CI and exact native KiCad
were not run.

### SA-03 — put report freshness at the end of retained closeout (2026-11-15 23:39 UTC)

**Complete:** closeout now checks the report reference after configuration,
native netlist, authored-input, and retained-artifact freshness. The regression
mutates the report during the artifact inventory check and proves the final
digest comparison rejects it. The change keeps the existing admission and
closeout owners and does not change serialized report fields.

**Evidence:** 14 electrical evidence and closeout architecture tests passed. Ruff check/format and
production Pyright reported zero diagnostics; diff check passed. All twelve pinned Alphus profiles
were rerun on a stable 3,099-file inventory with no new diagnostic identity. Full CI and exact
native KiCad were not run. The current receipt is under
`build/alphus-v0.0.2/electrical-report-final-closeout-resniff-20261115T2339Z/`.

### SA-03 — bracket artifact inventory with source-identity checks (2026-11-16 00:02 UTC)

Retained closeout rechecks the captured project configuration, optional native netlist identity, and
authored electrical inputs before and after its artifact inventory, then verifies the
release-referenced report digest last. The focused selection passed 17 tests, including late
mutations to each source class. Ruff, production Pyright, and `git diff --check` passed. The next
evidence gate is SA-05: bind the mapped source-to-test relationships to execution on one clean full
revision before changing the coverage profile's provisional state. This dirty checkout cannot supply
that receipt. SA-06's shared-operation audit can continue independently. Full CI, exact native
KiCad, and verified source-test coverage remain unclaimed. Receipt:
`build/alphus-v0.0.2/electrical-source-closeout-final-barrier-resniff-20261115T2358Z/`.

## SA-06 — enforce catalogued parity selection (2026-11-16 01:58 UTC)

The surface parity architecture guard previously treated a marker anywhere
inside a unittest class as if every method in that class were marked. It now
checks module, class, and function marker scopes independently and has a
regression that keeps a marked method from implicitly selecting its sibling.
The two catalogued CLI/MCP methods in `ReviewScopeParityTests` now carry the
marker; unrelated methods in that class do not.

The first whole-repository collection exposed two stale test routes. The
native-evidence test still imported the removed `validate_retained_test_access`
helper after native verification relinquished full electrical replay to the
retained contract owner. That obsolete assertion was removed; pending and
not-applicable behavior remains covered through `retained_test_access_checks`.
The layout test imported the deleted private `_snapshot` adapter, so it now
uses the typed capture and freshness services in `part_selection_sources`
directly. No production compatibility alias was added.

The whole suite now collects 8,470 tests without errors. `parity_lint`
collects 364 cases, including all 160 unique catalogued dual-surface
references across 100 modules. The two affected parity tests passed with
`KICAD_TEMPLATE_ROOT` set to clean public checkout `KiCAD-Test` at
`ed89536f0dbbcb013145af2994fef41b2250143e`. The electrical test-access,
layout-consumer, and surface-reference suites passed 25 tests and 13
subtests; the electrical replay architecture suite passed seven tests. Ruff
import ordering and formatting and `git diff --check` passed.

The fresh v0.0.2 Alphus scan completed all twelve plans and runs with
`.venv/bin` first on `PATH`, so the configured Ruff 0.16.1 backend was used.
All diagnostic strings match the prior scan; the stable inventory remains
3,100 files (3,093 `.py` and seven `.py.in`). The initial scan without the documented
PATH prefix selected host Ruff 0.17.4 and was discarded as an operational
backend mismatch. Full CI, exact native KiCad, and a clean-revision
source-test-coverage receipt remain outstanding. Receipts are under
`build/alphus-v0.0.2/sa06-parity-marker-pinned-path-resniff-20261116T0145Z/`.

## SA-08 — exact catalog correction and current gate re-sniff (2026-11-16 04:33 UTC)

Fresh catalog runs show that the
pinned v0.0.2 tag, published v0.0.3, and current `main` all expose the same 62
selectors. The separate `feature/test-layout-gate` branch at
`186323772564aab918a3519265b4043762f50200` exposes 63, adding only
`test-layout`; `repository-layout` is already in the pinned release. A current
branch trial produced 1,343 errors (1,132 unmirrored test directories, 211
misplaced test modules). Keep the test-layout candidate disabled. The latest
`codex/sniff-006-domain-outputs` head at
`41d0d0b1037ecc1d5b1aa26d24d83d330eeb49e2` has the same 62 selectors as the
pin. The 82 live branch/tag refs did not change, and no new suitable gate was
found.

The installed Alphus distribution and `pyproject.toml` remain pinned to
v0.0.2 commit `3435f81aff7abac7716a5780d26319e8f314d61d`. All twelve profile
plans and runs completed with Python 3.11.18 and Ruff 0.16.1. Finding counts
and identities match the accepted prior scan. The profile selection contained
3,093 `.py` files; the separate 3,100-path source inventory also includes
seven `.py.in` templates and matches the previous inventory byte for byte.
Coverage remains informational on this dirty checkout, with five mapped
relationships unverified.

The first complexity-profile attempt picked up host Ruff 0.17.4 and failed its
configured 0.16.1 version contract. Re-running with `.venv/bin` first on
`PATH` completed all profiles; this was an invocation-environment correction,
not a KiCad source finding. Full CI, exact native KiCad, and clean-revision
source-test coverage were not run. Raw receipts are under
`build/alphus-v0.0.2/architecture-goal-current-resniff-20261116T0421Z/`.

## SA-01 / SA-08 — type the isolated PCB variant JSON boundary (2026-11-16 05:50 UTC)

The generated PCB variant probe runs inside the pinned KiCad interpreter and
cannot import the tooling package. Its duplicate-key JSON hook and request
decoder now use a local recursive `JsonValue` alias, then narrow into the
existing immutable request record. The request schema, board/project digest
binding, and serialized snapshot are unchanged. The architecture suite now
includes this `.py.in` template in both its opaque-collection audit and named
JSON-boundary inventory.

The native-probe and typed-boundary selections passed 13 tests. Ruff check and
format passed for both test modules and the standalone probe template; Rumdl
passed on the touched gate and execution-plan docs, and `git diff --check`
passed. After the test edit, the `test-quality` profile remained at zero
findings and matched its preceding result. The full
twelve-profile Alphus re-sniff immediately before this change matched the
accepted scan exactly; `.py.in` templates remain outside its `.py` profile
selection. The v0.0.2 pin was confirmed at the exact tag commit, the live 82
ref names and commit mappings were unchanged, and the v0.0.2, v0.0.3, and main
catalogs still matched at 62 selectors. Full CI, exact
native KiCad, and clean-revision source-test coverage were not run.

## SA-03 — bind selected history receipt digests to parsed bytes (2026-11-16 08:22 UTC)

The verification-history route now compares each overview digest with the digest
returned by the one capture used to parse that selected report. A mismatch stays
`STALE` and contributes no parsed evidence. The synthetic replacement regression
passed with the focused history, receipt, and architecture suites: 21 tests. Scoped Ruff,
project-aware Pyright, and `git diff --check` passed. Full CI and exact native
KiCad were not run.

## SA-01 / SA-08 — type the GLB inspection JSON route (2026-11-16 08:50 UTC)

`inspect_glb` now routes its decoded root, asset, buffer/image entries, meshes,
primitives, and attributes through the existing `_object` and `_list` validators.
Malformed roots, assets, and resource entries still return no inspection result;
malformed mesh candidates are still skipped; external resource URIs still mark
the GLB as non-offline. This replaces inline narrowing without changing the
viewer eligibility contract or splitting the 3D parser module.

The viewer regression now covers non-object roots, malformed object/array
locations, external URI values, and skipped versus valid mesh primitives. The
focused viewer and typed-boundary suites passed 12 tests. Ruff check/format and
project-aware Pyright passed. Alphus runtime-types fell from 46 to 39 findings:
the seven `three_d_glb.py` records disappeared and the remaining 39 identities
match the prior scan. Python-style remains at 240 and test-quality remains at
zero. The full twelve-profile scan immediately before this route was stable;
after the route, runtime-types, python-style, and test-quality were rerun. Full
CI and exact native KiCad were not run. Evidence is under
`build/alphus-v0.0.2/sa01-glb-json-ingress-validation-20261116T0850Z/`.

## SA-05 — type the source-test profile report adapter (2026-11-16 09:41 UTC)

The source-test coverage integration test previously treated Alphus profile
JSON as `dict[str, object]` and used casts to traverse `steps` and `findings`.
It now validates the external report through a small `TypedDict` contract and
Pydantic `TypeAdapter`, then reads finding messages with named fields. A
regression rejects a finding whose `message` is not a string. This tightens the
test adapter only; the evidence document, Alphus policy, and provisional gate
status are unchanged.

The focused source-test coverage suite passed four tests. Ruff check/format and
project-aware Pyright passed for the changed test module.

## SA-01 / SA-08 — type the GLB acceptance comparison ingress (2026-11-16 09:52 UTC)

The opt-in project acceptance helper used `json.loads` as `dict[str, Any]`
while removing the volatile `asset.extras.generated_at` field from generated
GLBs. It now validates the chunk as recursive `JsonValue`, narrows the root,
asset, and extras objects, and retains the existing non-JSON chunk bytes for
CLI/MCP comparison. The production viewer and serialized artifacts are
unchanged.

A synthetic GLB probe confirmed the timestamp normalization and binary-chunk
preservation. Ruff check/format and project-aware Pyright passed. The candidate
source-factory architecture suite passed four tests. The exact native
KiCad/project acceptance lane was not run.

`pyproject.toml` and the installed development environment still resolve
Alphus v0.0.2 to published commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. The exact published v0.0.3 and
current-main catalogs were compared again: all three expose the same 62
selectors. The live 82-ref inventory is unchanged, so no new released gate is
ready to enable.

All twelve configured profile plans and runs completed on a stable inventory
of 3,101 paths (3,094 `.py` files and seven `.py.in` templates). Every finding
identity and severity count matches the v250 baseline: runtime-types 39,
python-style 240, architecture-candidates 51, input-contracts one,
complexity-candidates 26, module-size-candidates three, and
source-test-coverage six informational records; the other five profiles
remain at zero.
The two error profiles still exit at their configured finding thresholds.

Tests, full CI, and
the exact native KiCad lane were not run. Receipts are under
`build/alphus-v0.0.2/user-requested-architecture-followup-resniff-20261116T0956Z/`.

### Optional path-discovery selector trial (2026-11-16 11:01 UTC)

The exact v0.0.2 catalog includes an existing, currently unconfigured
`path-discovery` selector. A disposable production-only policy trial reported
27 errors (seven implicit module roots, two implicit working directories, two
raw platform checks, fourteen path-string inspections, one path-string
comparison, and one URL-string inspection). A minimal probe modeling the old
summary-path resolution before stable-byte admission produced zero findings.
The selector therefore does not cover the source-bound path-identity issue
that prompted this review, and its current production backlog needs triage
before adoption. It remains disabled; this is not a new release-backed gate.

It is classified as a possible gate-coverage request,
not a confirmed Alphus defect. Raw trial and resniff receipts are under
`build/alphus-v0.0.2/path-discovery-gate-trial-20261116/` and
`build/alphus-v0.0.2/native-summary-receipt-final-resniff-20261116/`.

### SA-01 / SA-08 — connector unanchored coverage cohort ownership (2026-11-16 11:22 UTC)

The connector unanchored-coverage route now keeps its mutable per-scan cohort
state inside `_UnanchoredAliasCohortBuilder`. It adds divergence and partial-
open evidence through typed methods and emits cohorts in stable key order;
the route no longer passes a mutable mapping into a helper. The regression
keeps both evidence channels together for one cohort. A stale “undeclared
coverage” fixture now binds its report to the exact netlist digest, so it tests
the intended review finding rather than being blocked as mismatched evidence.

The focused connector/parity/architecture selection passed 27 tests. Ruff,
Pyright, and the focused Alphus `input-contracts` profile passed. The corrected
full scan completed all twelve profiles on a stable 3,102-path inventory
(3,095 `.py` files and seven `.py.in` templates): 39 runtime-types errors,
240 Python-style errors, 51 architecture warnings, zero input-contract
warnings, 26 complexity warnings, three module-size warnings, and six
informational source-test-coverage findings; the other five profiles had zero
findings. All 51 architecture family identities and every other profile's
finding records match the prior scan. The live 82-ref inventory was unchanged
at 11:25 UTC; all three compared catalogs still have 62 selectors. No new
release-backed gate is ready, and `path-discovery` remains disabled. Full CI, exact
native KiCad, and clean-revision source-test coverage remain unverified. Raw
receipts are under
`build/alphus-v0.0.2/connector-cohort-builder-resniff-pinned-ruff-20261116T1122Z/`.

### SA-05 — local clean-snapshot source-test qualification (2026-11-16 11:46 UTC)

To qualify the current dirty tree without staging or rewriting its branch, an
alternate Git index captured its complete tracked and untracked state into a
temporary commit, `b7a664ea43e2730b007ffaf22970615cb411dc9f`, with tree
`21eef5f6b6046d381ffd81a1ba130f34de1eb7d8`. A detached worktree at that
commit was clean before and after the run. The original branch remains at
`b0ebcff2d43035d18e7df5ef955e7fa64f4fdc94`; the original index was not staged.

Using Python 3.11.18 and the separate public template checkout at
`ed89536f0dbbcb013145af2994fef41b2250143e`, the three mapped test modules
passed 28 tests with no failures, errors, or skips. The revision-bound receipt
names the synthetic commit, records all three test files as passed, and
observes all eight configured source/test relationships. Alphus
`source-test-coverage` exits 0 with nine informational records, zero errors,
and a complete result with zero unverified, missing, or excluded relationships.
The profile explicitly does not assess test quality, and its rollout remains
provisional. Require the same evidence on a normal clean CI revision before
enabling enforcement; this local snapshot is not hosted-CI acceptance.

Receipts and snapshot metadata are under
`build/alphus-v0.0.2/sa05-clean-snapshot-qualification-b7a664ea43e2730b007ffaf22970615cb411dc9f/`.

At 11:50 UTC, `tests/test_ci_source_test_coverage.py` passed four tests in the
original checkout. The receipt directory also contains a 2.1 MB Git bundle for
the synthetic snapshot and a SHA-256 sidecar, so the exact test tree can be
restored against its recorded parent.

## SA-01 / SA-03 — validate grounding and return-pin route boundaries (2026-11-16 12:20 UTC)

The current worktree slice uses the shared `netlist_pin_net_index` for
component return-pin assignments, gates the grounding view on the authored
`required` discriminant, and keeps the serial-protocol number exclusion scoped
to numbered return-name recognition. The focused component-return,
architecture, return-name, and grounding-view suites passed 48 tests, including
pending and not-applicable grounding controls. Scoped Ruff check/format passed,
and the configured project Pyright run reported zero diagnostics. No module
move or serialized-contract change was part of this validation.

A committed minimal probe against the pinned Alphus v0.0.2 package produced
three `runtime-types` errors on branches over an explicitly declared,
imported four-member `TypeAlias` union. An equivalent same-file alias control
produced none; Pyright reported zero diagnostics. The
consumer source was left typed without suppression. The full-profile scan and
gate comparison remain the v254 evidence; this focused probe did not change
the current gate decision.

## SA-03 / SA-08 — staged view publication and Alphus re-sniff (2026-11-16 13:08 UTC)

The four shared electrical views now write to a private staging directory and
publish the final receipt only after `ElectricalViewEvidence.verify()` passes.
The regression mutates a retained netlist during rendering and confirms the
operation fails without leaving either a final receipt or staging directory.
The focused view and architecture selection passed 45 tests with one skip;
Ruff check/format and project-aware Pyright passed, with zero Pyright
diagnostics.

The post-change Alphus v0.0.2 scan completed all twelve profiles on a stable
3,103-path manifest. The 51 architecture family labels are unchanged; all 51
message bodies changed, so exact-message comparison reports 51 removals and 51
additions. A committed two-family probe confirms message churn when an
unrelated selected sibling is added. The current live release refs still yield 62
published selectors and no new gate to enable. Full CI and exact native KiCad
were not run. See the route entry in the [architecture backlog](ARCHITECTURE_BACKLOG.md)
and the current [Alphus gate log](ALPHUS_QUALITY_GATES.md).

## SA-03 — share staged receipt publication with review overview (2026-11-16 13:35 UTC)

`source_bound_receipt_publication.staged_source_bound_receipt` now serves the
four electrical views and review overview. Review overview's typed
`ReviewOverviewFreshnessEvidence` owns the captured project configuration,
source inventory, and selected-receipt assessments. A schematic mutation
during HTML rendering now raises without leaving final or staged output. The
focused review-overview/electrical-view/architecture selection passed 59 tests
with one skip; Ruff and project-aware Pyright passed.

All twelve Alphus v0.0.2 profiles completed on a stable 3,105-path manifest.
The 39 runtime-types and 240 Python-style findings are unchanged; both profiles
exit 1 at configured thresholds. Architecture retains 51 labels and 51
message bodies change. The expected membership moves one module out of
`electrical_*` and adds `review_overview_freshness.py` to `review_overview_*`.
All other non-architecture diagnostics are unchanged. The live 82-ref inventory
and 62-selector catalogs are unchanged; no new gate is ready. Full CI and exact native KiCad
were not run. See [the current route](ELECTRICAL_ANALYSIS_DATA_ROUTING.md) and
[Alphus gate log](ALPHUS_QUALITY_GATES.md).

`pyproject.toml` remains pinned to Alphus v0.0.2 commit
`3435f81aff7abac7716a5780d26319e8f314d61d`; the active `.venv` reports version
`0.0.2`, and the live tag still resolves to the same commit. All twelve profile
plans and runs completed on a stable 3,107-path source manifest with Python
3.11.18 and Ruff 0.16.1. The manifest SHA-256 is
`7077889d7d038d6f178c82db120f428df53b145f414aaa131b2f8dcc5ff9b40e`. Exact
diagnostics did not change from the 14:18 scan. Runtime-types and python-style
exit 1 at configured finding thresholds; the other ten runs exit 0.

The 82 live refs are unchanged. Published v0.0.3 and main
retain the 62-selector catalog. The `release/v0.1.0` ref is an untagged branch
at `d25ded12d33a07858a34a784b9d9e73631dd249a`; its diff removes the
`repeated-numeric-limits` and `source-test-coverage` selectors and presents no
new release-backed gate.

The local `test_module_size_architecture.py` failure is a separate KiCad
architecture backlog item: 23 modules lack reviewed ceilings, and the route
audit also found one stale ceiling. Alphus itself reports only three advisory
module-size warnings at its higher configured thresholds. Review module
responsibilities and data routes before deciding whether any files should
split; do not add blanket ceilings. Full CI and exact native KiCad were not
run.

## SA-03 — publish product-variant BOM comparisons atomically (2026-11-16 17:40 UTC)

The product-variant BOM operation now stages its outer comparison and both
nested product-visual receipts as one publication unit. The two frozen evidence
owners bind each nested report digest, staged receipt directory, declared
artifact hashes, and the shared live source-hash inventory. Nested reports
record final `before/` and `after/` paths before their page and JSON receipt are
serialized, so directory publication does not invalidate report identity.
Product and catalog meaning, status, output names, report schema, and CLI/MCP
contracts are unchanged. The route map is in
[PRODUCT_VARIANT_BOM_DATA_ROUTING.md](PRODUCT_VARIANT_BOM_DATA_ROUTING.md).

The product-variant and shared-publisher consumer selection passed 87 tests, including CLI/MCP
parity and a nested-receipt mutation during outer rendering. The mutation rejects publication and
leaves neither final output nor stage residue. Ruff check/format and strict project-aware Pyright
passed. The full configured Alphus v0.0.2 resniff completed all twelve plans and runs on a stable
3,117-path manifest. Runtime-types and Python-style remain at 39 and 240 findings; the other
profiles' counts are unchanged. The 82 live refs and 62-selector catalog are unchanged; no new gate
is ready. Full CI and exact native KiCad were not run. Raw scan and comparisons are under
`build/alphus-v0.0.2/product-variant-bom-staged-publication-resniff-20261116T1740Z/`.

**Next route audit:** trace product release preparation and its source/evidence
route. Keep the route's intent, retained evidence, source relation, approval,
and output publication boundaries explicit before considering any file move.

The development requirement and installed Alphus metadata remain pinned to published v0.0.2 commit
`3435f81aff7abac7716a5780d26319e8f314d61d`; a fresh heads/tags query confirms that v0.0.2, v0.0.3,
main, and candidate refs have not moved. All twelve profile plans and runs completed against a
stable 3,117-path manifest. Exact finding identities match the preceding complete scan in all twelve
profiles. The current 62-selector pin and previously verified published v0.0.3/main catalogs expose
no new gate to enable. Keep path discovery and unpublished test-layout and argparse-precedence
candidates disabled.

## SA-08 — post-route Alphus scan (2026-11-16 18:30 UTC)

The post-change scan completed all twelve plans and runs against a stable 3,119-path manifest
(SHA-256 `1cee5d247bc8ae1b6aab6a33ce3988cc2af3237ca02f6904a4b3847104dfb8a0`). The configured
opaque-mapping analysis remains part of Python-style and reports no findings. The 62-selector
catalog and 82 live refs are unchanged, so no new gate is ready; path-discovery, test-layout, and
argparse-precedence remain disabled. Full results and raw reports are recorded in
`docs/ALPHUS_QUALITY_GATES.md` and
`build/alphus-v0.0.2/post-release-failure-inventory-resniff-20261116T183010Z/`.

## SA-01 / SA-03 — make retained failure-output inventory consistency explicit

The release-preparation route creates a final output directory before portable,
native, electrical, export, and BOM checks finish. A late failure correctly
omits `manifest.json` and leaves a source-bound failure receipt, but its old
`retained_output_inventory_complete` flag only represented traversal/hash
success. Stable per-file reads did not prove that the directory tree stayed
unchanged while the inventory was assembled.

The route now has a focused owner in
`release_preparation_failure.py`. It observes a no-follow tree before and after
stable per-file hashing and returns typed `RetainedOutputInventory` state.
Receipt schema 3 records `retained_output_inventory_complete` and
`retained_output_inventory_stable`; an unstable inventory cannot be marked
complete. Schemas 1 and 2 remain readable without inferred stability. The
bounded two-observation check is not claimed to be atomic. The route map is
`RELEASE_PREPARATION_DATA_ROUTING.md`; CLI/MCP operation behavior is unchanged.

The regression injects an output file during hashing and verifies the receipt
reports an unstable, incomplete inventory. Stable inventories are checked for
their exact path and digest. The route selection passed 45 tests, including
CLI/MCP failure parity and release-scope integrations, with 21 subtests. Ruff
check/format and configured Pyright were clean after formatting. The first
test/Pyright invocations lacked the public template environment or explicit
project interpreter; corrected commands used the public template checkout via
`KICAD_TEMPLATE_ROOT` and the checkout's `.venv/bin/python` interpreter.

## SA-01 / SA-03 — release package create, verify, and restore route

The package lifecycle already has one canonical archive owner in
`hwrepo/packaging.py`, used by the CLI and MCP workflow. Creation binds a
captured manifest, readiness result, source/configuration capture, and complete
retained artifact inventory; it writes schema 3 package metadata and requires
a staged restore to pass before no-clobber publication. Source, manifest, and
artifact inventory are rechecked before publish, and the final package digest
must equal the staged-restore digest.

Restore and verify share one no-follow archive descriptor and bounded safe ZIP
extraction. Restore checks every indexed hash, source commit, manifest,
readiness, schema 2/3 project-configuration identities, and schema 3 artifact
inventory claims before publishing the checkout. It hashes the same archive
descriptor before atomic destination publication. Verify calls this restore
path in a temporary directory and clears the temporary destination from the
typed report. The route and its limits are in
`RELEASE_PACKAGE_DATA_ROUTING.md`; the archive digest is not a signature, and
package verification does not create or imply approval.

The existing package mutation, restore, and CLI/MCP parity regressions cover
these invariants. No new implementation gap justified duplicating the archive
service or splitting its cohesive 337-line owner. No test or static-analysis
command was run for this documentation-only route trace. The focused package
regressions and prior route work are listed in `ARCHITECTURE_BACKLOG.md`.

## SA-01 — apply independent-review policy to named release reviewers

The release approval route already captures team policy and per-project
governance assignments with exact source identities, then rechecks them at the
end of readiness. Candidate preparation writes `CANDIDATE` with no approval.
The route audit found one policy gap: `TeamPolicy.independent_review` was
enforced for governance-record review but release readiness only counted
distinct actor names. A selected electrical or mechanical reviewer could
therefore also be listed as a project author and still pass the release-specific
assignment check.

Added the shared `governance_records.reviewers_are_independent` predicate and
used it from both governance-record review and `release_approval.py`. When the
captured policy enables independent review, release readiness now rejects a
selected electrical or mechanical reviewer whose case-folded identity appears
among that project's authors. Integrator and release-authority roles remain
under their existing assignment checks. A regression verifies both enabled
and disabled policy behavior.

The release, governance, electrical-release, and configuration-scope selection passed 45 tests plus
seven subtests. Governance ownership, release-operation, and capability architecture passed 41
tests. Scoped Ruff and project-aware Pyright passed with zero diagnostics. Full CI and exact native
KiCad were not run. The route and its limits are recorded in `RELEASE_APPROVAL_DATA_ROUTING.md`:
approval values are repository-authored names and evidence references, not cryptographic proof of
human identity.

**Next route audit:** inspect how the release candidate, readiness result, and
approval changes are presented in saved reports and verification history; keep
`PASS`, named approval, and identity authentication distinct.

## SA-01 / SA-03 — separate authored release approval from computed history (2026-11-16 19:58 UTC)

The release-readiness view previously displayed the computed `PASS` or `FAIL`
without retaining the selected manifest's candidate/approved status or its
named `ReleaseApproval`. Verification history captured authored status but did
not compare approval records. A reader could not inspect those declarations
beside the computed readiness or see how the approval record changed between
saved snapshots.

`release_readiness_view_models.py` now owns schema 3 for the saved readiness
view, retaining `manifest_status`, typed `ReleaseApproval`, and the literal
`approval_identity_authentication: NOT_PROVIDED`. `release_approval_presentation.py`
is the shared escaped renderer for readiness and history. Verification-history
schema 3 carries typed approval and separately compares authored status,
approval, computed readiness, and receipt integrity. The freshness verifier
cross-checks captured status and approval against the selected manifest.
Schemas 1 and 2 remain readable; missing historical approval comparisons stay
unavailable rather than being inferred. `verification_timeline.source_ancestry`
is the named helper used by the history flow.

The focused publication, history, timeline, and review-handoff selection
passed 36 tests. Ruff check and format passed for all 17 touched Python files;
project-aware Pyright reported zero diagnostics with the active `.venv`
interpreter. See
the [release approval route](RELEASE_APPROVAL_DATA_ROUTING.md),
[verification-history route](VERIFICATION_HISTORY_DATA_ROUTING.md), and
[Alphus quality-gate record](ALPHUS_QUALITY_GATES.md). Full CI and exact native
KiCad were not run.

### SA-03 — stage measured-series import receipts (2026-11-16 21:48 UTC)

Measured-series import now writes `source.csv`, full-precision `data.csv`,
plots, and the typed report to a private stage. Frozen
`MeasuredSeriesFreshnessEvidence` checks captured source bytes, report and
artifact identity, and current source before the shared publisher atomically
publishes the receipt. An observed parse/plot/source failure remains an
explicit `FAIL` receipt; a late mutation or failed staged verification leaves
no final receipt. The schema and CLI/MCP route are unchanged. See the
[measured-series data route](MEASURED_SERIES_DATA_ROUTING.md).

The measured-series import/parity, comparison, physical-voltage, and thermal
selection passed 33 tests after the final source-root guard. Ruff, project-aware
Pyright, Rumdl, and `git diff --check` passed. Full CI and exact native KiCad
were not run. The post-route Alphus re-sniff is recorded in
[Alphus quality gates](ALPHUS_QUALITY_GATES.md).

### SA-03 — stage measured-run comparison receipts (2026-11-16 22:24 UTC)

The saved-run comparison now stages its report, source copies, HTML, and
optional interpolation and voltage evidence before publication. The new
`measured_comparison_evidence.py` owner admits saved runs, holds their exact
source bytes and identities, evaluates optional voltage inputs, reconstructs
the expected report and rendered output, and verifies exact staged artifact
bytes. A late input or artifact mutation removes both the stage and reserved
final directory. Historical sources that were already stale at selection
remain reportable. Report schema, output shape, and CLI/MCP service are
unchanged. The route boundary and semantics are in
`MEASURED_COMPARISON_DATA_ROUTING.md`.

The measured comparison, optional acceptance, interpolation, browser, and
publication architecture selection passed 19 tests with one existing skip.
Ruff and project-aware Pyright passed. Full CI and exact native KiCad were not
run.

**Next route audit:** continue the SA-01/SA-03 report inventory from the
backlog. Select the next route from its source, intent, freshness, and output
contract; do not split modules based only on line count.

### SA-01 / SA-03 — stage verification-timeline publication (2026-11-16 22:39 UTC)

The ordered verification timeline now publishes through the shared
source-bound staging boundary. Frozen `VerificationTimelineFreshnessEvidence`
retains the project source identity and every selected overview, release, and
readiness record. After serialization, it reloads those inputs, reconstructs
the schema-1 report and page, and checks both staged files before atomic
publication. Late input changes or page tampering leave neither a final receipt
nor a staging directory. Point order, missing/stale states, Git-only ancestry
proof, output names, report schema, and CLI/MCP service are unchanged. See
`VERIFICATION_TIMELINE_DATA_ROUTING.md`.

The timeline, CLI/MCP parity, and publication-architecture selection passed 11
tests. Ruff and project-aware Pyright passed. Rumdl and scoped diff validation
passed after the documentation update. Full CI and exact native KiCad were not
run.

**Next route audit:** continue the SA-01/SA-03 report inventory, selecting the
next gap from captured source, intent, freshness, and output behavior.

### SA-01 / SA-03 — stage thermal-review receipt publication (2026-11-16 22:52 UTC)

Thermal review now captures measured, capture, and optional requirement inputs
in frozen `ThermalReviewFreshnessEvidence` and writes to a private stage through
the shared source-bound publisher. Before publication, it reloads those inputs
and checks copied artifact hashes, the exact rendered page and serialized
report, and the complete receipt inventory. Late input mutation and staged-page
tampering leave no final or staging receipt. Missing, invalid, unselected, and
already-stale input states and the report schema remain unchanged. See
[`THERMAL_REVIEW_DATA_ROUTING.md`](THERMAL_REVIEW_DATA_ROUTING.md).

The thermal review and publication-architecture selection passed seven tests.
Ruff, project-aware Pyright, Rumdl, and scoped `git diff --check` passed. Full
CI and exact native KiCad were not run. The profile and ref comparison is recorded in
[`ALPHUS_QUALITY_GATES.md`](ALPHUS_QUALITY_GATES.md). Continue the report-writer
inventory from source, intent, freshness, and output behavior.

### SA-01 / SA-03 — named-variant parts review route

The named-variant parts route now admits current project sources and receipts,
uses the same verified native netlist bytes for identity and component
parsing, reconciles fitted schematic and PCB populations, and builds
quantities through the canonical purchasing planner. CSV rendering has a
focused `purchasing_review_csv.py` owner. Frozen captured inputs are verified
before and after rendering; parent and nested navigation artifacts are
verified in a private same-filesystem stage before atomic publication. The
route and its current-versus-historical and authority boundaries are recorded
in [`VARIANT_PARTS_REVIEW_DATA_ROUTING.md`](VARIANT_PARTS_REVIEW_DATA_ROUTING.md).

The focused variant-review, cross-probe, purchasing, parts-workflow, and
architecture selection passed 68 tests. Ruff and project-aware Pyright
passed. All twelve pinned Alphus profile plans and runs are recorded in
[`ALPHUS_QUALITY_GATES.md`](ALPHUS_QUALITY_GATES.md); no selector or finding
identity was added, and no gate is ready to enable. Full CI and exact native
KiCad were not run.

**Next:** resume the remaining operation inventory from the dependency-ranked
backlog, selecting by input ownership, freshness, failure behavior, and output
authority before considering a module split.

### SA-01 / SA-03 — stage board-variant comparison publication

Board-variant comparison already selected current findings, validated a
captured project configuration and native summary, and reread both named
variant observations after rendering. It wrote the page directly into the
final receipt before that last validation, however, so a changed source could
leave a partial receipt. The operation now captures the exact findings receipt
and summary bytes, rechecks configuration and project-source identity, reloads
both variant observations, reconstructs the typed comparison, and verifies the
rendered page, JSON report, and exact two-file inventory in a private stage
before atomic publication. The report schema, output names, CLI/MCP operation,
and no-purchasing/no-release authority remain unchanged. Its source and
artifact digest maps are immutable in memory and still serialize as JSON
objects. The route is in
[`BOARD_VARIANT_COMPARISON_DATA_ROUTING.md`](BOARD_VARIANT_COMPARISON_DATA_ROUTING.md).

Late variant-evidence mutation and staged-page tampering both leave no final
receipt or staging directory. The board-variant, named-variant parts,
cross-probe, and report-hash architecture selection passed 26 tests. Ruff,
project-aware Pyright, Rumdl, and scoped `git diff --check` passed. The tests
use synthetic retained native evidence; exact native KiCad and full CI were not
run. No module was split for size.

The parts-picker route is now recorded in
[`PART_PICKER_DATA_ROUTING.md`](PART_PICKER_DATA_ROUTING.md). It confirms that
candidate evaluation has a source snapshot and netlist checks, but native
capture, the draft, report serialization, and page rendering are written in
sequence to a caller-created final directory. The saved summary is not
revalidated after evaluation, and a late write failure can leave partial
outputs. The existing CLI, MCP, and local-assistant callers already share the
candidate and view services but own separate outer call order.

**Next implementation slice:** move the complete picker receipt through one
shared staged publication path. Keep `READY`, `NEEDS_CATALOG`, and diagnostic
`BLOCKED` behavior; recheck project sources and selected native evidence after
all renders; verify the final report, draft, and artifact inventory; preserve
the CLI/MCP parity contract and current selection preview/apply boundaries.

### SA-08 — board-comparison re-sniff (2026-11-17 01:16 UTC)

The installed dependency remains pinned to Alphus v0.0.2. All twelve profile
plans and runs completed on the stable 3,130-path manifest with Ruff 0.16.1.
The corrected pinned-Ruff
run and scan details are recorded in
[`ALPHUS_QUALITY_GATES.md`](ALPHUS_QUALITY_GATES.md).

### SA-01 / SA-03 — stage parts-picker publication (2026-11-17 01:48 UTC)

CLI, MCP, and the local assistant now prepare the picker through
`prepare_picker_receipt` in `part_picker_publication.py`. It captures one
project/CAD source snapshot, stages native capture, the empty selection draft,
report, text, and page together, then checks source and saved-native evidence,
candidate choices, serialized bytes, and the complete artifact inventory
before atomic publication. Late input drift yields a coherent `BLOCKED`
receipt without a draft; native diagnostics remain available. See
[`PART_PICKER_DATA_ROUTING.md`](PART_PICKER_DATA_ROUTING.md).

The picker, CLI/MCP, assistant, capability, safety, and parity selection
passed 137 tests and 167 subtests. Ruff and project-aware Pyright passed for
the touched Python modules. Full CI and exact native KiCad were not run. Full scan
and external bundle details are in
[`ALPHUS_QUALITY_GATES.md`](ALPHUS_QUALITY_GATES.md).

**Next:** continue the dependency-ranked SA-01/SA-03 operation audit. Select a
route from its user decision, source/evidence identity, freshness boundary,
failure states, and output authority; defer module movement until that route
shows a cohesive owner.

### SA-08 — final post-fixture Alphus re-sniff (2026-11-17 02:00 UTC)

After updating the synthetic native-summary fixture to the current project
configuration identity contract, all twelve pinned Alphus profile plans and
runs completed under the checkout's Python 3.11 and Ruff 0.16.1. The stable
3,132-path manifest has SHA-256
`133536a6708b4b0052eec1837ebd6dc330bd17baa648d1f757bd1ccdf2802d14`.
The earlier harness
run under host Python 3.9 failed at its final metadata lookup and was
discarded.

### SA-01 / SA-03 / SA-08 — stage parts order review and re-sniff (2026-11-17 02:52 UTC)

Parts order review now uses a frozen `PartsPreparationOperations` record to
hand receipt planning, input hashing, canonical preparation, and report views
into `parts_preparation_publication.py`. The publisher no longer imports the
workflow or recomputes the plan. It captures inputs, runs the canonical planner
in a same-filesystem stage, verifies source/input freshness and exact report,
CSV, render, manifest, and inventory projections, then publishes atomically.
The CLI, MCP, and local assistant continue to use the same typed operation.
The route is in
[`PARTS_ORDER_REVIEW_DATA_ROUTING.md`](PARTS_ORDER_REVIEW_DATA_ROUTING.md).

The focused parts order-review, workflow, assistant, MCP safety/capability,
and architecture selection passed 84 tests and 94 subtests. Ruff and
project-aware Pyright passed. Full CI and exact native KiCad were not run.

All twelve pinned Alphus v0.0.2 profile plans and runs completed with Python
3.11.18 and Ruff 0.16.1 on a stable 3,134-path manifest. Finding counts match
the previous scan: 39 runtime-types errors, 240 Python-style errors, 51
architecture warnings, 26 complexity warnings, three module-size warnings,
and six informational source-test-coverage records; the other six profiles
are clear. Every profile has the same semantic finding identities. The only
exact identity delta is the existing `parts_assistant.py` local-import
finding moving from line 344 to 345. Architecture family identities and all
member path sets are unchanged, while the 51 detailed messages changed.

The v0.0.2 pin, installed package, and live tag still resolve to
`3435f81aff7abac7716a5780d26319e8f314d61d`. Its catalog remains at 62
selectors; the published v0.0.3 feature-owned inventory contains the same
selectors, with none added or removed. No new release-backed gate is ready.
Keep `path-discovery`, package-boundary policy, and unpublished test-layout
and argparse-precedence candidates deferred. Opaque-mapping findings remain
zero. Raw profiles, manifests, refs, and comparisons are under
`build/alphus-v0.0.2/parts-order-review-staged-publication-final-resniff-20261117T0249Z/`.

**Next:** continue the dependency-ranked operation inventory from request
intent, evidence identity, freshness, failure states, and output authority.
Keep file movement secondary to that route review.

### SA-01 / SA-03 — reviewed selection receipt commit (2026-11-17 03:30 UTC)

Reviewed part selection stages its diff, locked map, and final report before
source edits. The source-edit transaction verifies post-write hashes and
publishes the staged receipt within its rollback boundary; a publication error
restores the project files and produces a `BLOCKED` report. CLI, MCP, and the
local assistant return the operation's report without a second save. The
receipt filename/byte verification and failure behavior are in
[`PART_SELECTION_DATA_ROUTING.md`](PART_SELECTION_DATA_ROUTING.md).

The focused picker, CLI/MCP extensions, assistant, selection architecture,
and MCP capability selection passed 73 tests and 76 subtests. Ruff and
project-aware Pyright passed. Full CI was not run.

**Next route audit:** inspect `auto_cad.py` and `cad_library.py` as one
source-mutation route. The latter imports the former's private `_Edit`,
`_receipt`, and `_write_edits`; trace their report publication and rollback
semantics before selecting a shared CAD source-edit owner.

### SA-01 / SA-03 — automatic CAD and sourced-library transaction (2026-11-17 04:03 UTC)

The audit found the same source/report commit gap in both routes. The new
`cad_source_transaction.py` owner stages and verifies the complete plan, diff,
and report before any project edit; checks source preconditions around each
replacement; and publishes the staged receipt inside the source rollback
boundary. Both CAD adapters now import this owner instead of private edit
helpers from `auto_cad.py`. Rollback tests cover publication failure in both
flows. Pytest was not run in this turn; Ruff, project-aware Pyright, Rumdl, and
scoped diff checks passed. The owner remains below the review limit, and no
module movement was made for size alone.

The completed Alphus v0.0.2 re-sniff ran all twelve plans and profiles with
Python 3.11.18 and Ruff 0.16.1. The main finding totals match the previous
scan. The source-test-coverage relationship now includes the CAD transaction
owner and its suites; all six declared relationships are unverified on this
dirty worktree. The live `release/v0.1.0` branch adds no selector, removes two
selectors, and rejects the current policy, so the v0.0.2 pin stays unchanged.
Raw receipts and the release selector
comparison are under
`build/alphus-v0.0.2/auto-cad-transaction-final-resniff-20261117T0403Z/`.

**Next:** resume the dependency-ranked operation audit from user intent,
source/evidence identity, freshness, failure behavior, and output authority.

### SA-01 / SA-04 — distinguish skipped and completed named-variant capture (2026-11-17 04:43 UTC)

The PCB component-inventory coordinator skipped named-variant capture when its
variant-specific rule modes were off. The report's nested coverage model then
defaulted to `NOT_APPLICABLE`, the same state returned when capture actually
ran, found stable sources, and established that the project declared no named
variants. That erased whether the route was inspected or not requested.

`PcbVariantPopulationCoverage` now defaults to `DISABLED`;
`capture_variant_population` continues to set `NOT_APPLICABLE` only after the
source-bound project inspection finds no variants. `COMPLETE` remains the only
state whose parsed sources can feed comparison, while `BLOCKED` may retain
partial artifact evidence for diagnostics but cannot expose comparison sources.
The route is documented in
[`PCB_VARIANT_POPULATION_DATA_ROUTING.md`](PCB_VARIANT_POPULATION_DATA_ROUTING.md).

A focused regression proves that a complete inventory evaluation with no named-variant capture
reports `DISABLED`; the paired no-variants capture test still proves that an inspected empty variant
set is `NOT_APPLICABLE`. The focused PCB lint selection passed 24 tests. Ruff check and format,
project-aware Pyright (zero diagnostics), Rumdl, and scoped `git diff --check` passed. All twelve
pinned Alphus v0.0.2 profiles completed against a stable 3,136-path Python manifest (SHA-256
`a5c2eecb7016e0ee5fc5b0eec5c1034a784edd96451ab2e4ed6b8f6ee5e7856a`). Their counts match v282: 39
runtime-type errors, 240 Python-style errors, 51 architecture warnings, 26 complexity warnings,
three module-size warnings, and seven informational source-test-coverage records; six profiles are
clear. A fresh live-ref inventory is byte identical to the v282 gate review: no new published
selector or gate is ready to enable, and the dependency stays pinned to the v0.0.2 commit. No report
schema or policy mode was added, and no module was split for size. Full CI and exact native KiCad
were not run.

**Next:** resume the dependency-ranked operation inventory from source
ownership, evidence identity, freshness, failure behavior, and output authority.

### SA-01 / SA-03 — revalidate and roll back product generation outputs (2026-11-17 05:04 UTC)

The generation route captured one typed registry/product/catalog input set and
checked it before writing, but then overwrote projections in several output
directories without checking those inputs again. A source change during the
write loop could leave outputs derived from a stale capture; a caught write
failure could leave a mixed output set.

`generation.generate` now publishes through `_publish_generation_outputs`.
It captures each target's prior bytes, checks the typed input set, writes each
file via same-directory atomic replacement, checks the resulting bytes, then
revalidates sources. A caught source or write failure restores previously
published bytes and removes newly created files and empty parent directories.
The rollback refuses to overwrite an output changed externally after this
operation published it. Existing permissions are preserved. Stale files
outside the selected output set remain for `drift` to report.

The route and its visibility/authority limits are in
[`GENERATION_OUTPUT_DATA_ROUTING.md`](GENERATION_OUTPUT_DATA_ROUTING.md). Two
focused regressions cover stale-source rollback and failure during the second
write. The generation-publication, CLI/MCP parity, and typed output-input
selection passed 13 tests and 14 subtests against the clean public template at
`KiCAD-Test@ed89536f0dbbcb013145af2994fef41b2250143e`. Ruff and project-aware
Pyright passed. Full CI and exact native KiCad were not run. The final Alphus
re-sniff and gate review are recorded below and in
[`ALPHUS_QUALITY_GATES.md`](ALPHUS_QUALITY_GATES.md).

**Next:** continue the dependency-ranked source/evidence inventory from the
remaining report-producing capabilities. Preserve explicit source identity,
failure-state meaning, and output authority; do not split modules to meet a
line threshold.

### SA-08 — generation-route Alphus re-sniff and gate review (2026-11-17 05:17 UTC)

The final pinned Alphus v0.0.2 scan completed all twelve profile plans and
runs on a stable 3,137-path Python manifest (SHA-256
`ba81047b8232dfc54967eed68aa93320b076651e1d70e28dbb7a0b6bc09152a4`). Its
counts match the prior route scan: 39 runtime-type errors, 240 Python-style
errors, 51 architecture warnings, 26 complexity warnings, three module-size
warnings, and seven informational source-test-coverage records; six profiles
are clear. Finding identities match the named-variant scan. The first
generation-publication scan briefly reported `concrete-inputs` and
`argument-mutation` findings in the new helper; the helper was changed to
return an immutable tuple, and neither finding remains.

The installed dependency remains pinned in `pyproject.toml` to the exact
published v0.0.2 tag commit `3435f81aff7abac7716a5780d26319e8f314d61d`. A
fresh, ref-name-sorted 82-ref inventory is byte-identical to the prior gate
review. The release/v0.1.0 candidate remains at
`d25ded12d33a07858a34a784b9d9e73631dd249a`; it adds no selector, removes
`source-test-coverage` and `repeated-numeric-limits`, and rejects the current
consumer policy. The pinned catalog remains at 62 selectors. No new gate is
ready to enable. Full CI and exact native KiCad were not run.

Raw profile, manifest, catalog, and live-ref receipts are under
`build/alphus-v0.0.2/generation-output-transaction-final-resniff-20261117T0512Z/`.

### SA-01 / SA-03 — bind foreign PCB conversion to captured bytes (2026-11-17 05:48 UTC)

Foreign PCB conversion hashed its external source and passed the original path
to KiCad. It checked that source after conversion, but it did not bind the
later dry-run import preview to the same source, current toolchain record, and
converted-board bytes.

The route now captures stable source bytes once and gives KiCad an ephemeral
same-suffix snapshot under the diagnostic receipt. Both local and container
runners consume that snapshot; it is removed after command execution. The typed
`ForeignPcbFreshnessEvidence` closeout checks the original source digest,
selected toolchain record, current converted-board digest, and the board digest
recorded by the import preview. Stale evidence fails the receipt and withholds
the separate import command. CLI and MCP still call the same service.

The data route is recorded in
[`FOREIGN_PCB_CONVERSION_DATA_ROUTING.md`](FOREIGN_PCB_CONVERSION_DATA_ROUTING.md).
Freshness tests cover source drift after preview, toolchain change, preview
board mismatch, and cleanup after a partial snapshot write; a container-lane
regression verifies the original source directory is not mounted. The
conversion and CLI/MCP selection passed 14 tests and 27 subtests, the
foreign-PCB owner suite passed 3 tests, Ruff passed, and project-aware Pyright
reported zero diagnostics. Full CI and exact native KiCad were not run. The
Alphus re-sniff for this route is recorded below.

**Next:** continue the source/evidence route inventory from the remaining
report-producing capabilities, retaining exact input identity and final
closeout checks without splitting modules for line-count targets.

### SA-08 — foreign PCB route Alphus re-sniff (2026-11-17 05:51 UTC)

All twelve pinned v0.0.2 profile plans and runs completed on a stable
3,138-path Python manifest with SHA-256
`3e922e5a89494fe01a136d93a3e31108c66effe1d788cb359c4c9e75bc8bcb2e`. Counts
match the previous scan: 39 runtime-type errors, 240 Python-style errors, 51
architecture warnings, 26 complexity warnings, three module-size warnings,
and seven informational source-test-coverage records; six profiles are clear.
Non-architecture finding identities match exactly. The 51 architecture family
identities and member paths are unchanged; their detailed messages changed.
The foreign PCB route adds no Alphus finding.

The pinned catalog remains at 62 selectors. The comparable 82-ref inventory
matches the prior gate review; current v0.0.3, `main`, test-layout, and
release/v0.1.0 refs have not moved. No new published gate is ready to enable.
Raw profiles and selector/ref comparisons are in
`build/alphus-v0.0.2/foreign-pcb-freshness-final-resniff-20261117T055136Z/`.

### SA-08 — final foreign PCB snapshot-cleanup re-sniff (2026-11-17 06:07 UTC)

The partial-write cleanup change was followed by all twelve pinned profile
plans and runs. The 3,138-path content manifest is
`b0ed5b105f469d6f63e41ba19afe684e73a333f98428055c3b3583037301b484`; profile
counts and finding identities match the preceding scan. Architecture family
identities and member paths are unchanged. The pinned catalog remains at 62
selectors and the same 82 live refs match the prior snapshot. The final evidence is under
`build/alphus-v0.0.2/foreign-pcb-snapshot-cleanup-final-resniff-20261117T060728Z/`.

### SA-01 / SA-03 — source-bind BOM diagnosis to the parts catalog (2026-11-17)

Project diagnosis previously read the parts catalog as a plain Pydantic model,
so its findings had no catalog byte identity to recheck. The BOM path now
captures one `CatalogSourceDocument[PartsCatalog]`, retains it alongside the
typed evaluation result, and rechecks it at diagnosis closeout. Catalog drift
adds a blocking `STALE_BOM_CATALOG`; malformed or missing catalog input remains
`BOM_INPUT`. The report schema and public surface did not change. Direct BOM
coaching uses the same capture and freshness check.

The complete route, failure states, source owners, and authority limits are in
[`DIAGNOSTICS_DATA_ROUTING.md`](DIAGNOSTICS_DATA_ROUTING.md). Its open portable-
report question remains explicit: the current saved `ProjectStaticPipelineReport`
handoff matches the project ID but carries no general provenance for all
policy/catalog inputs. The next design decision is to establish that provenance
before reports from callers outside the in-process verification route are
trusted.

The focused diagnosis/BOM regression selection passed two tests. Ruff
check/format passed, project-aware Pyright reported zero diagnostics, and the
new route, backlog, and Alphus gate documents passed Rumdl. The architecture
map and execution plan retain their existing 35 and 11 MD060 table-alignment
findings; this change added none. The final pinned Alphus v0.0.2
scan completed all twelve profile plans and runs on a stable 3,138-path Python
manifest (`32f5c3c66ee6995b86a8d62f8c0cd75de9c0862afee72f8144bc98265f3b6803`).
Profile counts and rule/path/severity identities match the previous scan: 39
runtime-type errors, 240 Python-style errors, 51 architecture warnings, 26
complexity warnings, three module-size warnings, seven informational
source-test-coverage records, and six clear profiles. The pinned catalog remains at 62 selectors and
the comparable live inventory at 82 unchanged refs; no new gate is ready to
enable. `pyproject.toml` and the installed distribution still pin the v0.0.2
tag commit. Full CI and exact native KiCad were not run.

Raw scan receipts are under
`build/alphus-v0.0.2/diagnostics-catalog-freshness-resniff-20261117T063103Z/`.

**Next:** define the source-provenance contract for a supplied portable
pipeline report. Keep report identity distinct from current project ID and
configuration identity; decide whether the handoff is a typed internal capture
or a recomputed result before changing module ownership. Include whether the
diagnosis journal should retain the checked source identities so a saved
coaching report can be audited after the current run.

The project and installed Alphus dependency remain on the published v0.0.2
tag commit. All twelve plans passed, and all twelve profiles ran on a stable
3,148-path source manifest with Python 3.11.18 and Ruff 0.16.1. Counts are 39
runtime-type errors, 241 Python-style errors, 52 architecture warnings, 26
complexity warnings, three module-size warnings, and seven informational
source-test-coverage records; six profiles are clear. The one new
`diagnostic_*` family candidate is recorded in the architecture backlog as an
ownership-map task, not a split request.

The pinned catalog remains at 62 selectors and the saved live inventory at
82 refs is unchanged. The v0.0.3 and current `main` commits are unchanged; no
new gate is ready to enable. Full tests, CI, and exact native KiCad were not run for this
re-sniff. Raw profiles and comparisons are under
`build/alphus-v0.0.2/post-user-re-sniff-20261117T0753Z-pinned-ruff/`.

The diagnostic and verification owner map is in
`docs/DIAGNOSTICS_DATA_ROUTING.md`. The v2 verification artifact index now
records registered root reports and nested native/electrical evidence, with
schema-1 compatibility and the `policy-deps/` boundary preserved. Focused
receipt/architecture tests passed 19/19; verification/history regressions
passed 29/29. See the latest architecture backlog checkpoint for implementation
details and the remaining runtime-provenance decision.

The project requirement, installed package, and live tag still identify
Alphus v0.0.2 at `3435f81aff7abac7716a5780d26319e8f314d61d`. All twelve
profile plans exited zero and all twelve profiles completed under Python
3.11.18 and pinned Ruff 0.16.1 on the same stable 3,148-path manifest as the
07:53 scan. Finding identities did not change. The pinned selector catalog
remains at 62 and the comparable upstream inventory remains at 82 refs; no
new published gate is ready to enable. Receipts are under
`build/alphus-v0.0.2/user-requested-v0.0.2-pin-resniff-20261117T0817Z/`.
No tests, full CI, or exact native KiCad were run for this re-sniff.

### SA-01 / SA-02 / SA-03 — map diagnostic and receipt ownership (2026-11-17 08:35 UTC)

The `diagnostic_*` family now has an owner/caller map: diagnosis input
identity, diagnosis rendering, shared operation request contracts, and shared
run-journal infrastructure. Keep these responsibilities explicit; the
prefix-family warning does not justify moving or splitting files.

Stage review confirms that project configuration, portable capture, native
validation, design lint, and electrical analysis each own their source
identity and closeout checks. `ProjectVerificationReport` composes these
stage results; `VerificationOutputManifest` binds the run report and
operation-start checkout snapshot for review overview and history. The v1
artifact index includes journal-root files but not all nested stage outputs.

A current build audit covered 54 saved manifests. The largest run tree has
1,598 files, including 1,569 generated `policy-deps/` runtime files and the
`policy-deps/lib64 -> lib` symlink. The current manifest has at most 13
entries; the largest non-environment tree has 28 artifact files plus
`verification.json`. Do not recursively hash the dependency environment as
if it were project verification evidence.

The route decision is a typed v2 stage/path/digest artifact index for
registered journal, native, lint, and electrical outputs; keep each stage's
source identities in its own report, retain v1 read compatibility, exclude
`policy-deps/`, and preserve the 2,000-entry history limit. Next define the
row/schema contract, implement capture in `verification_receipts.py`, and
update the overview/history readers to validate nested paths without changing
verification stage status when receipt freshness is unavailable.

### SA-01 / SA-08 — bind 3D model inventory and re-sniff (2026-11-17 13:39 UTC)

The model-inventory service now parses footprint assignments and embedded
CAD dependencies from one stable captured board source. The 3D report binds
that parsed digest to the later source inventory and checks freshness before
gallery finalization, including failed-render outcomes. Focused
model-inventory, visualization, contract, and ownership regressions passed 34
tests and 58 subtests. Ruff, formatting, repo-aware Pyright, and
`git diff --check` passed. The 13:07 Alphus v0.0.2 scan reported zero semantic
finding changes, an unchanged 62-selector catalog, and no new gate ready to
enable. See the dated [architecture backlog](ARCHITECTURE_BACKLOG.md) entry
and [Alphus quality-gate record](ALPHUS_QUALITY_GATES.md).

**Next:** audit model-population preview/apply for consistency across captured
assignment inputs, previewed mutations, applied bytes, and closeout freshness.

### SA-01 / SA-08 — model-map capture, publication, and apply closeout (2026-11-17)

The model-map route now uses `ModelPopulationInputs` as its capture owner.
Draft inventory, preview, and apply share a single typed project, manifest,
board, catalog, map, and model-source identity. Drafts and locked plans are
published only after freshness checks and are withdrawn on detected drift
while their exact generated bytes remain. Apply verifies the capture before
editing and confirms exact readback plus source freshness afterward; a failed
closeout rolls back only the operation's own board and manifest bytes.

Focused model-population, source-safety, inventory, and 3D ownership checks
passed 37 tests and 6 subtests. Ruff, formatting, Pyright with the checkout
virtualenv, and scoped `git diff --check` passed. The regression checkout was
the separate clean `KiCAD-Test` repository. The Alphus v0.0.2 profile re-sniff
completed at 14:26 UTC: all twelve plans were valid and all twelve runs
completed. The final profile totals are 39 runtime-type errors, 238
Python-style errors, 52 architecture advisories, 26 complexity advisories,
three module-size advisories, and ten informational source-test-coverage
records; six profiles have zero findings. The two error-threshold profiles
exit nonzero on their configured findings. The earlier complexity warning in
`populate_models` was removed by assigning validation and edit compilation to
the typed `model_population_plan.py` owner.

The three newly declared source/test relationships are unverified because the
worktree files are modified or untracked. This is revision-freshness reporting,
not a claim that the tests are absent or weak; keep the profile provisional.
The source manifest was stable during the scan. Full CI and exact native KiCad
were not run. Receipt finalization still happens outside the source-edit
transaction and remains a distinct closeout question.

The dependency and installed environment remain pinned to v0.0.2 at
`3435f81aff7abac7716a5780d26319e8f314d61d`. The live published v0.0.3 tag at
`997e4641c25339dcf31a510c3122aa50f8309ef1` keeps 62 check registrations and
adds morphology metadata, not a selector. The separate unpublished
test-layout branch remains disabled after its prior 1,360-finding consumer
trial. A stale local tag had conflated that branch with v0.0.3; the published
ref was checked directly. The current 82 live refs match the prior scan, so no
new gate is ready to enable. Raw profiles
and comparison evidence are under
`build/alphus-v0.0.2/model-population-route-resniff-20261117T142629Z-pinned-ruff/`.

**Next:** review the journal receipt finalization boundary after model-map
source edits, then rerun source/test freshness against a clean, matched
revision before changing the provisional coverage gate.

### SA-01 / SA-08 — journal receipt finalization and Alphus follow-up (2026-11-17 15:05 UTC)

The journal now writes result and error artifacts through atomic replacement,
then commits terminal `run.json` metadata last. Model-population apply requires
a finalized retained PLAN and captures the exact report, terminal metadata, and
locked map it relies on. Apply rechecks these inputs before and after source
edits. A journal write failure after a successful edit returns the truthful
`APPLIED` outcome with a separate `receipt_error`; it does not suggest a retry
that could duplicate edits. CLI output reports the receipt error and exits 2,
while MCP preserves the operation status and exposes the same error field.

Focused receipt, CLI, MCP, and model-population regression suites passed 72
tests and 20 subtests. Ruff check and format passed; project-aware Pyright
reported zero diagnostics; scoped `git diff --check` passed. All changed Python
modules and tests remain below 500 lines.

The follow-up Alphus v0.0.2 re-sniff completed all twelve profile plans and runs with Python 3.11.18
and Ruff 0.16.1. The stable selected source inventory contains 3,157 paths. All twelve finding
identity sets match the 14:26 scan; the only message-body change is refreshed architecture inventory
context. The dependency remains pinned to the exact v0.0.2 tag commit. Current upstream refs are
unchanged, and no new published gate is ready to enable. Full CI and exact native KiCad were not
run.

Raw profiles and comparison receipts are under
`build/alphus-v0.0.2/user-requested-live-resniff-20261117T1505Z/`.

**Next:** keep source-test coverage provisional until the mapped files can be
checked on a clean matched revision; continue the architecture backlog from
the next typed source-routing boundary.

### SA-05 — observe product supporting-file source/test execution contexts (2026-11-18 10:39 UTC)

The four source/test edges for `product_validation_inputs.py` now have direct
execution evidence from pytest-cov's per-test contexts. The repository-routing,
Product Visual, generation-publication, and release-variant freshness suites
all executed the mapped source file. Their contexts include 5, 13, 3, and 2
tests respectively. The focused selection passed 31 tests; the source module
had 48 of 58 statements covered (83%). The separate public `KiCAD-Test`
fixture checkout was clean at `ed89536f0dbbcb013145af2994fef41b2250143e`.

This proves those four routes execute the owner in this worktree. It does not
qualify all 24 source/test edges or establish revision freshness: the tooling
checkout has 1,560 dirty entries and the Alphus profile still reports 13
unverified relationships. Keep source-test coverage provisional until a normal
clean CI revision records the full map. Raw coverage data, contexts, and the
summary are under
`build/source-test-execution-contexts-20261118T1035Z/`.

### SA-05 — observe all mapped source/test execution edges (2026-11-18 10:48 UTC)

The full source-test selection ran all 14 mapped behavior suites against the
13 declared source modules. It passed 139 tests and 28 subtests. Pytest-cov
contexts observed all 24 declared source/test edges; no mapped edge was
unobserved. The 13 modules had 1,375 of 1,610 statements covered (85%). The
separate `KiCAD-Test` fixture remained clean at
`ed89536f0dbbcb013145af2994fef41b2250143e`.

This is run-level route evidence for the current worktree. It does not replace
the Alphus revision-bound receipt: this checkout still has 1,560 dirty entries,
and the profile reports 13 relationships unverified, zero missing. Keep the
source-test profile provisional until normal clean CI records the map. Full
raw contexts, JUnit, command, edge matrix, and summary are under
`build/source-test-map-full-contexts-20261118T1045Z/`.

### SA-01 — carry optional project-model identity as a named result (2026-11-18 11:14 UTC)

The measured-channel owner now returns `OptionalProjectModelRead[Model]` for
optional authored requirements and `ProjectModelCapture[Model]` for required
capture records. Path, digest, state, parsed value, and issues stay together;
invalid state/value combinations fail at construction. Physical-voltage and
thermal review use the named fields without changing report state or schema.
This is a data-route clarification, not a module-size split.

Ruff, formatting, checkout-venv Pyright, `py_compile`, and the full twelve
profile Alphus v0.0.2 scan completed. The two configured error thresholds
remain at 39 runtime-type and 238 Python-style findings. Architecture retains
52 stable family keys; the other eleven profile identities match the previous
scan. No new gate is ready to enable. Tests, full CI, and exact native KiCad
were not run. See the dated [backlog entry](ARCHITECTURE_BACKLOG.md) and
[quality-gate receipt](ALPHUS_QUALITY_GATES.md).

**Next:** continue the dependency-ranked source/evidence route audit; keep the
source-test coverage gate provisional until the complete map is observed on a
clean matched CI revision.

### SA-01 — carry current project source identity as a named route (2026-11-18)

`current_source` now returns `CurrentProjectSourceIdentity`, pairing the
configured source-hash inventory with the selected project-manifest digest.
Verification history, timeline freshness, review handoff, supplier analysis,
and the supplier fixture helper use named fields or retain the value intact.
The history and timeline architecture contracts were updated to enforce that
owner. Serialized report schemas and source-selection behavior are unchanged.

Ruff check and formatting passed; production Pyright reported zero diagnostics;
`py_compile` and the scoped whitespace check passed. The final Alphus v0.0.2
re-sniff used the checkout Ruff 0.16.1 after an earlier invocation selected
system Ruff 0.17.4 and was discarded. All twelve plans exited zero and all
twelve runs completed on a stable 3,159-path source inventory. Counts are 39
runtime-type errors, 238 Python-style errors, 52 architecture advisories, 25
complexity warnings, three module-size warnings, and 14 source-test-coverage
information records; the other six profiles are clear. The two error profiles
exit 1 at their configured thresholds. Non-architecture semantic finding
identities match the prior accepted scan; three runtime-type and one
Python-style exact records shifted only in source coordinates. All 52
architecture family keys are stable, with refreshed message bodies.

The live 82 refs and pinned 62-selector catalog are unchanged. No new gate is ready; keep
`test-layout` and `path-discovery` disabled. The source-test profile remains provisional at zero
checked, 13 unverified, and zero missing. Raw accepted evidence is under
`build/alphus-v0.0.2/current-source-identity-final-resniff-20261118T1135Z-pinned-ruff/`.

### SA-01 — name project-owned source paths (2026-11-18 12:02 UTC)

`project_owned_source_path` now returns immutable `ProjectOwnedSourcePath`
with named `absolute_path` and `repository_path` fields. Six call sites across
measured-series import, measured-channel evidence, measured comparison, and
review handoff now access the relevant field by name. The route docs and
capability map describe the ownership; persisted report schemas and source
selection remain unchanged, and no module was split.

Ruff check/format, production Pyright configured to use `.venv/bin/python`,
`py_compile`, and scoped `git diff --check` passed. A fresh full Alphus scan
used the pinned Ruff 0.16.1: all twelve plans passed and runs completed on a
stable 3,159-path inventory. Counts remain 39 runtime-type errors, 238
Python-style errors, 52 architecture advisories, 25 complexity warnings, three
module-size warnings, and 14 provisional source-test-coverage information
records; six profiles are clear. All twelve semantic finding identities match
the previous scan, including all 52 architecture family keys.

The installed dependency and live `v0.0.2` tag resolve to
`3435f81aff7abac7716a5780d26319e8f314d61d`; the 82 live refs and 62-selector pinned catalog are
unchanged. No new gate is ready to enable; keep `test-layout` and `path-discovery` disabled. The
separate external ledger advanced to v303. Raw profiles are under
`build/alphus-v0.0.2/architecture-current-route-final-resniff-20261118T1156Z-pinned-ruff/`.

**Next:** continue the dependency-ranked source/evidence route audit. Keep the
source-test profile provisional until a clean, revision-matched CI run observes
the complete declared route map.

### SA-01 — name the product source and byte capture (2026-11-18 12:51 UTC)

`product_source_inputs.read_product_source` returned the parsed source
identity and original bytes positionally. The owner now exposes immutable
`ProductSourceCapture` with named `source` and `content` fields and verifies
that the bytes match the identity digest. Product visualization uses both
fields; variant and revision BOM routes use the named identity. The old tuple
function and compatibility exports remain available. Route documentation was
updated, with no module split or report-schema change.

Ruff check and format, production Pyright with the checkout interpreter,
`py_compile`, scoped `git diff --check`, and product-route Markdown checks
passed. The complete twelve-profile Alphus v0.0.2 re-sniff completed on a
stable 3,159-file `.py` inventory. Four existing source files changed since
the prior accepted scan; no paths were added or removed. Finding identities
match across all twelve profiles and all 52 architecture family keys remain
stable. The live 82-ref inventory is unchanged, the pinned catalog has 62
selectors, and no new published gate is ready. Raw accepted evidence is under
`build/alphus-v0.0.2/product-source-capture-route-resniff-20261118T125013Z-pinned-ruff/`.

The source-test profile remains provisional on this dirty checkout. Tests,
full CI, and exact native KiCad were not run.

**Next:** continue the dependency-ranked source/evidence route audit. Keep the
source-test coverage gate provisional until a clean matched CI revision
observes the complete declared route map.

### SA-01 — pair CAD cache identity with its validated bundle (2026-11-18)

`cad_source.py` now returns `CadSourceCacheSelection` from both cache lookup and
build, keeping the content-addressed directory paired with its validated
`CadSourceBundle`. `fetch()` uses the pair when advancing the current pointer
and creating `CadSourceReport`; `cad_step.review` compares both values after
revalidation. The source contract and CLI/MCP report shape are unchanged. See
`docs/CAD_SOURCE_DATA_ROUTING.md` for the capability and evidence route.

**Next:** continue the dependency-ranked source/evidence route audit. Keep the
source-test coverage profile provisional until a clean, revision-matched CI
run observes the complete declared route map.

### SA-01 / SA-03 / SA-05 / SA-08 — bind drawings to retained bytes (2026-11-18 20:05 UTC)

The findings-view native adapter returned each drawing and its parsed SVG bytes
as an unnamed pair. `ReviewDrawingCapture` now carries the drawing identity and
bytes together and validates the SHA-256. `bind_schematic_drawings` returns a
frozen `SchematicDrawingBindingResult` with named drawings, source bindings,
tree digest, and issues. The findings-view assembler uses those fields through
rendering and staged publication. Serialized reports, CLI/MCP operations, and
the output layout are unchanged; no module split was needed.

The source-test map now covers 20 source modules, 33 edges, and 21 test files.
The focused findings-view suite passed 14 tests with the separate public
template checkout configured. Ruff, formatting, Python 3.11 compilation, and
scoped Pyright passed. The working tree remains dirty, so source-test coverage
has 20 unverified source records plus its aggregate incomplete record.

The final twelve-profile Alphus v0.0.2 scan reports 39 runtime-type errors,
238 Python-style errors, 52 architecture advisories, 25 complexity warnings,
three module-size advisories, and 21 provisional source-test information
records. The source inventory remains 3,160 paths with the same path-set hash
as v313. The live 82 refs and published v0.0.2/v0.0.3 catalogs remain at 62
selectors. `path-discovery` has the same 29 rule/path/message identities; two
line locations moved with the edited adapter. The unpublished test-layout
candidate remains at 1,381 findings (1,166 unmirrored directories and 215
misplaced modules). No new published gate is ready to enable.

Full CI and exact native KiCad were not run. Raw profile, candidate, catalog,
and ref evidence is under
`build/alphus-v0.0.2/current-user-requested-resniff-20261118T20Z/post-route-final/`.

**Next:** continue the dependency-ranked source/evidence route audit. Keep the
source-test coverage profile provisional until clean matched CI observes all
declared routes.

### SA-01 / SA-03 / SA-05 / SA-08 — capture governance bytes with identity (2026-11-18 19:22 UTC)

Governance file reads now retain `GovernanceSourceCapture(source, content)`;
construction verifies the exact-byte SHA-256 binding, and team-policy and
assignment parsing use the captured bytes. Release approval consumes the
typed `GovernanceRecordDocument`. The source-test map now covers 17 source
modules, 30 edges, and 20 test files. The focused governance suites passed 15
tests; the worktree remains dirty, so no revision-bound source-test receipt
was published. Alphus therefore reports 18 provisional information records.

The exact Alphus v0.0.2 pin, installed metadata, and live tag still resolve to
`3435f81aff7abac7716a5780d26319e8f314d61d`. The corrected twelve-profile scan
used checkout Ruff 0.16.1 and reports 39 runtime-type errors, 238 Python-style
errors, 52 architecture warnings across the same 52 family keys, 25
complexity warnings, three module-size warnings, and 18 source-test
information records. Other profile findings match the prior accepted scan.
The first scan attempt used system Ruff 0.17.4 and was discarded as an
environment mismatch.

The live 82-ref inventory matches the prior snapshot. The pinned v0.0.2 and
published v0.0.3 catalogs each have 62 selectors; the separate unpublished
`feature/test-layout-gate` candidate has 63 and still reports 1,381 errors
(1,166 unmirrored test directories and 215 misplaced modules). The pinned
`path-discovery` trial remains at 29 identical findings. `argparse-precedence`
remains advisory-only with 59 unassessed records and zero precedence-risk
findings. No new published gate is ready to enable.

The exact scan, candidate trials, and source/test-route evidence are under
`build/alphus-v0.0.2/governance-source-capture-resniff-20261118T1906Z-pinned-ruff/`.

**Next:** continue the dependency-ranked source/evidence route audit. Keep the
source-test coverage profile provisional until clean, revision-matched CI
observes the complete declared route map.

### SA-01 — inspect assembly GLBs from the captured source bytes (2026-11-18)

The assembly review hashed stable board/enclosure reads, then structurally
inspected the files by reopening their paths. `three_d_glb.inspect_glb_bytes`
now uses the same parser as the existing path entry point, while
`AssemblyGlbCapture` keeps the stable read, digest, and `GlbInfo` together.
Both model checks and the staged board artifact use the captured value. The
serialized report and public path-based inspector remain unchanged.

Ruff check/format, production Pyright with the checkout interpreter,
`py_compile`, and scoped `git diff --check` passed. The final v0.0.2 Alphus
scan completed all twelve plans and profiles with checkout Ruff 0.16.1; counts
and finding identities match the prior scan, with 52 stable architecture
family keys. Only the two owning Python files changed content in the stable
3,159-path inventory. Tests, full CI,
and exact native KiCad were not run.

Raw accepted evidence is under
`build/alphus-v0.0.2/assembly-glb-capture-route-final-resniff-20261118T171850Z-pinned-ruff/`.

**Next:** continue the dependency-ranked source/evidence route audit. Keep the
source-test coverage gate provisional until a clean matched CI run observes
the complete declared route map.

### SA-01 — capture named-variant artifacts as typed source evidence (2026-11-18)

`cross_probe_variant.py` now keeps each of the nine declared artifacts in a
`VariantArtifactCapture` with its repository path, resolved path, digest, and
bytes. Command evidence, the netlist, component identity, and both position
exports are parsed from those retained bytes. All nine captures are checked
again against the project tree before the observation returns.
`pcb_variant_position_export.py` now owns byte-based parsers; its existing
path-based readers remain adapters. This closes the handoff between native
artifact identity and parsed variant population without changing report
schemas or splitting modules.

Ruff check/format, project-aware Pyright with the checkout interpreter,
`py_compile`, and scoped `git diff --check` passed. The complete Alphus v0.0.2
twelve-profile re-sniff used checkout Ruff 0.16.1: all profile identity keys
match the prior accepted scan, with 52 stable architecture family keys. Counts
remain 39 runtime-type errors, 238 Python-style errors, 52 architecture
advisories, 25 complexity warnings, three module-size advisories, and 14
provisional source-test-coverage information records. No new published gate is
ready to enable. The source-test profile remains provisional; tests, full CI,
and exact native KiCad were not run.

Raw profile, inventory, and upstream-ref evidence is under
`build/alphus-v0.0.2/user-requested-current-route-resniff-20261118T142639Z-pinned-ruff/`.

**Next:** continue the dependency-ranked source/evidence route audit. Preserve
source identity through each parse and consumer handoff; defer file movement
until the data routes are decided.

### SA-01 — carry assembly-contract capture through clearance (2026-11-18)

Assembly review now returns a named `AssemblyContractCapture` internally while
preserving its tuple compatibility adapter. Assembly clearance uses that typed
capture for both placement and clearance contracts, keeps path/bytes/digest
together through freshness validation, and checks that the nested assembly
review report binds the same placement path and digest. The two route documents
record this ownership. Serialized reports and CLI/MCP behavior remain
unchanged; no module split was needed.

**Next:** continue the dependency-ranked source/evidence route audit. Keep the
source-test coverage gate provisional until a clean matched CI revision
observes the complete declared route map.

### SA-01 — carry supplier-review identity as a named capture (2026-11-18)

Supplier handoff preparation and submission now consume
`SupplierPartsReviewCapture(source_path, report, sha256)` from the supplier
handoff model owner. The capture binds the selected saved report to the exact
bytes parsed into `PurchasingReport`. Preparation stores its path and digest in
the existing plan/precondition fields; submission recaptures them and checks
the selected path against the plan. The route is documented in
`docs/SUPPLIER_HANDOFF_DATA_ROUTING.md`.

Ruff check/format, Python 3.11 `py_compile`, focused Pyright with the checkout
interpreter, scoped Rumdl, and whitespace checks passed. The full twelve-profile
Alphus v0.0.2 re-sniff preserved every finding identity and all 3,159 source
paths.

**Next:** continue the dependency-ranked source/evidence route audit. Keep the
source-test coverage profile provisional until a clean, revision-matched CI
run observes the complete declared route map.

### SA-01 / SA-03 / SA-05 / SA-08 — capture CAD bundle bytes (2026-11-18)

`cad_bundle_inspection.py` now owns manifest/member capture and validation,
including the internal `CadBundleManifestCapture`, `CadBundleFileCapture`,
`CadBundleFileSet`, and `CadBundleValidation` records. It parses the manifest
from the stable bytes it retains and validates each asset against its declared
digest. `cad_library.py` keeps plan/apply and the staged source transaction;
its `CadLibraryImportBuild` names the handoff. STEP review imports inspection
and native footprint normalization directly from the new owner. The existing
`cad_source_models.py` import boundary remains unchanged. This was an ownership
split based on the capture/validation versus import lifecycles; no size
exception remains for `cad_library.py`.

The source-test map now covers 23 source modules, 37 edges, and 22 test files.
Its current scan has 24 information records: 23 unverified source records and
one aggregate incomplete record because this checkout is dirty. A clean,
revision-matched run is still required before promotion.

Ruff check/format, focused Pyright with the checkout interpreter, Python 3.11
compilation, scoped whitespace checks, and the focused CAD suites passed (40
tests and 26 subtests). All twelve Alphus v0.0.2 profiles completed with
checkout Ruff 0.16.1. Counts remain 39 runtime-type errors, 238 Python-style
errors, 52 architecture warnings with the same family keys, 25 complexity
warnings, three module-size warnings, and 24 provisional source-test
information records. The 3,162-path manifest remained stable during the scan.

The live 82 branch/tag refs match the prior snapshot. Published v0.0.3 and
current `main` retain the pinned catalog's 62 selectors. `path-discovery`
still produces the same 29 findings. The unpublished 63-selector
`test-layout` candidate now reports 1,382 findings (1,167 unmirrored test
directories and 215 misplaced modules), adding one diagnostic for
`tests/test_cad_bundle_inspection_architecture.py`. Keep both candidates
disabled; no new gate is ready. Full CI and exact native KiCad were not run.

### SA-01 / SA-03 / SA-05 — retain project-model bytes through review (2026-11-18)

The shared measured-channel reader now retains exact JSON bytes with their path,
SHA-256, and parsed model. Required capture and optional requirement records
remain typed through thermal review, physical-voltage review, and measured-run
acceptance. Publishers stage the captured values directly, while freshness
checks reload the selected project sources before the receipt is committed.
Invalid, missing, and unselected requirement states remain distinct. The
serialized report shapes and CLI/MCP routes are unchanged; no module split was
needed.

`quality-gates.toml` now maps 28 production sources across 53 source/test edges
and 29 test modules. The thermal, physical-voltage, measured-comparison, and
acceptance selections passed 29 tests. Ruff check/format, package Pyright with
the checkout interpreter, Python 3.11 compilation, and scoped whitespace
checks passed. The checkout is dirty, so source-test evidence remains
provisional pending a clean revision-matched run. Full CI and exact native
KiCad were not run.

No module split was driven by line count.

**Next:** continue SA-01 at the next source/evidence handoff where selected
identity, captured bytes, parsed values, and consumer freshness remain
separate. Keep source-test coverage provisional until clean matched CI
observes the complete map.

### SA-01 / SA-03 / SA-05 / SA-08 — capture named-variant netlist bytes (2026-11-18)

Named-variant population capture now parses each schematic netlist from the
bytes retained by `NativeNetlistObservation`. The source record carries a
`PcbVariantNetlistReceipt` with the captured path and digest, and
`PcbVariantPopulationCapture` requires that receipt to match the serialized
coverage evidence. Before returning `COMPLETE`, capture rechecks every netlist
observation; a mutation produces `BLOCKED` and no parsed comparison sources.
No report schema or surface behavior changed, and no module split was made.

The source-test map now covers 30 sources, 57 edges, and 32 test files. Its
31 information records remain provisional (30 unverified sources and one
aggregate incomplete record) because the checkout is dirty. The focused PCB
population selection passed 29 tests; Ruff check/format, production Pyright,
Python 3.11 compilation, and scoped whitespace checks passed. The touched test
module still has legacy Pyright diagnostics elsewhere; this regression adds
none.

All twelve v0.0.2 profiles were rerun: 39 runtime-type errors, 238
Python-style errors, 52 architecture warnings, 25 complexity warnings, three
module-size warnings, and 31 provisional source-test information records; six
profiles are clear. The installed distribution and live tag resolve to
`3435f81aff7abac7716a5780d26319e8f314d61d`. The latest selector/candidate
comparison remains the 22:33 UTC result in
[`ALPHUS_QUALITY_GATES.md`](ALPHUS_QUALITY_GATES.md); no new gate is ready to
enable. Full CI and exact native KiCad were not run.

Raw profile reports are under
`build/alphus-v0.0.2/pcb-variant-netlist-capture-route-20261118/`.

### SA-01 / SA-03 / SA-05 — recheck named-variant position exports (2026-11-18)

The all/fitted position exports now project into typed path/digest identities.
`position_exports_match` uses the position-export owner’s stable read and
verified parser for each artifact. Capture performs this check after native
exports finish and before constructing `COMPLETE`; any changed or missing CSV
raises into the existing `BLOCKED` path. The property is excluded from the
serialized evidence model, preserving its report shape.

The source-test map now covers 32 source modules, 60 edges, and 33 test files.
Its 33 information records remain provisional (32 unverified sources and one
aggregate incomplete record) because this checkout is dirty. The focused PCB
selection passed 32 tests. Ruff check/format, production Pyright, Python 3.11
compilation, and scoped whitespace checks passed.

Six affected v0.0.2 profiles were rerun: runtime-types 39 errors, Python style
238 errors, architecture 52 warnings, module-size three warnings, and
source-test coverage 33 provisional records; Pydantic practices remains clear.
Full CI
and exact native KiCad were not run.

**Next:** inspect variant command-report artifacts for post-capture freshness.

### SA-01 / SA-03 / SA-05 / SA-08 — verify named-variant command reports (2026-11-18)

Named-variant capture now exposes the netlist, all-position, fitted-position,
board-presence, and variant-export command reports as typed path/digest
artifacts. `pcb_variant_capture_freshness.py` rechecks those reports together
with the captured netlist and position exports before coverage becomes
`COMPLETE`; missing or changed outputs keep the capture blocked. The evidence
model adds a computed artifact view and does not change serialized report
fields. Freshness orchestration moved to a focused owner because the capture
module was at its review ceiling; this was a behavior boundary, not a
line-count split.

The source-test map now covers 33 sources, 63 source/test edges, and 34 test files. Its 34
information records remain provisional (33 unverified sources and one aggregate incomplete record)
because this checkout is dirty. The focused PCB selection passed 38 tests. Ruff check/format,
focused Pyright, Python 3.11 compilation, Rumdl, and scoped whitespace checks passed. The full
twelve-profile Alphus v0.0.2 scan and current candidate-gate review are recorded in
[`ALPHUS_QUALITY_GATES.md`](ALPHUS_QUALITY_GATES.md). Full CI and exact native KiCad were not run.

Raw profile and candidate reports are under
`build/alphus-v0.0.2/variant-command-report-freshness-20261118T2356Z/`.

**Completed:** board-presence probe identity and snapshot freshness; details follow.

### SA-01 / SA-03 / SA-05 / SA-08 — named-variant probe bytes (2026-11-19 UTC)

Named-variant board-presence capture now retains the exact snapshot bytes, path,
and digest with the internal probe receipt. The request digest is bound to the
bytes observed before execution. The copied probe script, request, snapshot,
command report, netlists, position exports, and variant command reports are
rechecked before coverage can become `COMPLETE`. A mutation blocks completion.
The snapshot parser consumes the same stable bytes that are hashed. Public
coverage fields and serialized report shape are unchanged. This follows the
capture/freshness owner boundary and does not create a line-count-driven split.

The source-test map remains at 33 source modules, 63 edges, and 34 test files.
All 33 source records plus the aggregate record remain provisional because the
checkout is dirty. The focused synthetic PCB selection passed 43 tests. Ruff
check/format, focused Pyright, Python 3.11 compilation, Rumdl, and scoped
whitespace checks passed. Full CI and exact native KiCad were not run.

All twelve Alphus v0.0.2 profile plans and runs completed with configured Ruff
0.16.1. Results are 39 runtime-type errors, 238 Python-style errors, 52
architecture warnings, 25 complexity warnings, three module-size warnings,
and 34 provisional source-test information records; six profiles are clear.
The pinned, published v0.0.3, and exact current-main catalogs each have 62
selectors. `path-discovery` remains at the same 29 finding identities. The
unpublished test-layout candidate remains at 1,383 findings; the
argparse-precedence candidate remains at 59 informational, unassessed findings.
Neither is ready to enable. See [Alphus quality
gates](ALPHUS_QUALITY_GATES.md) for the full scan evidence.

Raw scan and candidate reports are under
`build/alphus-v0.0.2/board-presence-probe-freshness-resniff-20261119T0033Z/`.

See the 2026-12-04 checkpoint below for the completed route and its next
architecture decision.

### SA-01 / SA-03 / SA-05 / SA-08 — named-variant report publication (2026-12-04)

The board-presence response now travels from capture to the serialized design-lint
report with its exact snapshot path and SHA-256. The probe parses the same stable
bytes it hashes, malformed responses retain their artifact identity, and all
probe, request, snapshot, command-report, netlist, and position-export identities
are checked before `COMPLETE`. Schema v15 requires the snapshot identity for a
complete named-variant result and verifies the project, schematic, and board
hashes against the report source inventory; v13 and v14 remain readable. The
route is documented in the
[PCB variant population data routing](PCB_VARIANT_POPULATION_DATA_ROUTING.md).

Probe capture and the native command adapter now have explicit owners in
`pcb_variant_presence_probe.py` and `pcb_variant_native_command.py`. This follows
the native-capture and source-identity boundaries established by the route; no
module was moved solely to reduce its line count. The source-test map now records
35 modules, 70 owner-to-test edges, and 36 test files. Its 36 information records
remain provisional because the worktree is dirty (35 source records plus one
aggregate incomplete record).

The focused synthetic route selection passed 109 tests. Ruff check/format,
project-configured Pyright on the three production owners, Python 3.11 compilation,
and `git diff --check` passed. The new route document passes Rumdl; broader
historical architecture and gate logs still report pre-existing table and line
length findings. Full CI and exact native KiCad were not run.

The development dependency, installed package, and live v0.0.2 tag resolve to
`3435f81aff7abac7716a5780d26319e8f314d61d`. The 12 pinned profiles report 39
runtime-type errors, 238 Python-style errors, 52 architecture warnings, 25
complexity warnings, three module-size warnings, and 36 provisional source-test
information records; six profiles are clear. The pinned and two exact candidate
catalogs each contain 62 selectors. The byte-hash candidate finds 156 repeated
call sites in one aggregated error when configured against
`content_digest.digest_bytes`; the domain-output candidate remains opt-in and
reports zero without a declared domain-return contract. Neither candidate is
ready to enable.

The full scan and candidate receipts
are under
`build/alphus-v0.0.2/architecture-route-report-publication-20261204/`.

**Next:** continue the dependency-ranked route audit by selecting a typed
source/evidence handoff with multiple consumers. Use the route map and capability
owners to decide what to change before moving files; do not use module size as
the organizing target.

### SA-07 / SA-05 — project validation contract ownership (2026-12-04)

The shared `ProjectValidationContract` is now an explicit `TypeAlias` over its
five discriminated project variants. The regression checks the Pydantic
`kind` discriminator and the `ProjectConfig.kind` consistency barrier. The
architecture map names the authored-intent owner separately from captured
configuration identity and freshness. The source-test map now includes
`project_models.py` and its architecture suite; its result remains provisional
on this dirty checkout. No report schema, serialized project contract, or
module layout changed.

The focused architecture suite passed four tests. Ruff check/format, Pyright
(zero diagnostics), Python 3.11 compilation, and `git diff --check` passed. A
broader attempt that also selected `tests/test_validation.py` could not set up
because `KICAD_TEMPLATE_ROOT` was not configured; the focused contract suite
does not need that checkout. The documentation lint wrapper could not find its
native Rumdl binary. Full CI and the exact native KiCad lane were not run.

### SA-01 / SA-03 / SA-05 / SA-08 — verify history snapshot routing (2026-12-04 07:21 UTC)

The verification-history route now documents the distinct source, snapshot,
receipt, approval, readiness, freshness, and publication owners. CLI and MCP
continue through the same comparison service. The report distinguishes authored
release declarations from computed readiness, leaves identity authentication
explicitly NOT_PROVIDED, and rejects publication when selected evidence changes
during rendering.

The source/test map now records the history coordinator, shared history/timeline
change calculator, and freshness checker against the behavior suites that run
them. The map covers 39 sources, 76 execution edges, and 39 distinct test files.
The focused history/timeline/release selection passed 30 tests with the separate
public template checkout configured. Alphus source-test coverage reports 39
unverified owner records plus one incomplete aggregate because this worktree is
dirty; it does not establish clean-revision execution coverage.

The twelve Alphus v0.0.2 profiles reproduce 39 runtime-type errors, 238 Python
style errors, 52 architecture warnings, 25 complexity warnings, three
module-size warnings, and 40 provisional source-test information records. No
opaque-mapping finding appeared. The live v0.0.2 tag still matches the
dependency and installed package. No newly published gate is ready to enable;
the untagged v0.1.0 branch adds no selectors, while the existing layout and
argparse candidates retain their known consumer-fit and unassessed-result
problems.

Next: continue the route audit from capability ownership and data consumer
risk. Choose the next shared source/evidence handoff before considering file
movement or size thresholds.

### SA-01 / SA-03 / SA-05 / SA-08 — assign project-source capture ownership (2026-12-04 07:45 UTC)

The current-source identity capture previously lived in
`verification_history_evidence.py`, although history, timeline, review handoff,
supplier analysis, and history freshness all depended on it. The operation now
lives in `project_source_identity.py`, where it combines the canonical project
configuration capture, declared-source hashing service, and existing immutable
`CurrentProjectSourceIdentity` record. Consumers import the operation from that
owner. Report schemas and freshness semantics are unchanged.

The architecture regression enforces the owner imports and each consumer edge.
`quality-gates.toml` maps 40 sources across 82 execution edges and 42 test
files. The focused history, timeline, review-handoff, supplier-analysis, and
source-contract suites passed 48 tests. Because the worktree is dirty, Alphus
reports 40 unverified source owners plus one incomplete aggregate; this remains
provisional until clean, revision-matched CI observes the map.

All twelve pinned Alphus v0.0.2 profiles were rerun with Ruff 0.16.1 first on `PATH`: 39
runtime-type errors, 238 Python-style errors, 52 architecture warnings, 25 complexity warnings,
three module-size warnings, and 41 source-test information records. Six profiles are clear. The gate
candidate comparison remains as recorded in the preceding entry; no new selector is ready to enable.
No module was split to satisfy a size limit. Pinned profile receipts are under
`build/alphus-v0.0.2/project-source-identity-route-20261204/`.

Next: continue the dependency-ranked route audit from multi-consumer source and
evidence handoffs, then select the next unresolved user-facing decision route.

### SA-01 / SA-03 / SA-05 / SA-08 — route report paths through owner (2026-12-04 08:06 UTC)

`selected_receipt` in `review_overview_evidence.py` had fourteen internal
consumers outside overview handling. The shared operation now lives in
`report_receipt_access.selected_report_receipt_path`; all internal consumers
import from that owner. `review_overview_evidence.selected_receipt` remains an
alias for compatibility. Selection is still distinct from byte admission:
safe missing paths remain visible, and `read_report_receipt` parses and hashes
the exact bytes separately. No report schema or caller-specific status meaning
changed.

The route is documented in
[report receipt data routing](REPORT_RECEIPT_DATA_ROUTING.md). Architecture
tests enforce all fourteen direct imports and the compatibility alias; path
tests cover safe missing paths and reject source and external paths. The
focused consumer selection passed 102 tests. A broader 123-test run had 20
failures in variant fixture construction before the changed selector ran, so
those behavior consumers remain unverified on this dirty checkout. Configured
Pyright reports zero diagnostics; Ruff check and format pass.

`quality-gates.toml` now maps 41 production owners, 84 source/test edges, and
44 distinct test files. The full twelve-profile Alphus v0.0.2 scan with Ruff
0.16.1 reports 39 runtime-type errors, 238 Python-style errors, 52 architecture
warnings, 25 complexity warnings, three module-size warnings, and 42
provisional source-test information records (41 owner records plus one
aggregate). Six profiles are clear. Raw profiles are under
`build/alphus-v0.0.2/report-receipt-path-route-20261204/`.

Next: audit the remaining cross-capability evidence handoffs by the decision
they support and their absence/staleness semantics; defer any size-based moves.

### SA-01 / SA-03 / SA-05 / SA-08 — generated artifact digest owner (2026-12-04 10:05 UTC)

`review_overview_evidence.checked_artifact_digest` implemented stable generated
file hashing but was imported by verification history, release readiness, and
product-view review. The low-level streaming hash now belongs to
`contracts.digest_regular_file`; `artifact_access.capture_artifact_digest`
applies build-scope policy and returns immutable `ArtifactDigestCapture` with a
portable repository path, digest, and byte count. `evidence.digest` delegates
to the shared stable hash. The overview helper remains as a nullable-digest
compatibility adapter, while internal consumers import the artifact owner.

The shared capture checks that the descriptor stays stable and the path still
names that same file after hashing. Hashing remains streamed for large
artifacts. Verification history, readiness, product review, and overview keep
their own stale, missing, and link-display decisions; the shared access layer
does not grant source freshness or approval.

The behavior and architecture selection passed 46 tests across artifact
admission, stable file hashing, electrical artifact access, verification
history, product BOM review, receipts, and overview. Ruff check, project-aware
Pyright (zero diagnostics), and the new generated-artifact route page's Rumdl
check passed. The source/test map now contains 56 owners, 121 edges, and 58
test files; its 57 source-test information findings are 56 dirty-owner
freshness records plus one incomplete aggregate.

The pinned Alphus v0.0.2 dependency and installed version remain at commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. Its current catalog has 62
selectors. All twelve profiles report 39 runtime-type errors, 238 Python-style
errors, 52 architecture warnings, 25 complexity warnings, three module-size
warnings, and 57 provisional source-test information records; six profiles are
clear and no opaque-mapping finding appeared. The live v0.0.3 and main refs are
unchanged from the prior catalog review, which also found 62 selectors. The
unchanged `feature/test-layout-gate` candidate still does not fit this
behavior-organized test tree. Receipts are
under `build/alphus-v0.0.2/artifact-digest-resniff-20261204T100536Z/`.

Next: rank the remaining cross-capability evidence handoffs by the user
decision they support, how many capabilities depend on them, and the status
they hide. Keep consumer policy at capability boundaries and avoid
line-count-driven movement.

### SA-01 / SA-03 / SA-05 — type overview outcome text through history (2026-12-04 10:22 UTC)

`OverviewItem.status` was a nonempty string while the corresponding
`HistoryEvidence.status` widened it to plain `str`. The same report card also
retains capture-time freshness and current receipt integrity, which are
separate meanings. `OverviewOutcomeText` now names the shared nonempty outcome
contract; overview construction and `HistoryEvidence` use it, and history
copies the status text unchanged. `captured_freshness` and `integrity` remain
their existing typed fields. The output stays a JSON string and schema version
3 does not change.

The focused overview/history/timeline/publication selection passed 36 tests,
including a composite findings label and distinct CURRENT freshness with STALE
integrity. Ruff and project-aware Pyright passed; the verification-history
route document passed Rumdl. `quality-gates.toml` now maps 60 owners, 129
execution edges, and 60 test files. The source-test profile reports 61 info
records: all 60 source owners are unverified on this dirty checkout, plus one
incomplete aggregate.

The twelve pinned Alphus v0.0.2 profiles report 39 runtime-type errors, 238
Python-style errors, 52 architecture warnings, 25 complexity warnings, three
module-size warnings, and 61 source-test information records. Six profiles are
clear; no opaque-mapping finding or newly published selector appeared. The
live v0.0.2 and v0.0.3 tags, main, and `feature/test-layout-gate` refs still
match the preceding check. Receipts are under
`build/alphus-v0.0.2/outcome-text-final-20261204T102503Z/`.

The shared `SavedSnapshot` ownership audit and route decision are recorded
below.

### SA-01 / SA-03 / SA-05 — give the shared loaded snapshot a data owner (2026-12-04 10:45 UTC)

`SavedSnapshot` is assembled by verification-history receipt loading, then
consumed by history comparison, timeline, readiness, freshness, and review
handoff. The record represents the shared typed state after receipt binding;
its owner is now `verification_history_snapshot_models.py`. The evidence loader
retains a compatibility re-export, while internal consumers import the model
from its owner. No report schema, serialized shape, CLI, or MCP surface changed.

The focused history, timeline, review-handoff, source-freshness, and ownership
selection passed 45 tests. Ruff passed; project-aware Pyright reported zero
diagnostics. `quality-gates.toml` maps 61 owners, 131 execution edges, and 62
distinct test files. Its source-test profile has 62 informational records
(61 dirty owner records plus one incomplete aggregate), so clean-revision
coverage remains unproven.

The final twelve-profile Alphus v0.0.2 scan retains 39 runtime-type errors,
238 Python-style errors, 52 architecture warnings, 25 complexity warnings,
three module-size warnings, and six clear profiles. The published v0.0.3 and
current main refs still match the previous 62-selector catalog comparison.
The unreleased test-layout candidate reports 1,390 path-layout errors on the
current tree and remains disabled. No size-driven split was made. Receipts are
under `build/alphus-v0.0.2/snapshot-owner-final-resniff-20261204T104532Z/`.

Next: rank the remaining cross-capability evidence handoffs by the user
decision they support, how many capabilities depend on them, and the status
they hide. Keep consumer policy at capability boundaries.

### SA-01 / SA-03 / SA-05 / SA-08 — route verification-manifest read states (2026-12-04 11:31 UTC)

The overview and history previously shared a nullable manifest capture that
returned `None` for absence and raised for every other problem.
`verification_receipts.inspect_verification_output_manifest` now returns one
`VerificationOutputManifestRead` with a checked `LOADED`, `MISSING`, `INVALID`,
or `UNAVAILABLE` status. It keeps the exact bytes, parsed schema-1/schema-2
manifest, selected path, and digest together. The old nullable reader remains a
compatibility adapter.

Consumer policy stays local: an absent manifest at overview time is `UNKNOWN`;
invalid bytes or a mismatched report are `STALE`; read failure is
`UNAVAILABLE`. In history, a previously captured manifest that disappears
remains `STALE`, invalid data is `STALE`, and inability to read is
`UNAVAILABLE`. This makes missing, stale, and inaccessible evidence distinct
without changing saved report schemas or CLI/MCP operations. The route and
consumer ranking are documented in
[verification manifest routing](VERIFICATION_MANIFEST_DATA_ROUTING.md).

The focused receipt, overview, history-state, and architecture selection passed
15 tests. Ruff, project-aware Pyright, the new route's Rumdl check, and
`git diff --check` passed. The final pinned Alphus scan reproduces 39
runtime-type errors, 238 Python-style errors, 52 architecture warnings, 25
complexity warnings, three module-size warnings, and 62 provisional source-test
records; six profiles are clear. No new published
gate is ready.

The prior exact-head test-layout trial remains at 1,390 findings; this change
added no test paths, and the candidate remains disabled. Full history tests
requiring `KICAD_TEMPLATE_ROOT`, full CI, and native KiCad were not run. Receipts
are under
`build/alphus-v0.0.2/verification-manifest-route-final-20261204T112624Z/`.

**Next:** inventory the broad `SourceState` capture route, especially where
source-read failure currently reaches release and verification decisions as an
empty state. Identify report and compatibility boundaries before changing its
schema or serialized meaning. Do not split files by size.

### SA-01 / SA-03 / SA-05 / SA-08 — preserve typed repository source capture outcomes (2026-12-04)

`evidence.capture_source_state` now returns a `SourceStateCaptureResult` with
`CAPTURED`, `INVALID`, or `UNAVAILABLE`; a captured state may still be dirty.
The prior `source_state` behavior remains as a compatibility adapter while
consumers migrate. A shared require function preserves each caller's failure
context without turning a failed read into source drift.

Release preparation and scope rechecks, release readiness, CLI/MCP exports,
and electrical analysis now consume the typed capture. An unavailable
post-export recheck retains a failing export report with an explicit
source-verification issue. Electrical analysis cannot pass without source
identity. Existing `SourceState` report fields and schemas remain unchanged.
The route, consumer order, compatibility boundary, and remaining call sites
are in [repository source capture routing](SOURCE_STATE_CAPTURE_DATA_ROUTING.md).

The focused capture, release, preparation-parity, report, and registration
selection passed 40 tests and 21 subtests using the clean public `KiCAD-Test`
checkout at `ed89536f0dbbcb013145af2994fef41b2250143e`. Scoped Ruff check and
format passed; project-aware Pyright with the CI `--pythonpath` reported zero
diagnostics; Rumdl on the new route and `git diff --check` passed. The first
fixture attempt lacked `KICAD_TEMPLATE_ROOT` and failed during setup; the
successful run used the separate public checkout. Full CI, native validation,
and the full repository test suite remain unrun.

**Next:** route native validation/evidence, then handle hosted candidate CI.
Keep the legacy adapter until no source-sensitive service depends on it. No
module split is needed.

### SA-01 / SA-03 / SA-05 / SA-08 — static pipeline source capture (2026-12-04 12:50 UTC)

`repository_static_pipeline` now uses `capture_source_state()` at the start and
end of the run and retains both observations with a typed
`SourceStateCaptureComparison`. A stable comparison means the capture succeeded
and the repository identity did not change; the worktree may still be dirty.
Changed, invalid, and unavailable results fail the static pipeline. The report
adds an optional comparison field, preserving old report reads and the existing
`SourceState` field. The pipeline journal records the comparison as a named
phase. See [repository source capture routing](SOURCE_STATE_CAPTURE_DATA_ROUTING.md).

The focused source-capture, static-pipeline architecture, CI-driver, and release
evidence selection passed 64 tests and 35 subtests with the public template
checkout configured. Scoped Ruff and format checks and project-aware Pyright
passed. The source-route doc and new milestone sections have no Rumdl findings;
the full architecture-doc scan still reports findings elsewhere in the large
plan, backlog, and map. `git diff --check` passed. No module was split. Full CI
and exact native KiCad were not run.

**Next:** trace native validation and retained native evidence across their
report and failure boundaries, preserving the distinction between captured
local-unbound source and a failed capture. Then migrate hosted candidate CI
while keeping commit mismatch distinct from unavailable source. Retain the
compatibility adapter until those consumers and their compatibility imports
are accounted for.

### SA-01 / SA-03 / SA-05 / SA-08 — native validation source capture (2026-12-04 13:28 UTC)

Native validation now records a typed before/after repository capture and
requires `STABLE` for PASS. `LOCAL_UNBOUND` is reserved for a successful
capture without a commit; invalid and unavailable initial captures use explicit
sentinels and leave the source identity absent. Retained native-evidence
verification likewise distinguishes an unavailable final capture from
observed source change. The optional summary comparison preserves historical
report reads, and the CLI/MCP parity record documents the added check. The
source-capture route has one remaining consumer: hosted candidate CI.

Alphus exposed a small complexity increase where these source policies were
added to two established functions. Named helpers in the same capability
modules keep their responsibilities explicit and restore the prior complexity
diagnostics. No module was split or moved for size.

The focused native validation/evidence selection passed 23 tests and 21 subtests. Ruff check/format
and project-aware Pyright passed. The final pinned twelve-profile scan reports 39 runtime-type
errors, 238 Python-style errors, 52 architecture warnings, 25 complexity warnings, three module-size
warnings, and 65 provisional source-test records for 64 owners; six profiles are clear. The
source/test map now covers 136 edges across 65 test files. The published v0.0.2, v0.0.3, and
current-main catalogs remain at 62 selectors. The unpublished test-layout trial remains unsuitable
at 1,391 findings. Full CI and exact native KiCad were not run.

See [repository source capture routing](SOURCE_STATE_CAPTURE_DATA_ROUTING.md)
and [Alphus quality gates](ALPHUS_QUALITY_GATES.md).

**Next:** route hosted candidate CI through typed source capture while keeping
dispatch commit mismatch distinct from an unavailable or invalid capture.

### SA-01 / SA-03 / SA-05 / SA-08 — hosted candidate source capture (2026-12-04)

The focused `candidate_lane` operation now lives in `ci_hosted_candidate.py`;
`ci_hosted.py` directly re-exports it and a composition-role gate forbids
reintroducing its implementation in the shared orchestrator. Hosted candidate
CI captures typed source before and after preparation,
packaging, verification, and the tracked-source check. It logs capture phase
and status; `GITHUB_SHA` mismatch is `CHECKOUT_COMMIT_MISMATCH`, separate from
invalid or unavailable capture. Stable successful capture is required before
the candidate restore event. An unset `GITHUB_SHA` remains a logged local-run
skip. The contract and regression boundary are documented in
[repository source capture routing](SOURCE_STATE_CAPTURE_DATA_ROUTING.md).

At that checkpoint, the remaining `source_state()` calls were in test helpers
and the explicit compatibility regression; production callers had migrated.
The helper migration and direct-import boundary review are recorded below.

### SA-01 / SA-05 / SA-08 — fail-closed source-capture test expectations (2026-12-04 14:46 UTC)

The remaining test helpers and assertions now use
`tests.support.captured_source_state()`, which requires a typed successful
capture. Only the explicit compatibility regression calls the legacy adapter.
An architecture test guards this rule, and another requires the source-test
map to connect `evidence.py` and `source_state_models.py` to the capture suite.
The export-verification mutation test now patches `capture_source_state()`
with a typed result rather than targeting the removed `exports.source_state`
name. The direct module import remains available until Python compatibility
policy covers module-level imports.

The source-capture and focused export/CLI/MCP selection passed 20 tests; the
release/electrical restore and parity selection passed 17 tests and 26
subtests. Ruff check/format and whitespace validation passed. The source-test
map declares 67 owners, 144 edges, and 69 test files. Alphus
source-test-coverage completed with 68 informational records, but all 67 owner
records are unverified on this dirty checkout; clean-revision coverage remains
unproven. The receipt is under
`build/alphus-v0.0.2/source-state-test-support-resniff-20261204/`.

### SA-01 / SA-05 / SA-08 — retain project-test timeout evidence (2026-12-04 15:18 UTC)

The `project_tests._run_suite()` owner previously represented both
`TimeoutExpired` and `OSError` with code 127 and dropped partial output. A
timeout now produces code 124, preserves partial stdout/stderr as decoded
text, and retains the timeout detail. Startup failure remains code 127. The
base `CommandEvidence` schema and other capability policies are unchanged.
`quality-gates.toml` now connects `project_tests.py` to its `test_islands.py`
owner suite.

The full focused island suite passed 15 tests and three subtests. Ruff and
format checks passed, and both changed Python files compiled. The complete
twelve-profile v0.0.2 re-sniff reports 39 runtime-type errors, 234 Python-style
errors, 52 architecture warnings, 25 complexity warnings, three module-size
warnings, and 69 source-test informational records for 68 owners. The map now
has 145 edges across 70 test files; all owners remain unverified because the
checkout is dirty. The other six profiles are clear. The profile receipts are
under `build/alphus-v0.0.2/architecture-goal-user-resniff-20261204T1500Z/`.

The exact v0.0.2 pin matches its published tag, and installed metadata reports
0.0.2. The live tags show v0.0.3 as the latest published version; v0.0.3 and
current main expose the same 62 selectors as v0.0.2. A separate `test-layout`
candidate remains a poor fit for behavior-organized tests. An unpublished
`argparse-precedence` candidate returned only unassessed records for all 59
scoped CLI files. A minimal
control confirms it reports a known overwrite for a literal parser but marks
the same runtime behavior unassessed when `description=__doc__` is present.
Neither candidate is enabled.

No module split or tool-surface change was made. Full repository CI and exact
native KiCad were not run. **Next:** continue the dependency-ranked route audit
through capability handoffs whose failure meanings remain unclear, preserving
the direct-import boundary for `source_state()` until compatibility policy is
decided.

### SA-01 / SA-05 — preserve measured-source freshness (2026-12-04 17:54 UTC)

`measured_channel_evidence.inspect_measured_source_freshness` is the shared
capture owner for physical-voltage, thermal, and measured-comparison reviews.
Its `MeasuredSourceFreshnessRecord` binds `CURRENT`, `CHANGED`, `MISSING`, or
`UNAVAILABLE` to the project path, expected digest, reason, and observed digest
when readable. Review receipts use schema version 2 and validate the retained
`source_current` compatibility projection; schema version 1 remains readable
without reconstructed details. Comparison identities and acceptance rows retain
the same typed observation.

The route docs and `tool-surfaces.json` describe the new handoff. The source/test
map now includes the shared model, report models, and HTML owners. Focused
physical-voltage, thermal-review, measured-comparison, acceptance, and typed
freshness selection passed 32 tests with the separate public KiCad-Test checkout
configured. Ruff passed on the changed production and test files; targeted
Pyright reported zero diagnostics. Full CI and exact native KiCad were not run.
The architecture change does not split modules by line count.

### SA-01 / SA-03 / SA-08 — preserve BOM status (2026-12-04 20:07 UTC)

The saved-parts BOM route copied `PurchasingReport.status` into
`BomComparisonReport.before_status` and `after_status`, widening the closed
producer contract to plain `str`. `purchasing_models.PurchasingReportStatus`
is now the named `TypeAlias` used by `PurchasingReport` and directly reused by
both comparison fields. A serialized-boundary regression rejects `PARTIAL` in
either field. The report JSON keys, schema version, allowed values, CLI/MCP
operation, and authority boundary are unchanged.

The route now names both model owners in `quality-gates.toml`, with focused
purchasing, comparison, publication, and model-ownership tests. The map has 90
owners, 195 edges, and 82 test files. The capability map and
[BOM comparison route](BOM_COMPARISON_DATA_ROUTING.md) document the shared
status owner. No `tool-surfaces.json` change or module split was needed.

The focused selection passed 34 tests and 69 subtests against the public
`KiCAD-Test` checkout at `ed89536f0dbbcb013145af2994fef41b2250143e`. Ruff
check/format passed; project-aware Pyright reported zero diagnostics; Rumdl
passed on the route and gate pages; scoped `git diff --check` passed. The
final pinned Alphus run completed all twelve profiles over a stable 3,181-file
inventory: 39 runtime-type errors, 234 Python-style errors, 52 architecture
warnings, 24 complexity warnings, three module-size warnings, and 91
source-test information records. All 90 source owners remain unverified on the
dirty checkout. The semantic Python-style finding set is unchanged with three
line shifts, and the same 52 source-family names remain. Six profiles are
clear. Full CI and exact native KiCad
were not run. Receipts are under
`build/alphus-v0.0.2/bom-status-final-resniff-20261204T200653Z/`.

**Next:** continue the dependency-ranked audit for cross-capability receipt
statuses that are widened or collapsed at serialized boundaries. Rank by the
decision and dependent consumers; keep source/test evidence informational
until it can be checked on a clean, revision-matched checkout.

### SA-01 / SA-03 / SA-08 — assembly model-coverage status (2026-12-04 20:32 UTC)

`AssemblyReviewReport.model_status` now carries the selected 3D inventory's
`READY`/`REVIEW`/`FAIL` status through a named owner type. `NOT_RECORDED` is
the sole assembly-side absence value when the selected receipt has no model
inventory. Unknown serialized values fail validation. The saved-report key,
schema version, producer values, and CLI/MCP operation are unchanged.

The assembly-review and source/test-coverage suites passed 15 tests, including round-tripping
`NOT_RECORDED` and rejecting an unknown serialized status. Ruff and project-aware Pyright passed.
Alphus v0.0.2 completed all twelve profile plans and runs: 39 runtime-type errors, 234 Python-style
errors, 52 architecture warnings, 24 complexity warnings, three provisional initializer warnings,
and 92 source-test information records for 91 owners. Six profiles are clear; all owners are
unverified on this dirty checkout. The semantic finding sets match the previous scan except for the
expected added source/test owner. Current tag refs and the 62-selector catalog reveal no new gate to
enable. Full CI and exact native KiCad were not run. No size-driven split was made.

### SA-01 / SA-03 / SA-05 / SA-08 — carry status in shared renderer (2026-12-04 22:15 UTC)

The readiness renderer now accepts the source-owned `ReleaseStatus` and the
history renderer's `HistoryReleaseStatus` as an explicit union. Readiness passes
the enum directly instead of converting it to plain text. The existing
`NOT_SELECTED` and `MISSING` history states remain distinct from candidate and
approved manifest status. No report schema or rendered wording changed.

The focused release-approval and verification-history architecture selection
passed four tests with the public template checkout configured. Ruff passed;
project-aware Pyright reported zero diagnostics. The Alphus resniff completed
all twelve profiles, and the source/test owner was added to the configured map.
The map remains informational on the dirty checkout, with zero relationships
checked. The gate catalog remains unchanged. Full CI and exact native KiCad
were not run.

**Next:** audit another shared handoff for a widened consumer-owned status while
keeping extensible producer observations open.

### SA-01 / SA-03 / SA-05 — retain artifact labels in history (2026-12-04)

Verification history now represents artifact kind as a named non-empty open
label. The current release manifest enum values and arbitrary future producer
labels remain unchanged through saved-history JSON; empty values are rejected.
This keeps the historical projection forward-readable without making the
consumer infer a newer producer's policy.

The focused architecture selection verifies every current artifact kind and a
future kind round trip. The model and evidence owner map directly to the suite.
No saved key, current value, CLI/MCP operation, or module boundary changed.

The focused verification-history selection passed 19 tests; Ruff and
project-aware Pyright passed. All twelve pinned Alphus profiles were replanned
and run. Counts and non-architecture finding identities match the previous
scan. The 62-selector catalog is unchanged. Architecture family names remain
stable; after normalizing the shared parse-budget counter, only the
verification-history family message changes to record the model's growth from
234 to 235 lines. The parse-budget counter moved by 107 bytes. Source/test
coverage has 100 owners, 214 edges, and 89 test files; zero relationships were
checked on this dirty checkout. No gate was enabled. Full CI and native KiCad
were not run. Receipts are under
build/alphus-v0.0.2/history-artifact-kind-final-resniff-20261204T2253Z/.

**Next:** continue the decision-ranked receipt audit, prioritizing evidence
handoffs whose producer vocabulary and consumer disposition are currently
conflated.

## SA-01 / SA-03 / SA-05 — bind snapshot commits only when typed (2026-12-04 23:37 UTC)

The verification-history producer supplies `checked_commit` as an open
non-empty observation, including capture sentinels. History now retains that
exact value and parses a separate `GitCommit` only for release/readiness
comparisons. Sentinel values no longer create false release mismatches or
stale readiness states: release binding is `UNKNOWN`, and readiness integrity
is `UNAVAILABLE` when no independent fault is present. A real commit mismatch
or separate receipt fault remains explicit.

The focused history selection passed 22 tests. Ruff check/format and
project-aware Pyright passed. Alphus v0.0.2 completed all twelve profile plans
and runs; counts and non-architecture finding identities match the previous
valid scan after normalizing line numbers. Architecture retains all 53 family
names and its warning count. The 62-selector catalog is unchanged. Source/test
routing now maps the new regression to four owners; 100 owners, 218 edges, and 90 unique test files
remain unverified on this dirty checkout. Full CI and exact native KiCad were not run. The
implementation follows the selected receipt boundary without splitting a
module.

**Next:** rank the remaining shared status routes by downstream decision and
producer ownership. Keep raw producer observations open and close only the
consumer-owned policy result.

## SA-01 / SA-03 / SA-05 — keep legacy readiness checks out of issue deltas (2026-12-04)

Readiness receipt integrity and readiness-check availability are separate.
Schema-1 receipts may be rechecked against the selected source, page, and
declared inputs while lacking later evidence-reference or report-digest
outcomes. Those fields remain `None`; they are not converted to false. History
now requires current integrity and all four captured outcomes to be true
before it derives issue-code deltas. Legacy receipts remain readable and
current when their present bindings match, but their issue-code delta stays
unavailable when checks were not recorded.

The model guard, schema-1 history regression, and source/test mapping cover
this distinction. No saved schema or CLI/MCP surface changed. The focused
verification-history and readiness selection passed 26 tests. Ruff,
project-aware Pyright, Rumdl on the changed route/release docs, and
`git diff --check` passed. All twelve Alphus v0.0.2 profiles were planned and
run: 39 runtime-type errors, 234 Python-style errors, 53 architecture warnings,
24 complexity warnings, three module-size advisories, and 103 source/test
information records; six profiles were clear. Finding identities outside
architecture are unchanged after line normalization, and architecture retains
the same 53 family names. Full CI and native
KiCad were not run. The scan receipts are under
`build/alphus-v0.0.2/legacy-readiness-comparability-resniff-20261205T000648Z/`.
No size-driven split was made.

**Next:** rank another saved-evidence comparison by decision impact and verify
whether the consumer's derived deltas require completeness beyond receipt
freshness.

## SA-01 / SA-03 / SA-08 — make release artifact comparison availability explicit (2026-12-04)

The release artifact comparison previously synthesized `ADDED` rows when only
one side had a selected manifest. It now requires two readable manifests,
records `artifact_comparison_available` in verification-history schema 4, and
validates the delta rows against both retained artifact inventories. Missing
and unselected manifests remain distinct from empty inventories; manifest
commit relation and artifact byte integrity stay independently reported.
Schemas 1–3 remain readable.

Regressions cover unselected and missing baseline manifests, a readable pair, schema-3
compatibility, and CLI/MCP parity. The focused history/readiness selection passed 42 tests against
public KiCad-Test commit `ed89536f0dbbcb013145af2994fef41b2250143e`. Ruff, project-aware Pyright,
verification-history Rumdl, TOML/JSON parsing, and `git diff --check` passed. Alphus v0.0.2 planned
and ran all twelve profiles: 39 runtime-type errors, 234 Python-style errors, 53 architecture
warnings, 24 complexity warnings, three module-size advisories, and 107 source/test information
records; six profiles were clear. Its 62-rule catalog is unchanged. Source/test coverage checked
zero relationships and marked 102 owners unverified on this dirty checkout. Full CI and native KiCad
were not run. No size-driven module split was made.

Rumdl passes on the verification-history docs. The full architecture map still
has 65 MD060 table-alignment findings across its two wide tables; it was not
reformatted as part of this route. Receipts are under
`build/alphus-v0.0.2/artifact-comparability-route-resniff-20261205T003701Z/`.

**Next:** rank remaining saved-evidence comparisons by the decision they feed
and confirm each producer's retained scope before deriving change rows.

### SA-08 — retain the v0.0.2 gate baseline after the history route (2026-12-05 00:49 UTC)

The live Alphus v0.0.2 tag and installed development dependency still resolve
to commit `3435f81aff7abac7716a5780d26319e8f314d61d`. All twelve configured
plans and runs completed. The 62-rule catalog and normalized findings match
the preceding scan; no new gate is ready to enable. Candidate ownership,
presentation, and artifact-flow rules remain opt-in until a concrete source
route provides exact configuration names.

Counts remain 39 runtime-type errors, 234 Python-style errors, 53 architecture
warnings, 24 complexity warnings, three module-size advisories, and 107
source/test information records. The map has 105 owners, 235 edges, and 92
test files; 106 owners are unverified and zero relationships were checked on
the modified checkout. Full CI and native KiCad were not
run.

Receipts are under
`build/alphus-v0.0.2/user-requested-architecture-resniff-20261205T004926Z/`.

## SA-01 / SA-03 / SA-08 — preserve unavailable release approval comparisons (2026-12-05 02:03 UTC)

Verification-history schema 5 now guards authored release-status and
named-approval deltas with the same two-readable-manifest requirement as
artifact deltas. It preserves raw before/after values, stores unavailable typed
deltas as `None`, and marks `comparison_available` false; JSON omits null delta
members. The legacy renderer infers schema-3/4 availability without changing
saved records. This keeps source relation, artifact integrity, and approval
comparison availability as separate observations.

The focused route suite passed 32 tests on the clean public KiCad-Test checkout
`ed89536f0dbbcb013145af2994fef41b2250143e`. Ruff check and format, Pyright for
the changed production modules, configuration parsing, and targeted
`git diff --check` passed. The 12-profile Alphus v0.0.2 scan and an isolated
v0.0.3 compatibility scan both retained the existing 39/234/53/24/3 findings
profile counts; source/test coverage remains unverified on the modified
checkout. Full CI and native KiCad were not run.

Receipts are under
`build/alphus-v0.0.2/verification-history-approval-comparability-resniff-20261205T0146Z/`
and
`build/alphus-v0.0.3/verification-history-route-release-resniff-20261205T0201Z/`.

## SA-01 / SA-03 / SA-04 / SA-08 — label sparse offer records (2026-12-05 02:32 UTC)

Supplier-analysis schema 3 no longer treats a one-sided row in manually
captured offer snapshots as an actual addition or removal. It records
`NOT_RECORDED_BEFORE` or `NOT_RECORDED_AFTER`; `CHANGED` and `UNCHANGED` are
reserved for offers recorded on both sides. The model rejects inconsistent
schema-3 labels and retains schema-1/2 report compatibility. This keeps the
producer observation separate from a completeness claim that the input format
does not make.

The focused supplier-analysis, supplier-timeline, and publication-architecture
selection passed 16 tests. Ruff, project-aware Pyright, supplier-guide Rumdl,
and `git diff --check` passed. The pinned Alphus v0.0.2 scan found no new
finding identity or selector; input-contracts remains clear. The dirty
worktree's source/test coverage remains informational. See
[supplier analysis data routing](SUPPLIER_ANALYSIS_DATA_ROUTING.md) and the
dated architecture backlog entry. No size-driven split was made.

The twelve-profile receipt is under
`build/alphus-v0.0.2/supplier-offer-observation-final-resniff-20261205T0232Z/`.

## SA-01 / SA-03 / SA-04 / SA-08 — preserve quantity scope in BOM comparison (2026-12-05 03:04 UTC)

A saved `PurchasingPlan` can contain unresolved fitted references without
corresponding purchasing lines. The previous comparison treated those missing
lines as quantity additions or removals. The route now keeps per-reference
changes available while gating grouped quantity deltas on complete fitted
reference-to-line coverage on both sides. It checks line identities and
quantity arithmetic, records `AVAILABLE` or `INCOMPLETE_PLAN` in comparison
schema 2, and keeps schema-1 report reading compatible. Unrelated
`NEEDS_PARTS` findings do not make a fully covered quantity projection
unavailable.

The CLI and MCP still share `bom_compare.compare_bom`; the tool-surface map and
Alphus source/test route both describe the same typed output. The focused BOM
comparison/publication/architecture selection passed 12 tests after the final
test-fixture refinement. A broader BOM and surface run passed 45 tests before
that fixture-only refinement. Ruff, project-aware Pyright (0 diagnostics),
route-page Rumdl, configuration parsing, and scoped diff checks passed.
Alphus v0.0.2 completed all twelve profiles on a stable 3,185-file Python
inventory: 39 runtime-type errors, 234 Python-style errors, 53 architecture
warnings, 24 complexity warnings, three module-size warnings, and 108
informational source/test records. The 62-rule
catalog is unchanged. No module was split for size; full CI and native KiCad
were not run.

The final receipt is under
`build/alphus-v0.0.2/bom-comparison-quantity-coverage-final-resniff-20261205T0304Z/`.

**Next:** audit the native board-variant comparison's per-side population
completeness and confirm which reference and quantity deltas remain valid when
selected native evidence is partial or unresolved.

## SA-01 / SA-03 / SA-04 / SA-08 — type board-variant quantity coverage (2026-12-05 03:40 UTC)

Native population capture must be complete and source-bound on both sides;
partial, blocked, stale, or missing selected evidence rejects comparison
publication. When capture is complete but some fitted references lack
schematic identity, reference states remain available and grouped rows count
only the explicitly identified references. Schema-2 `quantity_scope` records
`ALL_FITTED_REFERENCES` or `IDENTIFIED_REFERENCES_ONLY`; schema-1 reports
remain readable with coverage unrecorded. Model validation checks that row
counts match their explicit references, rejects duplicate per-side references,
and bars unresolved references from grouped rows. The HTML and tool-surface
contract carry the same distinction.

The focused board-variant, cross-probe, and surface selections passed 39
tests. Ruff check/format and project-aware Pyright passed; Rumdl passed on the
route page. Three source/test owners were added to the map, but the dirty
checkout leaves their coverage unverified. No size-driven split was made;
full CI and exact native KiCad were not run.

See [`BOARD_VARIANT_COMPARISON_DATA_ROUTING.md`](BOARD_VARIANT_COMPARISON_DATA_ROUTING.md)
and the dated record in [`ARCHITECTURE_BACKLOG.md`](ARCHITECTURE_BACKLOG.md).
The re-sniff receipt is under
`build/alphus-v0.0.2/board-variant-quantity-scope-final-resniff-20261205T0340Z/`.

**Next:** continue the decision-ranked saved-comparison audit at the next
remaining route where optional or incomplete evidence could be mistaken for a
complete baseline. The parts-picker publication route has already been staged
through its shared publisher and is recorded as complete below.

## SA-01 / SA-03 / SA-08 — correct the parts-picker queue pointer (2026-12-05 04:09 UTC)

The prior next pointer was stale: `part_picker_publication.py` already stages
and validates the shared CLI, MCP, and local-assistant receipt, including
captured-input freshness, staged report projections, and artifact inventory.
The focused current selection across picker behavior, publication, CLI, MCP,
assistant, safety, capability architecture, and parity passed 161 tests with
the public KiCad template checkout. This route is complete; no line-count
split was made. Full CI and exact native KiCad were not run.

**Next:** continue the dependency-ranked saved-comparison audit. Select the
next consumer route by its decision, source/evidence identity, freshness
boundary, failure states, and output authority; defer module movement until
that route establishes a cohesive owner.

## SA-01 / SA-03 / SA-04 / SA-08 — legacy product-revision comparison (2026-12-05 05:14 UTC)

The product-revision route now compares saved instance fields symmetrically
when either receipt lacks its historical parts catalog. It suppresses
catalog-derived part IDs and revisions on both sides, retains path/item/
quantity/population changes, and leaves the canonical BOM unavailable. Typed
model validation enforces paired catalog path/digest fields and consistent
`COMPARED`/`REVIEW` projection states without changing schema version.

The focused product-revision/product-variant behavior and architecture suite
passed 20 tests. Ruff check/format, project-aware Pyright (0 diagnostics),
Rumdl, and scoped diff checks passed. No module movement was made. This closes
the next optional-evidence comparison in the saved-comparison audit.

## SA-01 / SA-03 / SA-04 / SA-08 — measured acceptance evidence binding (2026-12-05 05:36 UTC)

`MeasuredAcceptanceComparison` now validates the selected requirement's state,
digest, and parsed model; requires scope and conditions to stay explicitly
unassessed when that model is unavailable; and checks the aggregate status
against each saved run. Each capture is bound to its selected comparison side
by project, channel, source identity, sample count, freshness, and retained
artifact digest. Schema-v1 receipts remain readable, while schema-v2 checks
the typed freshness and capture/requirement artifact hashes. Exact-sample
acceptance remains independent of optional interpolated display data.

The focused measured acceptance, comparison, publication architecture, series, and physical-voltage
selection passed 23 tests. Ruff, project-aware Pyright, route-page Rumdl, and scoped diff validation
passed. No size-driven split was made. Full CI and exact native KiCad were not run. See
[`MEASURED_COMPARISON_DATA_ROUTING.md`](MEASURED_COMPARISON_DATA_ROUTING.md) and the dated entry in
[`ARCHITECTURE_BACKLOG.md`](ARCHITECTURE_BACKLOG.md).

**Next:** audit the verification-history comparison's availability states for
saved evidence and release decisions. Confirm that missing, stale, and
incomparable inputs remain distinct from authored approval and computed
readiness before choosing another route or changing module ownership.

## SA-01 / SA-03 / SA-04 / SA-08 — align readiness deltas across history views (2026-12-05 05:53 UTC)

The verification-history model now names the readiness comparison key and
schema-v5 validation rejects a summary `change` that disagrees with retained
before/after states. Pairwise history and timeline use the same seven-field
key, and both use the shared gate for issue-code comparison: receipt integrity
must be current and all four evidence checks must be recorded as successful.
Older schema-1 through schema-4 history receipts remain readable without this
new validation. Timeline schema 2 validates the same contract and schema 1
remains readable. Manifest-authored approval and computed readiness remain
separate comparison domains. The source/test map and CLI/MCP surface map now
record the changed owners and versioned output boundary.

The focused history, timeline, release-approval, comparability, and publication
architecture selection passed 37 tests. Ruff check/format and project-aware
Pyright passed. After adding two source/test map owners, all non-coverage
Alphus identities and counts stayed stable; source/test information rose from
111 to 113 with two unverified modified-source records. No size-driven
split was made. Full CI and exact native KiCad were not run.

See [`VERIFICATION_HISTORY_DATA_ROUTING.md`](VERIFICATION_HISTORY_DATA_ROUTING.md)
and the dated entry in [`ARCHITECTURE_BACKLOG.md`](ARCHITECTURE_BACKLOG.md).

**Next:** inspect the release-readiness view's typed result and publication
contract, keeping manifest-authored status and named approval distinct from
computed checks and receipt integrity.

## SA-01 / SA-03 — bind readiness receipts to manifest release identity (2026-12-05 06:27 UTC)

The saved readiness report now uses schema 4 and retains
`manifest_release_id`. The model requires that field for schema 4 and rejects
reports where it differs from `readiness.release_id`. Capture writes the
identity from the parsed manifest, and verification history checks it against
the selected manifest while continuing to compare authored status and
approval. Schemas 1 through 3 remain readable; schema-3 receipts need not
invent the newly retained identity.

The focused readiness, release-approval, history, timeline, and surface
selection passed 81 tests. Ruff check/format passed on six touched Python
files; project-aware Pyright passed with the checkout interpreter; the two
release-routing pages passed Rumdl. The architecture map's existing table
format findings were not reformatted. No module split was made. Full CI and
exact native KiCad were not run.

See [release readiness](RELEASE_READINESS_VIEW.md),
[release approval routing](RELEASE_APPROVAL_DATA_ROUTING.md), and the dated
entry in [ARCHITECTURE_BACKLOG.md](ARCHITECTURE_BACKLOG.md).

**Next:** select the next source-bound report route from the architecture
backlog after checking capability ownership and CLI/MCP parity; avoid adding a
new schema unless an observable identity or evidence mismatch requires it.

## SA-05 / SA-08 — join public Alphus gates to consumer policy (2026-12-05 08:04 UTC)

The tool now has a typed `quality_gate_catalog` owner and a focused
`kicad-team quality-gates` administrative CLI. The service joins the pinned
public Alphus `rules` catalog to profile/step ownership in `quality-gates.toml`
and the consumer CI enforcement assignments in `quality-gate-consumer.toml`.
It hashes both configurations, `scripts/ci.py`, and the exact public catalog
bytes into the JSON receipt. Filters cover selector, public applicability,
advisory domains, plugin, policy section/category, profile, rollout, and CI
enforcement. The CLI-only administration exception is recorded in
`kicad_tooling/tool-surfaces.json`.

The join keeps each field at its source: selector and policy section come from
the public catalog; rollout comes from the configured rule step; CI enforcement
comes from consumer policy. Alphus morphology is explicitly unavailable in the
public response, and advisory domain tags are not promoted to library or
category claims. Catalog membership does not activate a gate.

The exact v0.0.3 pin remains installed. The fresh catalog matches the previous
62 selectors with no additions or removals: 12 are configured, 50 are not, and
none was newly enabled. Twelve plans and runs completed under Python 3.11.18
and Ruff 0.16.1. Counts are 39 runtime-type errors, 234 Python-style errors,
53 architecture warnings, 24 complexity warnings, three module-size warnings,
and 116 source-test information records. The latter comprise 115 unverified
owners, zero verified relationships, and one incomplete aggregate because the
checkout is dirty. Three source/test owner routes were added for the catalog
service, models, and CLI.

The focused catalog, surface-model, surface-reference, and capability suites
passed 43 tests; the complete CLI/MCP surface suite passed 34 tests. Ruff and
project-aware Pyright passed. Full CI and native KiCad were not run. No module
split was made. The receipt is under
`build/alphus-v0.0.3/architecture-catalog-resniff-20261205T080455Z/`.

**Next:** continue SA-01 route selection from the capability map by user
decision, source identity/freshness, unavailable evidence states, and
CLI/MCP parity. Keep the gate catalog in sync when Alphus's public contract or
consumer CI policy changes.

## SA-01 / SA-03 / SA-05 / SA-08 — freeze measured-series artifact map (2026-12-05 12:30 UTC)

`MeasuredSeriesReport.artifacts_sha256` now uses the shared
`SerializedPathDigestInventory`. The model copies and freezes the supplied
path-to-digest map on construction; the serialized report retains its existing
path-keyed JSON object. The source capture digest and freshness result remain
separate facts. No report schema, status, artifact names, or publication policy
changed. The route is documented in
[`MEASURED_SERIES_DATA_ROUTING.md`](MEASURED_SERIES_DATA_ROUTING.md).

The focused measured-series behavior and publication-architecture selection
passed 16 tests. Ruff check/format passed, project-aware Pyright reported zero
diagnostics, and the route document passed Rumdl. The source/test map now
includes both the measured-series service and model, each linked to behavior
and publication-architecture tests. No module split was made. Full CI and
exact native KiCad were not run.

The 12:30 v0.0.3 re-sniff completed all twelve profile plans and runs with
Python 3.11.18 and Ruff 0.16.1. Counts remain 39 runtime-type errors, 234
Python-style errors, 53 architecture warnings, 24 complexity warnings, and
three initializer advisories. Source-test coverage reports 131 informational
records: 130 unverified and one incomplete aggregate, with zero checked or
missing on the dirty checkout. All non-coverage finding identities and
severities match 12:11; architecture parser context grew by 321 bytes. The
public and joined consumer catalogs retain 62 selectors, 12 configured and 50
unconfigured. No gate is newly ready to enable. The receipt is under
`build/alphus-v0.0.3/measured-series-map-resniff-20261205T1225Z/`.

No new Alphus complaint candidate was confirmed. APL-KT-034 remains
provisional in the separate feedback ledger; no issue, pull request, or
maintainer message was sent.

**Next:** trace the electrical-chart and AC-comparison artifact and input digest
maps through their report owners, source evidence, publication checks, and
surface consumers before deciding which shared map contract belongs there.

## SA-01 / SA-03 / SA-05 / SA-08 — freeze electrical chart and AC digest maps (2026-12-05 12:53 UTC)

Electrical chart output hashes, AC comparison output hashes, and each AC run's
source-input hashes now use the shared frozen path-to-digest inventory. Model
construction copies caller maps; the AC comparison service explicitly freezes
the replacement map passed through model_copy. Existing path-keyed JSON and
receipt schema remain unchanged. Chart requirement identity and policy modes
remain separate from artifact hashes. The route is documented in
[ELECTRICAL_ANALYSIS_DATA_ROUTING.md](ELECTRICAL_ANALYSIS_DATA_ROUTING.md) and
the capability map.

The focused chart, source-context, AC comparison, and model-architecture
selection passed 22 tests. Ruff check/format and project-aware Pyright passed;
the route document passed Rumdl. The source/test
map grew from 129 to 132 owners, 282 to 291 edges, and 110 to 115 unique test
files. No module split was made. Full CI and exact native KiCad were not run.

The 12:48 v0.0.3 re-sniff completed all twelve plans and runs under Python
3.11.18 and Ruff 0.16.1. It reports 39 runtime-type errors, 234 Python-style
errors, 53 architecture warnings, 24 complexity warnings, three initializer
advisories, and 134 source-test information records (133 unverified and one
incomplete aggregate; zero checked or missing because this checkout is dirty).
Non-coverage totals are unchanged; the only finding identity differences are
two existing legacy-Pydantic findings moved with their edited fields. The
public and joined catalogs remain at 62 selectors, 12 configured and 50
unconfigured. No gate is newly ready to enable. Alphus v0.0.3 remains pinned at
997e4641c25339dcf31a510c3122aa50f8309ef1; v0.0.2 is prior, and live main is
unchanged at 96a3b776d3fbb1d43e97488db86c7ad9b560723e. Evidence is under
build/alphus-v0.0.3/electrical-chart-maps-resniff-20261205T1248Z/.

No new Alphus complaint candidate was confirmed. APL-KT-034 remains
provisional in the separate feedback ledger; no issue, pull request, or
maintainer message was sent.

**Next:** continue the dependency-ranked SA-01 audit from the remaining mutable
report inventories, comparing each route's source identity, freshness, and
publication handoff before selecting another owner change.

## SA-01 / SA-03 / SA-05 / SA-08 — freeze Grounding View artifact map (2026-12-05 13:11 UTC)

`GroundingViewReport.artifacts_sha256` now uses the shared
`SerializedPathDigestInventory`. Model construction copies and freezes caller
maps; `build_grounding_view` explicitly freezes the index.html digest installed
through `model_copy(update=...)`. The path-keyed JSON object and receipt schema
remain unchanged. Source freshness, retained netlist observation, source-report
identity, requirements identity, and generated-page integrity remain separate
facts. The route is documented in GROUNDING_VIEW_DATA_ROUTING.md and the
capability map.

The focused Grounding View behavior and model-boundary selection passed eight
tests. Ruff check/format, project-aware Pyright (zero diagnostics), Rumdl on the
user guide and route page, and scoped diff checks passed. The source/test map
grew from 132 to 134 owners, 291 to 294 edges, and 115 to 117 unique test
files. No module split was made. Full CI and exact native KiCad were not run.

The 13:11 v0.0.3 re-sniff completed all twelve profile plans and runs. Counts
remain 39 runtime-type errors, 234 Python-style errors, 53 architecture
warnings, 24 complexity warnings, and three initializer advisories.
Source-test coverage reports 136 information records: 135 unverified, zero
checked, zero missing, and one incomplete aggregate because this checkout is
dirty. Non-coverage finding identities and severities are unchanged from the
12:48 scan. The public catalog remains at 62 selectors (12 configured, 50
unconfigured), with an unchanged catalog hash and no newly available selector.
No gate is ready to enable. Receipts are under
build/alphus-v0.0.3/grounding-view-route-resniff-20261205T1311Z/.

No new Alphus complaint candidate was confirmed. APL-KT-034 remains provisional
in the separate feedback ledger; no issue, pull request, or maintainer message
was sent.

**Next:** trace `PcbReturnPathViewReport.artifacts_sha256` through the native
snapshot and staged publication route. Preserve `PcbConnectivityEvidenceStatus`,
source freshness, connectivity result, and generated-page digest as separate
facts while mapping the service owner to its behavior suite.

## SA-01 / SA-03 / SA-05 / SA-08 — freeze PCB Return Path View artifact map (2026-12-05 13:24 UTC)

`PcbReturnPathViewReport.artifacts_sha256` now uses the shared
`SerializedPathDigestInventory`. Model construction defensively copies and
freezes the supplied mapping; the service freezes the replacement passed
through `model_copy(update=...)` after rendering. The serialized receipt stays
a path-keyed JSON object with its existing schema. Project-source freshness,
native snapshot status, connectivity result, endpoint states, and generated
HTML identity remain separate facts. See
[PCB_RETURN_PATH_VIEW_DATA_ROUTING.md](PCB_RETURN_PATH_VIEW_DATA_ROUTING.md).

The focused return-path selection passed 9 tests, including the immutable map,
receipt round trip, native-status separation, and CLI/MCP parity. Ruff passed;
project-aware Pyright reported zero diagnostics; Rumdl passed on the route and
user guide; scoped diff checks passed. The source/test map moved from 134 owners,
294 edges, and 117 unique test files to 135 owners, 296 edges, and 118 test
files: one service owner, two edges, and one new test file. No size-driven split
was made. Full CI and exact native KiCad were not run.

The 13:24 Alphus v0.0.3 re-sniff completed all twelve profile plans and runs.
It reports 39 runtime-type errors, 234 Python-style errors, 53 architecture
warnings, 24 complexity warnings, and three initializer advisories, unchanged
from 13:11. Source-test coverage has 137 information records: 136 unverified,
zero checked, zero missing, and one incomplete aggregate because the checkout
is dirty. The catalog remains 62 selectors (12 configured, 50 unconfigured),
with no selector changes and no new gate ready to enable. The installed exact
pin `997e4641c25339dcf31a510c3122aa50f8309ef1` matches the published v0.0.3
tag; v0.0.2 is prior.

No new Alphus complaint candidate was confirmed. APL-KT-034 remains provisional
in the separate feedback ledger; these dirty-checkout coverage records are
consumer mapping evidence, not an Alphus defect. No upstream issue, pull
request, or maintainer message was sent. Receipts are under
`build/alphus-v0.0.3/pcb-return-path-view-resniff-20261205T1324Z/`.

**Next:** continue the dependency-ranked audit of remaining mutable report
inventories, following each route's source identity, freshness, and publication
handoff before selecting another owner change.

## SA-01 / SA-03 / SA-05 / SA-08 — type Product Revision BOM artifact map (2026-12-05 13:51 UTC)

`ProductRevisionBomReport.artifacts_sha256` now uses
`SerializedPathDigestInventory`. Model validation defensively copies and freezes
the caller mapping. The service explicitly freezes the generated `index.html`
digest installed through `model_copy(update=...)`; the serialized
`comparison.json` remains a path-keyed JSON object. The output-page digest stays
separate from both saved-view identities, source hashes, and retained artifact
hashes. The existing route document and architecture map now describe this
contract.

The focused revision-BOM behavior and architecture selection passed 11 tests.
Ruff check and format passed. The project CI-style Pyright invocation reported
zero diagnostics. Rumdl passed on the revision-BOM guide and route; scoped diff
checks passed. The source/test map added the report-model owner and three edges,
reaching 136 owners, 299 edges, and 119 unique test files. No module split was
made. Full CI and exact native KiCad were not run.

The valid Alphus v0.0.3 resniff completed all twelve profile plans and runs
using checkout Ruff 0.16.1. It found 39 runtime-type errors, 234 Python-style
errors, 53 architecture warnings, 24 complexity warnings, three initializer
advisories, and 138 source-test information records. Non-coverage finding
identities and severities match the 13:24 scan. Source-test records are 137
unverified, zero checked, zero missing, and one incomplete aggregate because
the checkout is dirty. The public catalog remains at 62 selectors (12
configured, 50 unconfigured), with no selector changes and no gate ready to
enable. The source/test map change is consumer ownership evidence, not an
Alphus defect.

An initial scan attempt resolved system Ruff 0.17.4 instead of the required
0.16.1 and its complexity profile reported `operational_failure`; that receipt
is marked incomplete. The complete scan was rerun with `.venv/bin` first on
`PATH`. No new upstream complaint was confirmed. APL-KT-034 remains provisional
in the separate ledger; no issue, PR, or maintainer message was sent. The
completed receipt is under
`build/alphus-v0.0.3/product-revision-bom-artifact-map-resniff-20261205T1351Z/`.

**Next:** continue the dependency-ranked audit of remaining mutable report
inventories, comparing their source identity, freshness, and publication
handoffs before choosing another owner change.

## SA-01 / SA-03 / SA-05 / SA-08 — Findings View digest route (2026-12-05 14:34 UTC)

`FindingsViewReport` source and output digest maps use the frozen shared
`SerializedPathDigestInventory`; freshness evidence freezes its source
snapshot, and service-side `model_copy` updates explicitly freeze generated
digests. The route document and architecture map record the source identity,
freshness, publication, and artifact ownership boundaries. Source/test mapping
now reports 138 owners, 306 edges, and 123 unique test files. The focused
behavior, publication, parity, and architecture selection passed 23 tests with
3 native cases skipped; Ruff and Pyright passed, with zero Pyright diagnostics.
No size-driven split was made.

The v0.0.3 full re-sniff completed all twelve configured profiles. It reported
39 runtime-type, 234 Python-style, 53 architecture, and 24 complexity findings,
plus three initializer structure advisories. The scan surfaced one duplicate
shared digest-freezing helper; after switching to the canonical shared helper,
the focused shared-utility profile reported zero findings and the runtime-type
and Python-style counts remained unchanged. Source/test coverage reported 140
information records (139 unverified and one incomplete aggregate) on the dirty
checkout, with no clean-revision coverage claim. The catalog remains at 62
selectors (12 configured, 50 unconfigured); no new gate is ready to enable.
The external complaint ledger confirmed no new Alphus complaint candidate.

Prepared-corpus stage findings and queue counts were traced through
`scripts/rehearse_corpus.py` and `rehearsal_models.py`. They remain JSON
pass-through fields because the runner does not interpret them for policy;
stage-owned types become necessary when a consumer needs those semantics. This
boundary is documented in [corpus rehearsal](CORPUS_REHEARSAL.md).

**Next:** continue the dependency-ranked audit of mutable or unowned source
and artifact inventories. Prioritize by source-boundary, consumer count, and
policy impact, then record service-to-test ownership before implementation.

## SA-01 / SA-03 / SA-05 / SA-08 — generation snapshot evidence map (2026-12-05 14:57 UTC)

`SnapshotManifest` now freezes its check states and source/artifact path-digest
maps. Digest maps retain the shared JSON serializer; the new check-map
serializer preserves the same object representation. The schema-hash guard
confirms version `1` is unchanged, and the snapshot verifier remains limited to
retained artifact inventory and byte integrity. See
[generation snapshot routing](GENERATION_SNAPSHOT_DATA_ROUTING.md).

The focused snapshot-owner and CLI selection passed 9 tests. Ruff passed and
Pyright reported zero diagnostics. The source/test map now has 139 owners, 307
edges, and 124 unique test files. The twelve-profile Alphus v0.0.3 re-sniff
kept runtime types at 39, Python style at 234, architecture at 53, complexity
at 24 on checkout Ruff 0.16.1, and module-size at three initializer advisories.
Shared-utility duplication is clear. Coverage remains unverified on the dirty
checkout (140 unverified plus one incomplete aggregate). The catalog remains
62 selectors, 12 configured; no new gate is ready to enable.

The first complexity attempt resolved Ruff 0.17.4 and is marked operationally
incomplete; the successful rerun used the pinned 0.16.1 backend. No new
Alphus complaint candidate was confirmed.

**Next:** trace import and model-population digest inventories across their
capture, receipt, and consumer boundaries, then select the next source-bound
route by downstream decision impact.

## SA-01 / SA-03 / SA-05 / SA-08 — import preview evidence map (2026-12-05 15:02 UTC)

`ProjectImportReport.copied_sha256` now uses the shared serialized digest
inventory, and its excluded-path reasons use a serialized project-owned map.
Both are defensive read-only copies after validation; JSON object shape and
report schema remain stable. The import-review route records the shared
preview's use by review, diagnosis, and foreign-board conversion.

The focused project-model, importer, review, MCP, and diagnostic selection
passed 37 tests. Ruff and Pyright passed with zero Pyright diagnostics. The
source/test map contains 139 owners, 309 edges, and 126 unique test files. The
15:01 Alphus v0.0.3 scan completed all twelve profiles; non-coverage finding
identities match the previous full scan, shared-utility duplication is clear,
and the catalog remains 62 selectors with 12 configured. Source/test coverage
remains unverified on the dirty checkout (140 unverified plus one incomplete
aggregate). No new gate or complaint candidate was confirmed.

**Next:** inspect `ModelPopulationReport.model_sha256` through model capture,
draft/apply operations, CLI/MCP output, and downstream consumers. Establish its
source and policy contract before changing the report model. This route was
completed at 15:17 UTC; see the corresponding entry in
`ARCHITECTURE_BACKLOG.md`. Continue with the supplier analysis and timeline
digest inventories below.

## SA-01 / SA-03 / SA-05 — freeze supplier report digest inventories (2026-12-05)

Supplier analysis and timeline reports now use the shared
`SerializedPathDigestInventory` for captured parts-source hashes, parts-input
hashes, and retained artifact hashes. Their model validators copy and freeze
all three maps. Each builder also freezes the generated artifact map before
installing it through `model_copy(update=...)`, which skips validation. The
route keeps existing path-keyed JSON objects, supplier-analysis schema 3,
supplier-timeline schema 2, freshness states, and purchase/build authorization
fields.

The shared supplier publication regression rebuilds each report from its
serialized data, proves all maps detach from caller-owned dictionaries, checks
the read-only boundary, and round-trips the same JSON objects. The supplier
analysis and timeline behavior suites continue to exercise staged publication,
artifact digest checks, CLI/MCP parity, and stale-source outcomes. No module
split was made.

The supplier-analysis, supplier-timeline, and publication-architecture
selection passed 17 tests. Ruff check/format and the route-page Rumdl check
passed. A full project Pyright run first surfaced four optional catalog-path
values in the hosted connector-return fixture lane. Those identities now use
the exact path captured alongside each catalog digest; the full project run
then reported zero diagnostics. Alphus `pydantic-practices` and
`input-contracts` are clear, while `runtime-types` retains 39 existing errors.
The exact native connector lane and full CI were not run.

The existing `pydantic-practices` profile remains clear, including on the
focused post-change run, despite not surfacing the mutable source-bound maps
found during route review. This is a consumer coverage limitation, not a
confirmed Alphus defect: the gate does not claim to prove deep immutability of
Pydantic mapping fields. The optional-rule request is recorded provisionally
in the external complaint ledger; no upstream submission was made.

## SA-01 / SA-03 / SA-05 / SA-08 — foreign PCB command evidence (2026-12-05 17:08 UTC)

`ForeignPcbReport.commands` now uses the shared read-only
`CommandEvidenceInventory`. Constructor input is detached, the retained
commands cannot be mutated through the report, and JSON object shape and
schema hash remain stable. The review-required import disposition is
unchanged. The focused model, freshness, CLI, and MCP selection passed 18
tests (8 deselected) and 27 subtests; Ruff check/format and full project
Pyright passed. Full CI and exact native KiCad were not run.

The 17:12 v0.0.3 full re-sniff used Python 3.11.18 and Ruff 0.16.1. The source
test map has 144 owners, 325 edges, and 137 test files. The 62-selector
catalog is unchanged and no new gate is ready to enable. Coverage remains
unverified on the dirty checkout, and the clear Pydantic/input-contract
profiles still leave the nested-mapping boundary to route-level regression.
Receipts are under
`build/alphus-v0.0.3/current-tree-resniff-20261205T171226Z/`.

**Next:** resume the remaining model-map inventory by decision impact. Trace
the next source-bound evidence map through capture, validation, report status,
receipt retention, and CLI/MCP consumers before changing its type or policy.
Do not split modules solely to satisfy a line ceiling.

## SA-01 / SA-03 / SA-05 / SA-08 — project validation-contract indexes (2026-12-05 17:34 UTC)

`PcbValidationContract` and `SchematicValidationContract` now retain
component and net expectations through domain-owned read-only indexes.
Construction detaches inputs, JSON object/array serialization is stable, and
the three relevant schema hashes are unchanged. The focused suite passed 14
tests; Ruff and project-aware Pyright passed. The template-dependent broader
selection needs `KICAD_TEMPLATE_ROOT` and could not initialize in this
environment.

The 17:34 v0.0.3 resniff completed all 12 configured profiles with the stable
source manifest; the catalog still has 62 selectors and no new gate is ready
to enable. See [the current Alphus scan](ALPHUS_QUALITY_GATES.md) and
[the route contract](PROJECT_VALIDATION_CONTRACT_DATA_ROUTING.md).

**Next:** trace the design-lint finding evidence map into Findings View,
fingerprint calculation, and ignore disposition before deciding whether it
needs another owner or immutable contract.

## SA-01 / SA-03 / SA-05 / SA-08 — typed finding evidence route (2026-12-05 17:51 UTC)

`FindingEvidence` now owns the shared immutable mapping contract across
design-lint and Findings View. Construction detaches input mappings, JSON
object shape is preserved, and the existing fingerprint, ignore, and native
ERC/DRC fallback identities are unchanged. The route is documented in
[finding evidence data routing](FINDING_EVIDENCE_DATA_ROUTING.md).

The focused selection passed 29 tests; Ruff check/format and targeted Pyright
passed, and four JSON schema hashes stayed unchanged. The parity suite could
not initialize without `KICAD_TEMPLATE_ROOT`; no native KiCad run was made.

The 17:51 Alphus v0.0.3 resniff completed all twelve configured profiles.
Runtime-types had 39 errors, Python-style 234 errors, architecture 53
warnings, complexity 24 warnings, and module-size three initializer
advisories. Six profiles were clear. The source/test map has 149 owners, 334
edges, and 140 unique test files; the catalog still has 62 selectors, with
no new gate ready to enable. One consumer/tooling mismatch was added to the
separate external Alphus feedback ledger. See [the current Alphus scan](ALPHUS_QUALITY_GATES.md).

**Next:** trace `review_handoff.py` fingerprint identity through saved review
notes and downstream status, then decide whether that route needs a typed
contract or an explicit freshness boundary.

## SA-01 / SA-03 / SA-05 / SA-08 — review handoff semantic checks (2026-12-05 18:45 UTC)

The handoff report now verifies its fingerprint, selected-finding, snapshot-role,
note-identity, note-state, and conflict relationships against retained receipt
evidence. One classify_handoff_notes owner supplies the same classification
to the service and report validator. The route has a focused regression module
and a source/test-map entry; report schema and fingerprint identity are stable.

The focused selection passed 14 tests; Ruff and targeted Pyright passed. The
18:37 pinned Alphus v0.0.3 scan completed on a stable manifest and found no new
catalog selector to enable. The 18:50 full re-scan saw the same 62-selector
catalog, but source files changed during execution, so its finding counts are
provisional. See [the Alphus gate record](ALPHUS_QUALITY_GATES.md).

**Next:** trace verification-timeline source identity, state transitions, and
retained evidence as one route, keeping source freshness separate from
historical outcome and policy status.

## SA-01 / SA-03 / SA-05 / SA-08 — verify ordered timeline transitions (2026-12-05 19:06 UTC)

Schema-2 timeline reports now enforce 2–32 unique point labels and an exact
transition for every adjacent pair in the explicitly supplied order. The model
owns the shared point bound used by the service. Schema-1 timeline receipts
remain readable without the new report-level route check.

The timeline and publication-architecture tests passed (10 total), Ruff passed,
and targeted Pyright reported zero diagnostics. The published JSON shape and
artifact names remain unchanged. No module split was made.

The latest Alphus catalog is unchanged at 62 selectors and no new gate is ready
to enable. The 18:50 full-profile pass is provisional because the shared source
tree changed during execution. A targeted Pydantic-practices run after this
route change completed on a stable manifest with zero findings.

**Next:** trace verification-history report construction and consumption across
source identity, manifest admission, comparison availability, and release or
readiness evidence.

## SA-05 / SA-08 — qualify the schematic no-connect source/test route (2026-12-06 02:28 UTC)

The no-connect marker path now has explicit source/test relationships for its
typed marker records, schematic scan and tree aggregation, design-lint
candidate preparation, and connector peer-open evidence. The map contains 163
unique source owners, 368 edges, and 149 test files. The focused connector and
no-connect selection passed 20 tests; the schematic hierarchy selection
passed 12.

The pinned Alphus v0.0.3 source-test plan resolves. Its run exits zero with 166
informational records, including 165 unverified relationships and one
incomplete aggregate; zero relationships were checked and none were missing.
Because the current checkout has modified and untracked route files, this is
not revision-matched coverage evidence. The focused test results establish
working-tree behavior, while source/test freshness remains open. No full CI or
exact native KiCad run was made.

The live catalog re-sniff found no new release-backed gate to enable. The
separate external Alphus feedback bundle carries the confirmed checker and
diagnostic-context findings; this route review did not establish another
Alphus complaint.

**Next:** capture source/test evidence from a clean, revision-matched checkpoint
for this route, then continue the capability-ownership and typed-data-route
backlog.

## SA-05 / SA-08 — clean model-owner evidence and current gate fit (2026-12-06 04:05 UTC)

The Alphus development pin and installed distribution are v0.0.3 at commit
997e4641c25339dcf31a510c3122aa50f8309ef1. All twelve configured v0.0.3
profiles were re-sniffed after the map update. No newly released selector is
ready to enable. The published `package-boundaries` gate is not an intra-package
layer checker, so it remains opt-in for this single-distribution project.

The clean source/test checkpoint is revision
fe13e6abdbe3ffef72e29f95ca12aa146bbc88ed with 170 owners, 375 edges, and 150
unique test files. The mapped suite passed 1,131 tests, skipped 9, and passed
393 subtests. With corrected xUnit1 JUnit metadata, the source/test profile
reports 287 checked, 88 unverified, zero missing, and one incomplete aggregate.
Six of seven model-owner routes remain unverified because their source lines
have no per-test coverage context. Keep the profile informational and classify
those edges before changing the map.

No new Alphus complaint was confirmed; the external ledger remains the
consumer-feedback home. Full CI and exact native KiCad were not run.

Receipt: `build/alphus-v0.0.3/model-owner-test-route-clean-snapshot-fe13e6ab/`.

## SA-05 / SA-08 — separate runtime routes from static architecture assertions (2026-12-06 04:33 UTC)

The installed Alphus development dependency is v0.0.3 at commit
`997e4641c25339dcf31a510c3122aa50f8309ef1`; v0.0.2 is the previous tag. A
fresh run of all twelve configured profiles on the dirty KiCad checkout
reproduced 42 runtime-type errors, 53 architecture warnings, 24 complexity
warnings, and three initializer advisories. Python-style reported 237 errors
before the new read-only `vias_by_id` input was changed from `dict` to
`Mapping`; after the annotation change it returned to 236. The associated
input-contract warning cleared. Pyright reported zero diagnostics for the
changed file. Pydantic practices, input contracts after the fix, test quality,
module-role boundaries, CI workflows, and shared-utility duplication are clear.
All profile stderr files are empty. The full run's only nonzero exits are the
expected runtime-types and python-style finding thresholds.

The run also exposed an architecture metric change: the existing
`pcb_coverage_report_lines` complexity warning rose from 68 to 70 while the
profile still reports 24 warnings. Keep this on the report-responsibility queue;
this is not a request for a line-count split.

The source/test map now contains 169 owners, 361 runtime edges, and 148 unique
test files (`quality-gates.toml` SHA-256
`18f396fa723b6e6c9e372ca8a819f1de1af3ea9f2e4efb459a0bf8113abc7aea`). Two
static architecture suites—`tests/test_project_source_freshness_architecture.py`
and `tests/test_pcb_connectivity_status_ownership.py`—only inspect AST/type
metadata, so their 14 relationships were removed from runtime-coverage policy;
the tests themselves remain. A clean synthetic checkpoint at
`774acc15cbd9c81cd9c235b0f0244a6ed4ccbca8` ran all 148 mapped test files:
1,128 passed, 9 skipped, and 393 subtests passed. The source/test profile
reports 287 checked, 74 unverified, zero missing, and one incomplete aggregate.
Six of seven model-owner edges still lack per-test execution context. On the
dirty main checkout, Alphus reports zero checked, 171 unverified, zero missing,
and one incomplete aggregate; that result is not revision-bound coverage.

The pinned catalog remains at 62 selectors. Upstream `main` remains at the
previously reviewed 65, with three unreleased additions; none is ready to
enable for this consumer. No new Alphus complaint was confirmed: the static
map correction and `dict`-to-`Mapping` fix were consumer-side findings, not
checker defects. Complaint and pain-point records remain in the separate
external feedback ledger. Full CI and exact native KiCad were not run.

Receipts: `build/alphus-v0.0.3/full-resniff-20261206T0433Z/` and
`build/alphus-v0.0.3/runtime-source-route-clean-snapshot-774acc15/`.

**Next:** keep runtime coverage limited to test execution relationships. Review
the six remaining model-owner relationships for a real runtime route, then
continue the dependency-ranked capability/data-route work. Revisit the report
complexity warning through responsibility and output ownership.

## SA-01 / SA-03 / SA-05 / SA-08 — thermal-via assessment and gate recheck (2026-12-06 10:15 UTC)

The thermal-via span qualification now has one typed owner in
`pcb_thermal_via_checks.py`. The evaluator, model validator, and aggregate
report reuse its counts and measurement-status flags. Ruff and formatting pass;
targeted strict Pyright reports zero diagnostics across the five affected
production modules. The first Alphus scan found a type-checking-only import in
the new owner. Replacing it with explicit structural input protocols removed
that finding; the post-fix Python-style run reports 238 errors overall and none
in the thermal-via modules.

The full mapped run used clean synthetic `master` revision
`efc157d24c961220a6447c46b76133f2a09e9870`: 1,077 passed, one skipped, and 352
subtests passed. Its 165 source rows declare 288 source/test edges and 131 test
files. Alphus checked all 288 edges with zero unverified, missing, or excluded
routes. The source-test profile remains provisional because it explicitly
does not assess assertion correctness or quality. The dirty main checkout
still reports informational unverified routes and is not the basis for that
coverage claim.

The fresh twelve-profile scan reports 44 runtime-type errors, 239 Python-style
errors before the one new-owner style correction (238 after it), 53
source-family advisories, 24 complexity warnings, and three initializer
structure advisories. Pydantic practices, input contracts, test quality,
module-role boundaries, CI workflow reuse, and shared-utility duplication
remain clear. `pcb_coverage_report_lines` now measures complexity 59 against
30, down from 70 before the report delegation; keep it on the responsibility
queue rather than splitting by size. Full project CI and exact native KiCad
were not run.

The development requirement pins commit
`997e4641c25339dcf31a510c3122aa50f8309ef1`, whose installed metadata reports
Alphus 0.0.3. This SHA is distinct from the v0.0.3 release tag target
`186323772564aab918a3519265b4043762f50200`; v0.0.2 points to
`3435f81aff7abac7716a5780d26319e8f314d61d`. The pinned catalog remains at 62
selectors, 12 configured. Upstream main `8dd8d8e5285b538f6bfdaf8b824c341fd2513924`
has 65, adding `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`. An isolated broad argparse probe produced 60
informational unassessed findings and zero precedence-risk findings; the
environment gate requires exact consumer contracts, and the Euler gate has no
matching implementation here. These remain untagged synthetic-only candidates,
so no new selector was enabled. Alphus complaint and pain-point records stay in
the separate feedback bundle.

Receipts: `build/architecture-route-audit/thermal-via-span-route-20261206T0945Z/`
and `build/alphus-v0.0.3/thermal-span-route-resniff-20261206T094802Z/`.

**Next:** continue the dependency-ranked capability and evidence-route queue;
review the remaining PCB report composition through its data and output
responsibilities, and keep the source-test profile provisional.

## SA-05 / SA-08 — qualify mapped execution evidence and refresh gate fit (2026-12-06 06:23 UTC)

The source/test map contains 163 source owners, 355 declared edges, and 148
unique test files. On clean synthetic revision
`a696819f53e8225599fcb2be2fdbbd43bfa208e8`, all mapped suites completed with
1,095 passed, nine skipped, zero failed, and 352 subtests passed. Alphus
reports 277 checked relationships, 78 unverified, zero missing, and one
incomplete aggregate. Execution is now revision-bound; relationship
classification and assertion quality remain open.

The first attempt exposed a test-input ownership error: product tests resolved
their root to the tooling checkout, which carries no project records.
`tests/product_test_support.py` now calls the existing
`tests.support.template_root()` resolver for the separate public reference
checkout. The focused product suites pass 55 tests and 54 subtests. Project
data remains in the external project checkout.

The installed Alphus pin remains published v0.0.3. Its catalog has 62
selectors and current upstream `main` remains at the already reviewed 65; no
new released gate is ready to enable. Profile findings remain consumer
cleanup separate from gate defects. No new complaint was opened in Alphus
feedback, which remains recorded outside this repository.

**Next:** audit the 78 unverified edges against actual test behavior. Keep
runtime execution edges separate from static AST/model ownership checks, then
resume the SA-01/SA-03 evidence-route priority queue. Do not promote the
provisional source-test profile based on pass counts alone.

## SA-01 / SA-05 / SA-07 — typed PCB report composition (2026-12-06 10:33 UTC)

The PCB text report retains `pcb_coverage_report_lines` as its stable entry
point. It now composes typed measurement, layout, thermal-via, DRC, and
component-inventory sections in their prior order. Measurement and layout
renderers receive their exact report records rather than the aggregate
`DesignLintReport`; the DRC renderer receives its differential-pair and
signal-path records directly, and inventory rendering receives only
`PcbComponentInventoryCoverageReport` and composes the existing board-only and
required-fitted-reference owners. These groupings follow the existing scan
result envelopes and capability models. They do not move predicates or policy
decisions, recalculate source identities, or alter text/JSON surface contracts.

The focused catalog, report, inventory, switching-loop, reference-plane,
thermal-via, source-map, and architecture selection passed 122 tests. Ruff
check and formatting pass. On clean synthetic `master` revision
`572007d82a991ab4194f887cdee340a507eadd78`, all 136 mapped test files plus the
new architecture regression completed: 1,142 passed, one skipped, and 352
subtests passed. Alphus checked all 302 edges with zero unverified, missing, or
excluded routes. The JUnit path normalization receipt binds all 137 selected
test files byte-for-byte to this snapshot. The source-test profile explicitly
does not assess assertion correctness or quality, so keep its rollout
provisional.

The full twelve-profile Alphus re-sniff on the same clean revision reports 44
runtime-type errors, 238 Python-style errors, 53 source-family advisories, 23
complexity warnings, and three initializer-structure advisories. Pydantic
practices, input contracts, test quality, module-role boundaries, CI workflows,
and shared-utility duplication are clear. The former 35-complexity finding in
the measurement report coordinator is gone, and no PCB report owner is
flagged. The main source-test report has 303 informational findings: 302
checked edges plus its completion aggregate. Full CI and exact native KiCad
were not run.

No line-based module split was made. The full receipt is under
`build/alphus-v0.0.3/pcb-report-route-clean-resniff-20261206T1115Z/`; the mapped suite, coverage
data, JUnit, and normalization evidence are under
`build/architecture-route-audit/pcb-report-route-clean-20261206T1050Z/repo/build/architecture-route-audit/mapped-test-run-20261206T1050Z/`.
Continue with the next source-bound capability route and keep execution coverage distinct from
assertion-quality review.

## SA-01 / SA-05 / SA-07 — validate finding-evidence wire shape (2026-12-06 11:32 UTC)

`finding_evidence.freeze_finding_evidence` now enforces its declared runtime
contract before detaching and freezing the mapping: string field names and
tuple-of-string values. A scalar string can no longer be treated as a sequence
of one-character evidence values, and non-string keys or entries fail at the
candidate boundary. Empty tuples retain their existing meaning for explicit
absence, such as an observed open pin.

The route remains a stable wire projection. Theme-owned source records and
projectors continue to own candidate meaning; source freshness, electrical
validity, and rule-specific field contracts are unchanged. The serialized
evidence JSON schema, fingerprints, and report versions do not change. The
contract test's stored `DesignLintFinding` and `DesignLintReport` schema
digests were stale against the current additive rule-ID enum; those expected
digests now match the current models. `ReviewFinding` and `FindingsViewReport`
schema digests remain unchanged. Serializers and report versions were not
changed. The regression uses the existing mapped source/test relationship in
`quality-gates.toml`; no new Alphus gate was needed for this fix.

The focused `tests/test_finding_evidence_contract.py` selection passes after
refreshing the stale schema digests. Ruff check and formatting pass. This
verifies the runtime shape regression and preserved model schemas; the prior
dirty-checkout source-test profile still has unverified edges and does not
establish assertion quality.

## SA-01 / SA-05 — group source-bound report evidence routes (2026-12-06 12:12 UTC)

`validate_source_bound_evidence` is now a coordinator over eight typed evidence
groups: authored-map identity, external protection, netlist and connector
coverage, connectivity snapshot, PCB inventory, heuristic coverage, PCB
measurements, and mapped check runs. Each group validator receives only its
owned evidence records. The coordinator keeps the prior validation order and
error/report behavior. The implementation remains in its existing owner; its
current size is below the project review ceiling, and no line-driven split was
made.

`tests/test_design_lint_report_validation_routes.py` guards the dispatch order
and the scoped helper inputs. The runtime source/test relationship points to
`tests/test_design_lint_component_map_schema_evidence.py`; the architecture
test checks structure and is not counted as runtime execution evidence.
`freeze_finding_evidence` now validates the open runtime input with one strict
Pydantic adapter, then detaches and freezes the validated mapping. This keeps
the dataclass runtime boundary while avoiding redundant `isinstance` checks.
The established JSON field shape and tuple semantics remain covered by the
finding-evidence contract tests.

The focused evidence-contract and report-route suites passed 18 tests. Ruff
check, formatting, and `git diff --check` passed. Project-aware Pyright no
longer reports the four runtime checks; eight diagnostics remain in other
modules, mostly private cross-module imports. The current twelve-profile
Alphus receipt reports 44 runtime-type errors, 238 Python-style errors, 53
source-family advisories, 23 complexity warnings, and three initializer
advisories. Six profiles are clear. Source-test coverage remains provisional:
172 informational records, zero checked, 171 unverified, and one incomplete
aggregate on this dirty checkout.

The pinned Alphus tag remains v0.0.3, with 62 catalog selectors. Live `main`
remains at the previously reviewed 65-selector catalog; its three additional
selectors are still not ready for this consumer. No quality selector or
blocking gate was enabled. Full consumer CI and exact native KiCad were not
run.

**Next:** route the remaining private cross-module calls through their
capability owners. Start with `_evaluate_bom_findings`, the hosted-governance
collector helpers, `_capture_snapshot`, and
`_selected_scope_with_repository`; establish the intended service boundary
before changing names or moving code. Keep this separate from module-size work.

Receipt: `build/alphus-v0.0.3/architecture-data-route-final-resniff-20261206T1210Z/`.

## SA-01 / SA-05 — route callers through capability owners (2026-12-06 12:49 UTC)

The private cross-module calls identified by project-aware Pyright now use
named functions and types owned by their services. BOM diagnosis exposes
`BomDiagnosticEvaluation` and `evaluate_bom_findings`; hosted governance uses
`ApiObservationCollector`, `parse_api_model`, `governance_check`, and
`validate_codeowners`; part-picker resume imports its source snapshot, catalog,
CAD component, and project-configuration operations from their owning modules;
release preparation uses `resolve_selected_release_scope`.

The portable capture route now delegates through
`run_project_static_pipeline`, passing its initial typed source inventory into
that coordinator. The returned report and retained capture use the same
before/after comparison. This preserves one source identity across stages and
makes injected reports and mid-run source changes observable at the capture
boundary. The two freshness regressions that failed in the previous broad run
now pass.

`quality-gates.toml` maps the touched service owners to their runtime suites,
including the portable capture route. The twelve-profile source-test report
has 180 informational records; all mapped relationships remain unverified on
this modified checkout. No new Alphus selector was enabled, and the current
module-size advisories still concern package initializers rather than physical
size.

The affected behavior and source-routing suites passed 120 tests and 92
subtests. Project-aware Pyright reported zero diagnostics. Ruff check,
formatting, and `git diff --check` passed. A first Alphus invocation resolved
host Ruff 0.17.4 and failed its configured version check; the final rescan put
the project virtual environment first on `PATH` and used Ruff 0.16.1. The
resolved twelve-profile counts are 44 runtime-type errors, 238 Python-style
errors, 53 source-family advisories, 23 complexity warnings, three
initializer-structure advisories, and six clear profiles. Full consumer CI and
exact native KiCad were not run.

Receipt: `build/alphus-v0.0.3/capture-route-final-resniff-20261206T124849Z/`.

**Next:** trace one typed report route across CLI and MCP composition through
the shared service to its retained receipt. Keep source identity in the route
contract and verify parity at the adapter boundary.

## SA-01 / SA-05 / SA-08 — Connectivity View route and map requalification (2026-12-06 14:02 UTC)

Connectivity View now accepts an immutable `ConnectivityViewRequest` from both
CLI and MCP adapters. The shared builder owns receipt selection, source
freshness, and staged publication. The retained report records the selected
receipt path and source-report digest. The in-process CLI regression observes
the CLI adapter under per-test coverage; the CLI/MCP parity suite still checks
both saved reports and rendered output.

The first clean source/test scan exposed four incorrect map edges: the release
scope module was paired with the release-board-variant test, picker services
were paired with a view-only suite, and supplier model records were paired with
an extensions suite that did not execute them. Those edges were removed. The
map now names the actual release-board-variant, picker-view, and MCP parts
extension owners. It contains 183 source owners, 324 runtime edges, and 144
unique test files.

On clean synthetic `master` revision
`98eb0c01299ed9c9f2a022c4f144495b12c19149`, all 144 mapped test files passed:
1,199 passed, one skipped, and 380 subtests passed. Alphus checked all 324
edges; zero are unverified, missing, or excluded. The source-test profile
remains provisional because it measures execution, not assertion quality.

All twelve pinned Alphus profiles then ran on this same revision with Ruff
0.16.1. Results: 44 runtime-type errors, 238 Python-style errors, 53
architecture advisories, 23 complexity warnings, and three initializer
advisories. Pydantic practices, input contracts, test quality, module-role
boundaries, CI workflows, and shared-utility duplication are clear. The
profile run does not establish electrical approval, full CI, or exact native
KiCad results.

The live refs confirm the dependency is pinned to v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1`; v0.0.2 remains the prior tag at
`3435f81aff7abac7716a5780d26319e8f314d61d`. The pinned catalog has 62
selectors, while unchanged upstream `main`
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924` has 65. The three main-only
selectors (`argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`) remain unready for this consumer. No gate was enabled.

Complaint refresh: all 44 runtime-type findings still have null structured
`path` and `line` fields (APL-KT-002). The relative-imported explicit union
recurs at `connector_peer_candidate_evidence.py:247` (APL-KT-018), and valid
user-defined subclass narrowing recurs at
`design_lint_connector_no_connect_evidence.py:102` (APL-KT-038). These refresh
existing records; no new complaint ID was opened, and no issue, PR, or
maintainer message was sent. The updated ledger bundle remains outside this
repository.

Receipts: `build/alphus-v0.0.3/clean-map-requalification-20261206T140202Z/`
and `build/architecture-route-audit/connectivity-view-typed-route-clean-final-20261206T135337Z/`.

## SA-05 / SA-08 — current-tree re-sniff and consumer typing signal (2026-12-06 14:13 UTC)

The consumer remains pinned to Alphus v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1`; the live v0.0.2 tag is prior.
All twelve configured profiles ran with the project Ruff 0.16.1 backend.
The current dirty-tree counts are 44 runtime-type errors, 239 Python-style
errors, 53 source-family advisories, one input-contract warning, 23 complexity
warnings, and three initializer advisories. Five profiles had no findings.
The source-test profile is not fresh evidence on this tree: it reports 184
unverified relationships and one incomplete aggregate.

The new input-contract/style pair identifies one useful contract correction:
`_bind_markers_to_footprint_passive_candidate` only reads its
`markers_by_pin` argument, so `Mapping[str, Sequence[SchematicNoConnectMarker]]`
is more accurate than a concrete mutable `dict` annotation. The owning source
and tests are untracked working files, so preserve them pending the next
focused route change. Treat this as a consumer cleanup, not an Alphus
complaint.

A fresh install of live Alphus `main` at
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924` confirms 65 selectors versus 62 in
the pinned catalog. The same three selectors remain main-only and unready;
the current-tree `argparse-precedence` probe reports 60 informational
unassessed records and no actionable precedence finding. The environment
selector still requires explicit setting/child contracts that fit this
consumer's dynamic launches; no exact target matches the Euler matrix selector.
No additional gate is enabled. No new Alphus defect was established, and the
feedback ledger remains separate from this repository. No line-count-driven
split was made.

Receipts: `build/alphus-v0.0.3/user-requested-resniff-20261206T141329Z/` and
`build/alphus-main/live-main-catalog-20261206T141329Z/` (including the current
`argparse-precedence` trial).

## SA-01 / SA-05 / SA-08 — connector no-connect route and gate re-sniff (2026-12-06 14:41 UTC)

The connector no-connect evidence helper only reads its marker index, so its
input is now typed as `Mapping[str, Sequence[SchematicNoConnectMarker]]`.
`quality-gates.toml` maps that owner to three behavior routes: the source-bound
no-connect test, the footprint-only passive-pin test, and CLI/MCP parity for
the numeric-peer markers. This is an ownership and source/test-routing update;
no module split or size-driven change was made.

The two focused behavior and parity selections passed 13 tests with one test
deselected. Ruff check and formatting passed, Pyright reported zero
diagnostics, and `git diff --check` passed. The current policy has 183 source
owners, 326 runtime edges, and 146 test files. The added test edges have not
been run on a clean revision-matched snapshot. The current dirty-tree
source-test profile has 185 informational records: 184 unverified routes and
one incomplete aggregate, with no missing or excluded routes. Do not treat this
as clean execution evidence or assertion-quality evidence.

All twelve pinned Alphus profiles were rerun. The consumer cleanup cleared
the input-contract finding; current counts are 44 runtime-type errors, 238
Python-style errors, 53 architecture advisories, 23 complexity warnings, and
three initializer advisories. Six profiles are clear. The 44 runtime findings
still have null structured `path` and `line` fields; the existing imported
union and subclass-narrowing findings recur. These refresh existing feedback,
not new complaint IDs. The default-versus-factory guidance and general opaque
mapping coverage remain open pain points in the separate feedback ledger.

Live refs still show v0.0.3 as the newest published version tag. The pinned
catalog has 62 selectors; unchanged upstream `main` has 65, with the same
three consumer-unready selectors. No gate was enabled. The separate external
feedback ledger remains outside this checkout. Full consumer CI and exact
native KiCad were not run.

Receipt: `build/alphus-v0.0.3/typed-mapping-route-resniff-20261206T1441Z/`.

## SA-05 / SA-08 — bind connector no-connect routes to a clean revision (2026-12-06 15:00 UTC)

A synthetic `master` snapshot captured the current non-ignored working tree
without changing the shared checkout. Commit `8dc34e1901e99e7dc188087276e817c6a271c2e9`
has a clean worktree. Its isolated environment installed the snapshot with
`python -m pip install -e '.[dev]'`; no external KiCad project fixture was
selected. The snapshot contains 183 source owners, 326 runtime edges, and 146
test files in its copied quality-gate policy.

The focused marker selection ran the connector no-connect behavior test, the
footprint-only passive-pin test, and CLI/MCP marker parity: 14 tests passed.
The revision-bound evidence writer selected those three test files and
observed `design_lint_connector_no_connect_evidence.py` from each. The pinned
Alphus source-test profile reports 13 checked relationships, 313 unverified,
zero missing, and zero explicitly excluded; its aggregate is incomplete by
design because only the targeted slice ran. This qualifies all three edges
for this owner, not the other 313 relationships or assertion quality.

Receipt: `build/architecture-route-audit/connector-no-connect-clean-snapshot-20261206T1500Z/`.

## SA-01 / SA-05 — correct callable owners and visualization adapter map (2026-12-06 15:18 UTC)

The architecture map now points import diagnosis to its defining owner,
`diagnostics_import.diagnose_import_request`, while retaining
`diagnostics.py` as the project-diagnosis owner and compatibility facade. It
also distinguishes `mcp_visualization_exports.py` as a registration
coordinator from the focused layout, product, and evidence adapters; the
findings-view handler in `mcp_visualization_layout_exports.py` calls the shared
typed `build_findings_view` service.

The capability-architecture regression now follows that registration route
through the focused layout owner instead of searching the registration
coordinator for the nested handler. The operation-owner and capability tests
pass together: 29 passed. No production behavior or module ownership changed.

Receipt: `docs/ARCHITECTURE_MAP.md`; focused validation used
`tests/test_architecture_map_contracts.py` and
`tests/test_capability_architecture.py`.

## SA-05 / SA-08 — full clean route-map execution audit (2026-12-06 15:33–15:41 UTC)

A fresh synthetic `master` snapshot copied the current non-ignored working
tree (4,548 paths) and installed it with `python -m pip install -e '.[dev]'`.
The snapshot commit is
`426b679903bf0eef615c81c034de89176ae750ed`; its worktree was clean. The test
fixture was the separate public KiCad-Team-Workflow-Template checkout at
`ed89536`, used read-only. No native KiCad lane was enabled.

The current source/test policy has 183 owners, 326 declared relationships,
and 146 unique test files. All 146 files were selected in the clean run:
1,204 passed, one skipped, six failed, and 380 subtests passed. The six
failures were assertion mismatches: four design-lint catalog checks (current
active catalog 291 versus 290 documented, including the missing
`power.series_capacitor_balance_review` off-mode/baseline entry), one
DesignLintFinding schema fingerprint (`78e9eedb…` observed versus
`ca46ca0d…` expected), and one ProjectConfig schema fingerprint
(`70e51a36…` observed versus `ea37284d…` expected). The project tree contains
uncommitted feature/model changes; this audit did not edit those expectations
or adopt any project policy.

The evidence writer recorded every mapped test file and Alphus reported 326
checked relationships, zero unverified, zero missing, zero excluded, and one
complete aggregate. A relationship can be checked when its test executes and
touches the source even if an assertion in that test fails. Therefore the
route map is fully observed, but the mapped test suite remains red and the
source-test profile remains provisional. This is execution evidence only; it
does not establish assertion quality. Full CI and exact native KiCad were not
run.

Receipt: `build/architecture-route-audit/clean-full-map-20261206T153318Z/`.
The next step is to reconcile the active catalog and schema fingerprints with
their owning feature changes, rerun this exact clean mapped selection, then
continue the dependency-ranked capability/evidence-route queue. No
size-driven split was made.

## SA-05 / SA-08 — reconcile contracts and close clean mapped execution (2026-12-06 16:14 UTC)

The focused catalog, finding-evidence, and project-model architecture
selection passed 29 tests after synchronizing the active design-lint count and
baseline with the existing 291-rule catalog and updating the two schema pins
to the current `DesignLintFinding` and `ProjectConfig` contracts. The
series-capacitor rule remains `off` by default; no rule mode or project policy
changed.

A new clean synthetic `master` snapshot copied the current non-ignored tree
(4,548 paths), installed `.[dev]`, and ran all 146 unique mapped test files.
Snapshot revision: `29dbf54f9e0b698f6246917915879a46e57d9477`. Pytest reported
1,210 passed, one skipped, and 380 subtests passed. The evidence writer
completed successfully; Alphus v0.0.2 checked all 326 declared relationships,
with zero unverified, missing, or excluded and one complete aggregate. This
establishes execution coverage for the mapped files, not assertion quality.

The prior 15:33 record remains as a historical red run. This clean rerun
supersedes it after contract synchronization. No module split was made; no
full consumer CI or exact native KiCad lane was run.

Receipt: `build/architecture-route-audit/clean-full-map-contract-sync-20261206T1614Z/`.

**Next:** resume SA-01/SA-03 by selecting the next user-decision-bearing route
whose input freshness or policy/evidence boundary is not yet explicit. Keep
Alphus size candidates advisory until a route review demonstrates a cohesion
or ownership problem.

## SA-01 / SA-05 — bind power scan inputs at the theme boundary (2026-12-06 16:31–16:47 UTC)

The power candidate path now has one theme-owned `PowerCandidateScanInputs`
request in `design_lint_power_inputs.py`. It binds the observed native
`NetlistContract`, authored `PowerCandidateInputs`, reviewed connector scope,
peer-unconnected power-output observations, and netlist digest at the scan
boundary. The request freezes its collection-valued context. Candidate
aggregation constructs this request, and `scan_power_candidates` consumes it
as one argument. The legacy `power_candidates(...)` adapter still accepts its
existing arguments and builds the same request.

Power predicates remain in their current rule owners. Their typed source
records, evidence projectors, findings, report schema, rule modes, catalog, and
CLI/MCP behavior are unchanged. The execution plan records this internal route
without expanding the representative capability-map inventory. No file was
split to meet a size threshold.

The selected power candidate, source-projection, theme-input, catalog-boundary,
and capability-map suites passed 93 tests. Ruff check and format passed.
Project-wide strict Pyright reported zero errors, warnings, or informations.
Full consumer CI, the
entire mapped suite after this focused change, and exact native KiCad were not
run.

**Next:** continue the SA-01/SA-03 route audit by user-decision impact and look
for a remaining boundary where capture identity, project intent, or result
freshness is separated across theme inputs. Keep line-count advisories out of
the implementation queue unless the route review establishes a cohesion issue.

## SA-08 — Alphus v0.0.2 route re-sniff and live selector review (2026-12-06 16:48–17:00 UTC)

Five focused profiles ran after the power scan-request change. Architecture
reported 53 source-family advisories; module-role boundaries were clear;
complexity reported 23 warnings; runtime types reported 44 errors, with no
finding in the changed power input, scanner, or aggregation files; module-size
reported three initializer advisories. These counts match the 15:59 scan.
The complexity findings also match it exactly after rerunning with checkout
Ruff 0.16.1 first on PATH. An initial complexity attempt without that backend
failed and is retained separately in the build receipt.

Live Git refs confirm v0.0.2 remains at
`3435f81aff7abac7716a5780d26319e8f314d61d`, v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1`, and `main` remains at
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`. The `release/v0.1.0` branch
is not a tag and has 60 selectors, with none absent from the v0.0.2 set; it
omits `repeated-numeric-limits` and `source-test-coverage`. The prior
main-catalog comparison remains current: 65 selectors and three unready
main-only candidates. No new gate is ready to enable.

No project gate or policy changed, and no new consumer complaint ID was
established. The complaint ledger remains external to this repository.
Receipt: `build/alphus-v0.0.2/power-theme-route-resniff-20261206T1648Z/`.

## SA-01 / SA-03 — bind connector candidates to current netlist (2026-12-06 17:13 UTC)

`ConnectorCandidateInputs` and the new `ConnectorCandidateScanInputs` request
now live in `design_lint_connector_inputs.py`. The shared candidate-input
module keeps the existing import as a compatibility re-export. The request
binds the observed netlist, digest, reviewed connector references, and all
connector evidence before candidate scanning. Candidate-bundle validation and
the connector scan use the same request validation. A `COMPLETE` or
`INCOMPLETE` return-distribution report whose netlist digest differs from the
current candidate source is rejected before it can produce a connector
finding; a `BLOCKED` report may retain its prior digest and remains
non-actionable. The former split-argument scan helper is retained as an
adapter.

This closes the source mismatch left open by the prior connector-coverage
check. It does not change connector predicates, public report fields, rule
modes, or CLI/MCP behavior. The focused connector candidate/evidence,
architecture-coordinator, coverage-routing, and return-distribution selection
passed 38 tests before the documentation updates. The Alphus re-sniff after
this change is recorded separately below. Full mapped execution, consumer CI,
and exact native KiCad were not rerun for this slice; no module split was made.

## SA-08 — connector route re-sniff (2026-12-06 17:13 UTC)

The installed distribution remains Alphus v0.0.2. After the connector
source-binding change, the focused architecture, module-role, complexity,
runtime-type, and module-size profiles were rerun; no new gate was enabled and
no new complaint was established. See the focused receipt and the Alphus
quality-gate guide for profile results, upstream selector comparison, and the
external complaint-ledger status.

**Next:** continue the SA-01/SA-03 decision-ranked route audit at the next
capability whose authored intent or captured evidence can become detached from
the source identity used by its findings. Keep Alphus size/complexity
observations advisory unless route evidence demonstrates an ownership defect.

## SA-01 / SA-03 / SA-05 / SA-08 — enforce prepared candidate source parity (2026-12-06 18:45 UTC)

The prepared evaluation now requires its candidate bundle to match the request
netlist, digest, electrical-contract identity, and current component-role map.
The source-test map covers 189 owners, 335 relationships, and 148 test files.
The focused regression passed six tests; Ruff and project-configured strict
Pyright passed. No report or surface contract changed.

The final Alphus v0.0.2 re-sniff ran all twelve profiles. It reported 44
runtime-type errors, 238 Python-style errors, 53 architecture advisories, 23
complexity warnings, and three module-size initializer advisories. Six
profiles had no findings. The dirty-tree source-test profile returned 191
information records: 190 unverified, one incomplete aggregate, zero checked,
and no missing or excluded relationships. This does not establish clean
revision coverage.

The exact v0.0.2 pin remains 3435f81aff7abac7716a5780d26319e8f314d61d.
Remote v0.0.3 and main refs remain unchanged from the previous selector review;
no new gate is ready to enable. Recurring Alphus feedback is recorded in the
separate external ledger v372, with no new complaint ID. Full mapped execution,
consumer CI, and exact native KiCad were not run for this slice.

Receipt: `build/alphus-v0.0.2/architecture-active-goal-final-resniff-20261206T184557Z/`.

## SA-01 / SA-03 / SA-05 / SA-08 — bind prepared PCB candidates (2026-12-06 19:36 UTC)

Prepared evaluation admission now verifies that the PCB candidate group matches
its normalized coverage, resolved report coverage, current policy map, coach
project kind, and direct DRC candidate tuples. The focused regressions cover
project-scope, coverage, and candidate drift. The PCB architecture tests now
assert the actual ownership path across shared candidate assembly and PCB
preparation. The focused selection passed 38 tests; Ruff, formatting, strict
Pyright, and diff checks passed.

The source-test map has 194 owners, 348 runtime relationships, and 152 mapped
tests. All twelve Alphus v0.0.2 profiles completed with the same established
findings: 44 runtime-type errors, 238 Python-style errors, 53 architecture
advisories, 23 complexity warnings, and three initializer advisories. Dirty
source-test coverage returned 196 informational findings (195 unverified, one
incomplete aggregate, zero checked, missing, or excluded). This is not
revision-bound coverage. Live v0.0.2, v0.0.3, and main refs are unchanged; no
new gate is ready to enable. The separate complaint ledger is v374.

Receipt: build/alphus-v0.0.2/pcb-candidate-projection-final-resniff-20261206T193621Z/.

**Next:** continue auditing the candidate and evidence routes by decision
impact. Keep quality observations advisory until a concrete ownership or
source-bound contract failure is identified.

## SA-01 / SA-03 / SA-05 / SA-08 — policy candidate projection checkpoint (2026-12-06 20:10 UTC)

Prepared policy maps and mode-derived candidate switches are now validated at
their capability input owners. The focused selection passed 31 tests; Ruff and
formatting passed, and targeted strict Pyright reported zero diagnostics. The
source/test policy maps 197 owners, 354 relationships, and 153 test files.

The full pinned Alphus v0.0.2 re-sniff completed all twelve profiles. The
existing 44 runtime-type errors, 238 Python-style errors, 53 architecture
advisories, 23 complexity warnings, and three module-size initializer
advisories remain. Live v0.0.3 has 62 selectors, the same as the pinned
catalog; current `main` has 65, with three main-only candidates not ready for
consumer enablement. Existing feedback is carried in external ledger v375.

Receipt: `build/alphus-v0.0.2/prepared-policy-projection-final-resniff-20261206T2013Z/`.

## SA-01 / SA-03 / SA-05 / SA-08 — normalized coverage projection checkpoint (2026-12-06 20:32 UTC)

Prepared candidate coverage is now checked against normalized report coverage
at each capability owner before scanner execution. The focused selection passed
47 tests, Ruff and formatting passed, and targeted strict Pyright reported zero
diagnostics. Source/test policy totals are 201 owners, 358 relationships, and
153 mapped test files.

The final pinned Alphus v0.0.2 scan completed twelve configured profiles. It
returned 44 runtime-type errors, 238 Python-style errors, 53 architecture
advisories, 23 complexity warnings, and three initializer advisories. Dirty
source-test coverage is informational: 202 unverified relationships and one
incomplete aggregate. No new gate is ready to enable; the v0.0.3 tag catalog
remains at 62 selectors, while current main has three additional main-only
selectors. Recurring pain points are recorded in external ledger v376.

Receipt: `build/alphus-v0.0.2/prepared-resolved-coverage-final-resniff-20261206T2032Z/`.

**Next:** bind the schematic-geometry scan and derived no-connect markers to
the request's admitted source and normalized coverage.

## SA-01 / SA-03 / SA-05 / SA-08 — schematic geometry projection checkpoint (2026-12-06 20:59 UTC)

Prepared evaluation now checks that candidate geometry is the request's scan
and that connector no-connect markers match the canonical source-bound
projection against normalized geometry coverage. The focused selection passed
19 tests; Ruff and formatting passed; strict Pyright reported zero diagnostics
with the configured project and venv interpreter. No module split or public
surface change was needed.

The final pinned Alphus v0.0.2 re-sniff completed all twelve profiles. A v0.0.3
tag comparison on the same checkout produced identical findings. Current `main`
adds three untagged selectors, but none is ready to enable: a broad
`argparse-precedence` trial returned 60 informational unassessed findings,
`environment-boundary` requires an explicit exact source-to-child contract,
and no configured ZYX Euler matrix exists in this consumer. Existing complaint
IDs are carried in external ledger v377; no new complaint ID or upstream
contact was made.

Receipts: `build/alphus-v0.0.2/geometry-source-binding-final-resniff-20261206T205833Z/`
and `build/alphus-v0.0.3/geometry-source-binding-final-resniff-20261206T205833Z/`.

**Next:** trace peer evidence from request admission through candidate
construction and emitted finding evidence.

## SA-01 / SA-03 / SA-05 / SA-08 — bind prepared peer scans to admitted source (2026-12-06 21:33 UTC)

The prepared evaluation now verifies peer evidence against the netlist and
contexts admitted by the request. It checks the evidence digest, recomputes
canonical digital, USB, serial, I2C, and CAN coverage, and reconstructs the peer
scan bundle before candidate translation. This catches both stale coverage and
scan substitution when an object is replaced while keeping the same digest.
The peer evidence owner and regression route already existed in the
source/test map, so `quality-gates.toml` did not need another relationship.

The focused mapped selection passed 43 tests; Ruff and strict Pyright passed.
The twelve-profile v0.0.2 scan retained the established finding counts. The
source/test profile remains informational on this dirty checkout (202
unverified relationships and one incomplete aggregate). The exact dependency
pin and upstream refs were refreshed; no additional gate is ready for consumer
enablement. Full consumer CI and exact native KiCad were not run for this slice.

Receipt: `build/alphus-v0.0.2/peer-evidence-source-route-resniff-20261206T2133Z/`.

**Next:** trace peer candidate construction into finding evidence and the
report validator, preserving the source and coverage basis through each step.

## SA-01 / SA-05 — bind peer coverage through report assembly (2026-12-06)

The report-input builder now verifies candidate-stage peer coverage against
the admitted peer scans, current rule modes, and typed peer candidate
identities. It rebuilds the expected digital-voltage, connector/component pin,
USB, serial, I2C, SPI, CAN, and RS-485 summaries before both normal and blocked
report assembly. The regression substitutes a model-valid digital summary
while retaining its original netlist digest and confirms the report boundary
rejects it. The source/test map now links the candidate coverage owner and
report-input adapter to that regression. No report schema or surface changed;
no module split was made.

The focused peer/report selection passed 121 tests. Ruff and formatting passed;
strict Pyright reported zero diagnostics, the route document passed Rumdl, and
`git diff --check` passed. The twelve-profile Alphus v0.0.2 re-sniff matched
the established totals: 44 runtime-type errors, 238 Python-style errors, 53
source-family advisories, 23 complexity warnings, and three initializer
advisories. Source/test coverage remains informational on this dirty checkout
(206 unverified and one incomplete record). A transient runtime-types finding
from an `isinstance` probe was removed by retaining the scanner's typed peer
candidate subset. No new gate is ready to enable. Full consumer CI and exact
native KiCad were not run.

Receipt: `build/alphus-v0.0.2/peer-coverage-report-assembly-resniff-20261206T2228Z/`.

**Next:** trace serialized report output through CLI, MCP, and text rendering.
The source-bound scan check ends at assembly because restored reports do not
retain native peer scans; verify that downstream surfaces preserve the typed
coverage and findings without reinterpreting them.

## SA-01 / SA-05 — preserve report meaning through CLI, MCP, and text

The CLI JSON path serializes the shared DesignLintReport. MCP inspection
returns the same model as structured content from the shared workflow. The
parity harness validates both surfaces as that type and compares all semantic
fields, normalizing only per-run PCB geometry output IDs. The human renderer
uses the same report object and retains each finding's disposition, rule,
subject, evidence, and reason. It previously omitted the typed finding mode;
the text now shows mode beside disposition. The existing CLI/MCP parity test
asserts that route and the tool-surface catalog describes the output contract.

The source/test map now links the renderer to that parity regression. The
focused test passed; Ruff, formatting, and strict Pyright for the touched
renderer and parity code passed. The full Alphus v0.0.2 scan found no new
runtime-type or Python-style diagnostics. It did refresh the existing APL-KT-003
message-stability concern: all 53 source-family advisory identities stayed
the same while their messages changed with a 39-byte shared parse-budget shift.
No new complaint ID or gate was justified.

**Next:** trace a saved DesignLintReport through restore, validation, and
reconciliation. Separate fields whose source evidence can still be validated
from native scan inputs that the serialized schema does not retain.

## SA-01 / SA-05 — bound saved-report restoration across CLI and MCP

The saved-report route now uses one typed parser and one 10 MiB input limit for
both adapters. The CLI resolves its baseline through the portable project path
contract, performs a bounded read, and validates the baseline before starting
the native inspection. MCP applies the same parser before its inspection. This
removes the prior mismatch where CLI could read an unbounded baseline and did
so after paying for a scan.

The reconciliation result now carries schema-v4 `evidence_changes`: each
changed report field has a constrained field name and baseline/current SHA-256
values bound by the overall report hashes. PCB component-inventory hashes use
the same run-path normalization as the comparison. This gives CLI and MCP
consumers a compact typed index into the reports while preserving the separate
native evidence boundary; it does not duplicate large coverage payloads.

Focused CLI, shared-workflow, source-map, and CLI/MCP parity regressions passed;
Ruff and interpreter-aware strict Pyright passed. Full CI and native KiCad were
not run for this slice.

**Next:** examine how consumers retrieve the raw current typed report after
reconciliation and whether other report consumers need the same field-digest
index. Keep exact source and report identities visible through readback.

## SA-01 / SA-05 — choose the reconciliation readback contract (2026-12-07)

The current shared workflow inspects the project, builds a reconciliation
report with `current_report_sha256` and per-field digests, then drops the exact
current `DesignLintReport`. The CLI prints only the compact reconciliation
result. MCP returns the same compact result. Re-running inspection cannot
prove that it reproduced the report named by the prior digest, especially
when a report includes run-specific native evidence paths.

Keep the existing compact response as the default. Add an explicit JSON
readback projection that returns both the reconciliation and the exact
in-memory current report from that operation. The CLI can opt in with a flag;
MCP should expose a separate read-only tool so the existing tool schema and
result type remain stable. Both adapters must call one shared typed builder.
The envelope must validate the current report's canonical report digest,
current source and policy identities, and each `evidence_changes` current
digest against the nested report. It must not write a receipt or trigger a
second inspection.

This digest index remains specific to design-lint reconciliation. Verification
history already models its own domain transitions and source identities; no
shared generic digest-index service is justified by current consumers. The
implementation tranche should add the response model and builder, update the
CLI/MCP surface catalog and capability relationships, and cover default and
opt-in parity plus tampered-identity rejection. This is a route-contract
change, not a module-size split.

**Implemented:** the shared readback model and builder now return the exact
current report from the one inspection, with canonical report, source, policy,
and changed-field digest checks. The CLI opts in with
`--include-current-report --format json`; MCP exposes the separate read-only
`reconcile_design_lint_with_current_report` tool. Surface and source-test maps
record the route. The compact CLI/MCP result remains unchanged by default.

## Active execution checkpoint — 2026-12-07 01:14 UTC

The reconciliation readback and the CAN peer-reference typed projection are
implemented and focused-validated. The next route review follows another
theme-owned source record through report projection, checking which context the
generic report boundary preserves and keeping the existing serialized contract
stable. Alphus v0.0.2 was re-sniffed across all twelve configured profiles; no
new gate is ready to enable. Complaint evidence remains in external bundle v385.

## Active execution checkpoint — typed mapped-current evidence (2026-12-07 01:37 UTC)

The mapped LED-current report now has a local field contract and explicit
serializer, with its source/test relationship and evidence markers recorded.
Next, audit the project-required PCB fitted-reference mismatch and blocked
projections because they join authored requirements, native receipts, and
variant coverage. Preserve the current report wire shape.

## Active execution checkpoint — typed PCB required-fit report states (2026-12-07 01:51 UTC)

The PCB required-fitted-reference mismatch and blocked projections now have
separate typed report contracts, explicit serializers, and mapped tests for
base, variant, and blocked states. Continue at the return-distribution report
projection, retaining source/coverage identity and current wire semantics.

## Active execution checkpoint — connector peer-pin report source rows (2026-12-07 13:20 UTC)

Schema 24 now requires typed source rows for connector peer-pin assignment
outliers and restores their complete finding projection. Schema 23 remains
readable with count-only compatibility for that route. The focused report,
connector, and architecture selection passed 186 tests; Ruff check/format and
strict project Pyright passed. The corrected Alphus v0.0.2 scan completed all
twelve profiles. It refreshes APL-KT-002, APL-KT-018, and APL-KT-030 without a
new complaint ID; no newly released gate is ready to enable. The cumulative
feedback bundle is v398 and remains outside this repository.

Next, rank the remaining count-only report routes by whether retained typed
evidence reconstructs a concrete reviewer decision and whether the evidence
and policy owners are already distinct. Choose the next slice from that route
review; keep module movement separate from evidence-contract work.

## Active execution checkpoint — repeated connector-function report route (2026-12-07 15:31 UTC)

The repeated connector-function report now retains exact grouped assignments,
native per-pin symbol functions, and project-reviewed return pins. Schema 27
requires the source rows and verifies the complete reconstructed finding;
schema 26 remains count-compatible. The focused report, connector, and
architecture selection passed 45 tests; Ruff and strict Pyright passed. The
final pinned Alphus scan completed all twelve profiles, found no new
release-backed gate, and returned to the previous 56 runtime-type findings
after a typed `match` replaced the added filter. The separate complaint bundle
is v401 with APL-KT-037 follow-up evidence; no new complaint ID was opened.

Continue the route-ranked review of remaining count-only reports. For each
candidate, identify the reviewer decision, the source facts needed to
reconstruct it, the policy owner, and whether CLI/MCP surfaces reuse one typed
service. Keep the next change narrow and defer file movement until the route
shows an ownership boundary that needs it.

## Active execution checkpoint — schematic geometry report-count reconciliation (2026-12-07 19:24 UTC)

The report boundary now binds the scanned schematic-geometry candidate total
to serialized findings for the closed geometry-rule set, while preserving the
disabled-scan count semantics. Source identity remains bound to the schematic
tree and native netlist; no report schema or policy change was needed. The
focused selection passed 29 tests, Ruff passed, and scoped strict Pyright
reported zero diagnostics. The twelve-profile Alphus v0.0.2 re-sniff found no
new released gate to enable. Continue by selecting the next route where the
serialized report still loses decision-bearing source facts, before moving any
modules.

## Active execution checkpoint — mapped power-path finding source route (2026-12-08)

Schema 37 now retains typed mapped power-path mismatch rows with map and
netlist identities and authored requirement count. Saved reports replay
through the live candidate projector, and validation checks the complete
finding projection. Empty configured scans, unconfigured scans, blocked
unbound runs, and schema-36 compatibility have explicit regressions. The
focused route and architecture selection passed 54 tests; Ruff check/format
passed; project-configured strict Pyright returned zero diagnostics using the
project interpreter. Full consumer CI and exact native KiCad were not run.

Next, rank report routes by what reviewer decision is lost, the source facts
needed to reconstruct it, the owning policy, and the consumers of that route.
Keep hierarchy changes tied to a demonstrated ownership conflict.

## Active execution checkpoint — connector return-distribution report replay (2026-12-08)

The saved return-distribution report now reuses the live candidate builder and
validates the full finding projection, including subject, message, evidence,
and fingerprint. The route retains exact profile uniqueness and remains
separate from policy mode/disposition validation. The report schema is
unchanged. The focused connector/report selection passed 69 tests, Ruff passed,
and project-configured strict Pyright reported zero diagnostics.

Next, rank remaining report routes by the reviewer decision that cannot be
reconstructed, available source identities, policy owner, and consumers.
Continue with the evidence route before considering structural changes.

## Active execution checkpoint — component-peer unconnected-pin replay (2026-12-08)

Schema 38 now retains source rows for the four unconnected component-peer rule
families and replays each saved finding through the same builder used by live
scanning. The 197-test report and architecture selection passed after updating
current-schema expectations; Ruff and strict Pyright are in the final check.
The source/test map records the new replay regression against its eleven
owners. The shared architecture-interface suite also reports an unrelated
existing 580-line `connector_peer_pin_models.py` size assertion; this route
does not change that file or split modules to satisfy a line threshold.

Next, continue the evidence-ranked report inventory. Select the next concrete
decision loss after tracing its source identity, canonical projector, policy
owner, serialized contract, and CLI/MCP consumers. Keep behavior, evidence,
and policy ownership explicit; move files only when the route proves a real
responsibility conflict.

### Alphus and report-route closeout — 2026-12-08 02:34 UTC

The final v0.0.2 re-sniff after the component-peer unconnected-pin route and
dispatcher-test correction completed all twelve profile plans and runs. The
corrected runtime-types result is back at 54 with no normalized finding
identity changes; no released gate was added or enabled. The separate
`alphus-feedback` bundle v408 records the transient consumer finding and its
correction under APL-KT-002. APL-KT-016 and APL-KT-033 remain separate,
unresolved feedback requests.

The report and architecture selection passed 183 tests; Ruff and strict
project Pyright passed with zero diagnostics. Continue ranking serialized
report routes by decision-bearing source facts, evidence identity, policy
owner, and CLI/MCP consumers. Keep this backlog evidence-led and defer
structural movement until a real ownership conflict is demonstrated.

## Active execution checkpoint — mapped power-sequence report replay (2026-12-08 04:05 UTC)

Schema 40 preserves mapped power-sequence source observations so saved reports
can replay each finding's subject, message, evidence, and fingerprint through
the live candidate projector. The route retains authored map identity and the
exact netlist identity, keeps schema 39 readable, and preserves blocked and
empty-scan behavior. Source capture, replay, validation, and power-domain
dispatch have named owners; no file was split to satisfy line size.

The focused report and architecture selection passed 237 tests. Targeted Ruff
and project-configured strict Pyright passed. The pinned Alphus v0.0.2 scan
completed all twelve plans and runs; its source/test evidence remains
unverified on the dirty checkout. Live branch/tag refs match the prior review,
and no newly released gate is available.

Next: choose the next report route from the reviewer decision lost, replayable
source facts, policy owner, serialized fields, and consumers. Keep architecture
changes tied to that route evidence.

## Active execution checkpoint — signal-divider report replay (2026-12-08 05:32 UTC)

Schema 42 now replays saved signal-divider findings through the live candidate
owner, validating rule, subject, message, evidence, and fingerprint. Schema 41
and earlier retain the evidence-only compatibility route. The report routing
guide and backlog record the owner boundary and version semantics.

The focused report and architecture selection passed 201 tests. Ruff check and
format passed, and project-configured strict Pyright reported zero diagnostics.
The full pinned Alphus v0.0.2 scan completed all twelve profiles; its finding
identities match the prior scan for runtime-types and Python style, and no new
released gate was ready to enable. The separate complaint bundle is v413.

Next, rank RC-filter and crystal report routes by decision-bearing facts,
replayability, policy ownership, and consumers. Continue data-route work before
module movement or size-driven splits.

## Active execution checkpoint — RC-filter and crystal report replay (2026-12-08 06:05 UTC)

Schema 43 now replays saved RC-filter and crystal-network findings through the
same candidate builders used by live scans. The focused owner validators check
rule, subject, message, complete evidence, and fingerprint, while schema 42
and earlier retain evidence-only compatibility. Report schema version travels
through the typed finding context; the evidence coordinator remains at its
502-line ceiling. No module movement or size-driven split was introduced.

The focused report and architecture selection passed 37 tests. Ruff check and
format passed, and project-configured strict Pyright reported zero diagnostics.
The pinned Alphus v0.0.2 scan completed twelve profile plans and runs. Diagnostic
identities are unchanged, and no newly released gate is ready to enable. Source
test coverage remains informational while the checkout is dirty. Full consumer
CI and exact native KiCad were not run.

Next, rank the remaining report routes by decision-bearing facts, replayability,
policy ownership, and consumers before selecting another architecture change.

## Active execution checkpoint — PCB inventory report replay (schema 44, 2026-12-08)

Schema 44 now rebuilds six PCB inventory finding families from the retained
typed coverage report using the live candidate aggregate. Exact report
reconciliation checks rule, subject, message, evidence, and fingerprint.
Schema 43 and earlier keep the prior count-only compatibility behavior;
incomplete scans still skip replay, and blocked complete reports replay their
blocked candidates. The source-bound coordinator keeps source/netlist identity
validation and delegates domain reconciliation. No files were moved for a line
limit and no report fields or electrical/policy meanings changed.

The focused PCB, report, and architecture selection passed 88 tests; the
current-schema report callers passed 160 tests. Ruff check, formatting, scoped
strict Pyright (zero diagnostics), and `git diff --check` passed. The separate
module-size architecture test reports two unchanged connector peer modules
without recorded ceilings; that unrelated failure remains outside this route.

All twelve pinned Alphus profile plans and runs emitted valid JSON. Runtime
types remain at 54, Python style at 237, complexity at 23, and module-size at
three initializer advisories; diagnostic rows exactly match the prior scan for
those four profiles. Source/test coverage is informational only on this dirty
checkout. Live remote refs show v0.0.3 remains the latest release; the current
v0.0.2 and v0.0.3 catalogs each have 62 selectors, while main has the same
three untagged candidates as the prior scan. No new released gate is available
to enable. Full consumer CI and exact native KiCad were not run.

Next: continue ranking saved-report routes by reviewer decision facts lost,
source replayability, policy owner, and actual consumers before selecting the
next change. Keep the complaint ledger in the separate `alphus-feedback`
workspace.

## Active execution checkpoint — RF antenna report replay (schema 45, 2026-12-08)

Schema 45 now replays RF module antenna findings from their retained coverage
entries using the live PCB requirement candidate builder. The focused report
owner checks rule, subject, message, complete evidence, and fingerprint.
Schema 44 and earlier keep the prior source-identity validation; incomplete
finding collections continue to skip replay. No serialized fields, electrical
predicates, policy dispositions, or approval meanings changed.

The Alphus dependency is pinned to v0.0.2's exact tag commit and the installed
environment confirms that release. A fresh run completed all twelve configured
profile plans and scans. Diagnostic identities match the previous checkpoint;
the released catalogs remain at 62 selectors, and the unchanged upstream main
catalog has three extra untagged candidates. None is a new release-backed gate
to enable. Opaque-mapping coverage and public morphology remain open feedback
points in the external ledger.

Next: resume the ranked source-to-report route review, favoring saved facts that
already have a canonical evaluator and reviewer-visible impact. Continue to
avoid size-driven module movement.

## Active execution checkpoint — connector footprint-peer replay (schema 46, 2026-12-08)

Schema 46 now retains and exactly replays generic footprint-peer divergence
and all-open candidates from typed native assignment rows. The model and report
adapter have footprint-specific owners; the report validator compares the live
candidate projection with saved findings. Schema 45 and earlier retain their
prior compatibility path. Generic open-outlier and named peer families remain
outside the new source-row contract.

The source/test map now covers the new model, live adapter, coverage assembly,
candidate projection, and validation owner through the focused report replay
and architecture suites. No electrical rule, policy disposition, or approval
meaning changed. No line-count-driven split was performed.

Next: rank the remaining report paths by decision-bearing source facts,
existing evaluator reuse, and reviewer impact; select the next retained-source
route without turning module size into the architecture backlog.

Validation: the focused report and architecture selection passed 22 tests.
Ruff check/format passed, and project-configured strict Pyright reported zero
diagnostics. All twelve pinned Alphus profile plans and runs completed with
valid JSON. Runtime-types decreased from 54 to 52 with no new diagnostic
identity; Python-style remains 237. Source/test coverage is informational only
on this dirty checkout. Live release refs show no newer SemVer tag and no new
released gate to enable. Full consumer CI and exact native KiCad were not run.

## Active execution checkpoint — connector footprint-peer open-outlier replay (schema 47)

Schema 47 now retains and exactly replays generic footprint-peer open-outlier
candidates from typed peer assignments, including the native electrical type
needed by the existing candidate builder. The generic count is separated from
the aggregate that also contains named findings. Schema 46 preserves its prior
count-only behavior for this family and continues exact replay for divergence
and all-open.

The focused report and architecture selection passed 56 tests. Ruff check and
format passed, and project-configured strict Pyright reported zero diagnostics.
The source/test relationship now covers the required compatibility export:
372 owners, 1,029 edges, and 286 test files. No electrical predicate or
approval meaning changed, and no line-count-driven split was made.

The pinned v0.0.2 run completed all twelve plans and runs with valid JSON.
Runtime-types remains at 52 and Python-style at 237 with matching identities;
architecture candidates remain 54. The footprint coverage complexity warning
dropped from 39 to 36 while the profile remains at 23 warnings. Source/test
coverage has 384 informational rows (383 unverified, one incomplete aggregate)
on this dirty checkout.

Live refs confirm v0.0.2 at `3435f81aff7abac7716a5780d26319e8f314d61d`,
v0.0.3 at `997e4641c25339dcf31a510c3122aa50f8309ef1`, and `main` at
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`. The released catalogs have 62
selectors each; `main` has three additional untagged candidates. A stale local
v0.0.3 tag points to the old `test-layout` candidate, which is absent from the
live release and current `main`; no newly released gate is ready to enable.
The complaint ledger remains separate in `alphus-feedback`.

## Active checkpoint — connector footprint open-outlier replay (schema 48, 2026-12-08 09:30 UTC)

Schema 48 retains typed source rows for all seven named connector footprint
open-outlier rules. The report validator rebuilds candidates through the shared
live evidence projection and checks rule, subject, message, evidence, and
fingerprint. Schema 47 remains readable without these rows. Predicates,
dispositions, and electrical approval meaning are unchanged; no module was
split to meet a line target.

The focused report and owner selection passed 26 tests with two unrelated
pre-existing model-registry/line-ceiling cases excluded. Running those two cases
directly confirms their existing failures: a missing legacy
`ConnectorFootprintPeerAssignmentSource` export and a 519-line peer source-model
module. Neither is part of the new named report owner; `hwrepo/models.py`
remains shrink-only. Ruff check passed. Strict Pyright and final diff validation
are recorded in the validation receipt.

The pinned Alphus v0.0.2 run completed all twelve profile plans and runs with
valid JSON. Runtime-types (52) and Python-style (237) findings have unchanged
semantic identities. Architecture candidates remain 54 families; the named
footprint family inventory rose from 11 to 14 logical units as expected from
the new owners. Complexity remains 23 and module-size has three initializer
advisories, with no physical module-size finding. Source/test coverage reports
388 informational rows (387 unverified, one incomplete), with 376 owners,
1,048 edges, and 289 unique test files; all are freshness-limited by this dirty
checkout.

Fresh remote refs still identify v0.0.3 as the latest SemVer tag; the GitHub
Releases page has no formal release entries. v0.0.2 and v0.0.3 each expose 62
selectors, while current main exposes 65 with the same three untagged
candidates. No newly tagged gate is ready to enable. Prior consumer-fit probes
remain current because the upstream refs are unchanged. The v419
complaint ledger remains outside this repository. Full consumer CI and exact
native KiCad were not run.

## Active checkpoint — component power-input report replay (schema 49, 2026-12-08 10:40 UTC)

Schema 49 now preserves typed source rows for the three named component
power-input rules: assignment divergence, mixed open assignment, and all-open
assignment. Rows retain peer identity basis and members, component metadata,
native `power_in` type, each peer pin's original function text, and its exact
zero-or-one net assignment. The saved-report validator replays each row through
the same candidate projection as a live scan. Schema 48 remains readable
without these rows. Predicates, candidate wording, dispositions, and electrical
approval meaning did not change; no module was split for line count.

The focused report, architecture, and quality-gate-catalog selection passed 31
tests. Ruff check and format passed, and full project strict Pyright reported
zero diagnostics. A transient complexity warning from the new coverage branch
was removed by placing named-row validation in the named power-input report
owner; the final complexity inventory is unchanged at 23 warnings.

The pinned Alphus v0.0.2 run completed all twelve plans and runs with valid
JSON. Runtime-types remains at 52 and Python-style at 237 with unchanged
diagnostic identities; six profiles remain clear. Architecture candidates
remain at 54 families, while the component, component-peer-pin, and
design-lint-report family inventories grew by three, one, and one units.
Complexity remains at 23; module-size remains at three initializer advisories.
Source/test coverage reports 393 informational rows (392 unverified, one
incomplete) across 381 owners, 1,065 edges, and 290 unique test files. The
2,124-row dirty worktree makes revision-matched coverage unverifiable.

Fresh refs still show v0.0.2 at `3435f81aff7abac7716a5780d26319e8f314d61d`,
v0.0.3 at `997e4641c25339dcf31a510c3122aa50f8309ef1`, and main at
`8dd8d8e5285b538f6bfdaf8b824c341fd2513924`. The tagged catalogs have 62
selectors each; main has the same three additional untagged candidates. No new
tagged gate is ready to enable. Existing Alphus complaint evidence was
refreshed in external bundle v420; no new complaint ID or upstream contact was
made.

Next: continue the count-only report-route inventory, selecting the next
decision-bearing source route by lost reviewer facts, replayability, ownership,
and consuming surfaces. Keep module moves tied to capability ownership rather
than line ceilings.

## Active checkpoint — connector PART_ID peer replay (schema 50)

Schema 50 preserves the source rows needed to replay connector PART_ID peer
coverage. Typed rows retain native identity, component metadata, complete pin
inventories, observed pin metadata and assignments, and reviewed partition
scope. The live scan and saved-report validator use the same coverage
projection. Schema 49 remains readable; schema 50 requires the new source
collection. Predicates, policy dispositions, and electrical approval meaning
are unchanged. No module was split for line count.

Validation recorded for this checkpoint: the focused report/owner selection
passed 95 tests; Ruff check and format passed; strict Pyright reported zero
diagnostics. The final twelve-profile Alphus run reports 52 runtime-type and
237 Python-style findings with unchanged identities, 54 architecture-family
advisories, 22 complexity warnings, and three initializer-only module-size
advisories. Source/test coverage has 399 informational rows across 387 owners,
1,079 edges, and 293 test files; the dirty checkout prevents revision-matched
coverage claims. Full consumer CI and exact native KiCad were not run.

The source-family analysis budget is explicitly 12 MiB, enough to parse the
current 8,403,054-byte selected inventory. A previous 8 MiB run reproducibly
omitted two files and did not name them; the final run has no incomplete-scan
finding. This path-reporting limitation is recorded as provisional APL-KT-035
in the external v421 feedback ledger. Fresh v0.0.2/v0.0.3 catalogs still have
62 selectors each, and current main has the same three untagged candidates;
there is no new released gate to enable. Next, continue the route inventory by
reviewer decision loss, source replayability, policy ownership, and consumers.

## Active checkpoint — generic component-peer open replay (schema 51)

Schema 51 now retains and replays the source facts behind generic component
all-open and mixed-open findings. Each row holds peer identity and component
metadata, original target-pin functions and exact assignments, and separate
shared-anchor facts. Typed row validation checks the rule-specific assignment
pattern; report replay reconstructs the same candidate projection used by live
scans. Current-schema rows are required even when empty, and schema 50 remains
readable. Predicates, default-off modes, candidate wording, and electrical
approval meaning are unchanged. No module was split for line count.

The focused report and architecture selection passed 25 tests, and the catalog
integrity/quality-gate selection passed 23 tests. Ruff passed for edited Python
owners and suites; full project strict Pyright reported 0 diagnostics. The
final twelve-profile Alphus v0.0.2 scan emitted valid JSON throughout:
runtime-types 52, Python-style 237, architecture 54 families, complexity 22,
module-size 3 initializer advisories, and source/test coverage 405 informational
rows (404 unverified, one incomplete). Normalized diagnostic identities match
the v422 baseline. Fresh refs remain at v0.0.3 `997e4641` and main `8dd8d8e`;
the tagged catalogs still have 62 selectors each and main has 65 with no new
release-backed gate to enable. Full consumer CI and exact native KiCad were not
run.

Next: continue the count-only report-route inventory. Rank remaining candidates
by reviewer decision facts lost, saved-source replayability, capability owner,
and CLI/MCP/report consumers. Keep changes tied to ownership and source-route
clarity rather than line-count targets.

## Active execution checkpoint — mapped oscillator output-path replay (schema 52)

Schema 52 retains the authored oscillator path map and typed mismatch rows in
`oscillator_output_path_candidate_source_scan`. The report route binds the map
digest, requirement count, mapped run, and report netlist identity, then rebuilds
findings through the live oscillator candidate owner and compares the complete
projection. Configured empty scans and blocked scans without a netlist digest
have explicit behavior; unconfigured checks retain no source scan. Schema 51
remains compatible. Predicate, wording, disposition, and approval semantics are
unchanged. The new report route stays within the existing no-growth ceiling for
`design_lint_report_models.py`; no size-driven module split was made.

The 324-test report/architecture/catalog selection passed, and the final
report/architecture/validator/catalog selection passed 23 tests. Ruff check/format passed
and strict Pyright reported zero diagnostics. The twelve-profile v0.0.2
re-sniff emitted valid JSON for every plan and run. It reports 55 runtime-type
and 241 Python-style findings, including one new route-local imported-union
finding and additional findings in the separately dirty
`electrical_contract_consistency.py`. The rest of the principal counts are 54
architecture families, 22 complexity warnings, three initializer advisories,
and 409 source/test information rows (408 unverified, one incomplete). This
dirty checkout does not establish revision-matched test execution.

The dependency was already pinned to the v0.0.2 tag commit and the installed
distribution matches. Fresh remote refs still show v0.0.3 as the newest tag;
the released catalogs have no new selectors to enable. The imported-union
finding refreshes existing external complaints APL-KT-018/-030; no new
complaint ID was opened. Full consumer CI and exact native KiCad were not run.

## Current-HEAD gate checkpoint — contract consistency commits (schema 52)

The branch advanced to `32266901245dcbc064725c0631f777afef79be1c`
(`Check grounding and power map consistency`) while v425 was being packaged. A full twelve-profile
Alphus v0.0.2 re-sniff now matches this HEAD; every plan and run emitted valid JSON. Results remain
56 runtime-type errors, 242 Python-style errors, three input-contract warnings, 54 architecture
advisories, 22 complexity warnings, three initializer advisories, and 409 source/test information
rows (408 unverified, one incomplete). The other five profiles are clear; this 2,153-row dirty
checkout does not establish revision-matched test execution.

The oscillator adapter's explicit imported union still triggers APL-KT-018/-030. The current
`electrical_contract_consistency.py` has three runtime-type, five concrete-input, and three
input-contract findings. Keep those as consumer code review items, then inspect intended mutable
versus read-only contracts before routing type changes. No line split follows from these findings.

The project-prescribed strict Pyright invocation reports zero diagnostics across 1,567 files. The
focused 23-test schema-52/catalog selection passed before the contract consistency commits; no tests
or full CI were run against HEAD `3226690`. The v0.0.2 pin remains correct; v0.0.3 is still the
newest tag and no new released selector is available. Raw scan and Pyright receipts are in
`build/alphus-v0.0.2/schema52-current-head-resniff-20261208T1344Z/`.

Next, continue the saved-report inventory by checking which source facts are actually serialized and
which decision-bearing projections are replayed. Review the new consistency owner against caller
mutation and mapping expectations before routing any type changes; do not infer a remaining
data-route gap from a finding-count field alone.

## Active execution checkpoint — mapped LED current source replay (schema 53)

The count-only mapped LED execution retained digests and counts, while its live
candidate retained the exact authored map and normalized `NetlistContract`.
Schema 53 now serializes those inputs and replays the canonical LED candidate
service before accepting saved findings. Schema 52 remains readable. Empty,
unconfigured, and blocked report routes preserve their distinct source states.
The policy stays review-only; predicates, candidate wording, disposition, and
electrical approval semantics did not change.

The new source model, capture/replay adapter, and report validator have named
owners and source/test relationships in `quality-gates.toml`. Full-netlist
retention is a deliberate first contract for exact replay and may increase
report size. Put source-slice compaction in the architecture backlog only after
all fields read by the LED evaluator can be routed and replayed. No size-driven
module split was made. The shared source-bound dispatcher is 509 lines in this
dirty checkout; its exact no-growth ceiling is recorded while route ownership
work continues. Do not split it until a behavior boundary has been selected.

Next, resume the route inventory by comparing decision-bearing inputs lost at
each saved-report boundary, with route ownership and CLI/MCP/report consumers
recorded before selecting another change.

## Active execution checkpoint — electrical consistency assignment contracts (2026-12-08)

The grounding/power/rating consistency owner no longer passes positional
pin/net tuples or mutable maps between helpers. Frozen named assignment records
retain pin, net, and rating provenance; optional source alternatives retain
their group and rail together. Builders own their temporary mutation and
return immutable `Mapping` views. The source/test relationship in
`quality-gates.toml` now includes an architecture guard for those contracts.

Validation on HEAD `9c44e3450819aacc14e0ae248011c6ae7e359f70`: 154 focused
tests passed; Ruff check/format passed; project-aware Pyright reported zero
diagnostics across 1,570 files. No report schema or electrical policy changed,
and the owner was not split by line count.

Next, resume the source-route inventory by reviewer decision facts lost,
replayability, capability ownership, and every CLI/MCP/report consumer. Do not
choose a route from a count-only field without checking its serialized source
and current validator.

## Active execution checkpoint — mapped USB data-path report replay (schema 54)

The mapped USB rule now retains its authored map, exact normalized netlist,
source identities, and requirement count on its typed execution row. Saved reports
replay through the live candidate service and verify the full finding projection.
Schema 53 remains readable, and configured-empty, unconfigured, and
blocked-with-observation routes remain distinct. The shared evidence validator
continues to dispatch; generic mapped-run checks now have a focused owner. The
source/test map and focused marker registries cover the route. Validation and the
current Alphus re-sniff are the next completion checks.

## Active execution checkpoint — schema-54 USB route and pinned Alphus re-sniff (2026-12-08 16:38 UTC)

Schema 54 retains the mapped USB data-path rule's authored map, normalized
netlist, source identities, and requirement count on its typed execution row.
Saved reports replay through the live candidate service and compare the full
finding projection. Schema 53 remains readable. Configured-empty,
unconfigured, and blocked-with-observation states remain distinct. The shared
evidence dispatcher coordinates typed validators; mapped-run validation has a
focused owner. No predicate, default-off policy, wording, or electrical
approval meaning changed, and no module was split for line count.

On HEAD `be6c636515d443d2482e5c883eb64612aa62884d`, the USB route and latest
CAN/electrical assignment selection passed 46 tests. This excluded tests marked
`native_kicad`. The current Alphus scan ran all twelve profile plans and runs
with Python 3.11, installed Alphus 0.0.2 at tag commit
`3435f81aff7abac7716a5780d26319e8f314d61d`, and project Ruff 0.16.1. Every
result was valid JSON; HEAD and all 2,199 dirty status rows stayed stable during
the scan. Runtime-types reports 69 errors and Python-style 237; their exit 1
reflects configured finding thresholds. Pydantic practices, input contracts,
test quality, module-role boundaries, CI workflows, and shared-utility
checks are clear. Complexity reports 23 warnings, module-size reports three
initializer advisories, and source/test coverage reports 421 information rows
(420 unverified, one incomplete; zero checked or missing). Coverage therefore
does not establish revision-matched test execution on this dirty tree.

The existing APL-KT-018/-030 imported-type-context complaint recurs at
`electrical_can_termination_contract_assignments.py`: the parameter declares
`CanTerminationAnalysis | AnalysisNotApplicable | AnalysisPending | None`,
but the `isinstance` narrowing still receives “runtime type check requires an
explicit union annotation.” This remains the same analyzer context issue; no
new complaint ID was opened. The architecture-candidate profile adds the
`design_lint_usb_data_*` family advisory (55 families versus 54 at v431).
Treat it as a prompt to verify capability ownership and report-route boundaries,
not proof of a God module or a request for a line-count split. Existing
complexity candidates remain review signals, including
`validate_exact_assignment_consistency`; no size-driven decomposition follows.

The v0.0.2 catalog has 62 rules. Released v0.0.3 remains at 62; current main
has 65, with only `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix` beyond the released catalog. No new released rule is
ready to enable, and no dependency, gate, profile, selector, or threshold
changed. The cumulative Alphus complaint bundle is external to this repository
at v432. Full consumer CI and exact native KiCad were not run.

Next, continue the source-route inventory by reviewer decision facts lost,
replayability, capability ownership, and every CLI/MCP/report consumer. Use the
new USB data-path family as a candidate for owner-map review; preserve the
boundary between source evidence, analyzer advisories, and electrical approval.

## Active execution checkpoint — connector scope replay and Alphus re-sniff (schema 56)

Schema 56 retains the normalized netlist needed to replay connector
return/supply scope-singleton findings. A typed source owner captures the
report input, the canonical candidate service is reused during replay, and a
focused validator checks the complete finding projection. Configured coverage
with no candidate stores an empty scan; schema 55 remains readable. The
connector coverage route continues to require the matching current interface
catalog identity. The lint predicate and electrical approval meaning are
unchanged.

The focused route, source-owner, architecture, marker, and catalog selection
passed 51 tests. Ruff check and format passed on the touched route files. Full
consumer CI and exact native KiCad were not run.

On HEAD `2256bc183876392f9263fe69edddea8a67b7b41c`, all twelve configured
Alphus v0.0.2 profile plans and runs emitted valid JSON from a frozen source
snapshot. The 2,212-row dirty checkout and Python-source tree fingerprint
matched before and after. Runtime-types reports 77 errors and Python-style 238;
their exit code 1 reflects configured finding thresholds. Input-contracts has
one warning. Architecture candidates has 55 advisories, complexity 23
warnings, module-size three initializer advisories, and source/test coverage
428 informational rows (427 unverified, one incomplete; zero checked or
missing). Pydantic practices, test quality, module roles, CI workflows, and
shared-utility duplication are clear. Dirty-tree coverage does not establish
revision-matched test execution.

The runtime-type profile adds seven imported-union findings across the digital
peer-voltage, serial-peer, and SPI assignment owners. They reproduce
APL-KT-018/-030; no new Alphus complaint ID was opened. The single
input-contract warning is in the SPI assignment builder's local mutable row
accumulator and is recorded as a consumer code finding, not an Alphus product
complaint. APL-KT-016's `default` versus `default_factory` guidance and
APL-KT-033's opaque-mapping coverage remain unresolved by this scan.

The consumer is still pinned to v0.0.2. The v0.0.3 release has the same 62
selectors, and current main has 65 with only the same three unreleased
selectors: `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`. No newly released gate is ready to enable, and no
dependency, profile, gate, threshold, or selector changed. Raw receipts are in
`build/alphus-v0.0.2/schema56-final-current-tree-20261208T184058Z/`; the
cumulative complaint ledger and refreshed bundle remain outside this repo.

Continue the route inventory by reviewer decision facts lost, replayability,
capability ownership, and every report/CLI/MCP consumer. Do not split by line
count before the data route and owner are selected.

## Active checkpoint — source/test map completeness and Alphus re-sniff (schema 56)

The digital-peer voltage pin-assignment owner added at HEAD
`b26be2ea0fad0ea5dc1f8b596534410c48429082` was missing from the configured
source/test relationship map. Added its focused consistency regression and
architecture guard as declared consumers in `quality-gates.toml`. This makes
the route explicit, but does not prove map completeness: Alphus reports the
configured edges and marks them unverified on this dirty checkout. Track a
project-side completeness check that compares source owners with declared map
owners before treating the coverage profile as a complete inventory.

The v0.0.2 re-sniff used the matching installed tag commit and Ruff 0.16.1. All
twelve profile plans/runs and the catalog emitted valid JSON. Counts remain 77
runtime-type errors, 238 Python-style errors, 55 architecture advisories, one
input-contract warning, 23 complexity warnings, three initializer advisories,
and 430 source/test information rows (429 unverified, one incomplete). The
released catalogs still have 62 selectors each for v0.0.2 and v0.0.3; current
main has 65 with three unreleased candidates. No new release-backed gate is
ready to enable. Focused regressions passed 30 tests and Ruff check/format
passed. See `docs/ALPHUS_QUALITY_GATES.md` for complaint boundaries and the
scan receipt.

## Active checkpoint — complete the electrical assignment source/test routes

The source/test map initially missed the new digital-peer assignment owner.
Inventorying the composition in `electrical_analysis_contract_models.py`
found five additional missing adapters: CAN termination, RS-485, serial peer,
SPI, and USB-C. `quality-gates.toml` now maps all six owners to their focused
behavior tests and the shared architecture guard.

The guard derives the imported adapter modules and their `self.<field>`
composition from the production contract, finds consistency tests that call
the corresponding contract field, and checks that each source row names both
the behavior test and architecture guard. Adding a new composed adapter now
requires an explicit behavior test and map route. This is a bounded completeness
contract for this capability family; it does not claim every Python source
module belongs in the map.

Validation: 73 focused tests passed and Ruff check/format passed. All twelve
pinned Alphus profile plans/runs and the catalog emitted valid JSON against a
stable frozen snapshot of HEAD `d3528a3122fd1668f21fc444470dc65ce2815e2f`.
The source/test profile now reports 438 informational rows (437 unverified,
one incomplete). Keep execution evidence separate from map membership, and
continue the broader architecture backlog by selecting another authoritative
owner registry before generalizing this guard.

## Active checkpoint — power rule owner and fixture routes

The active design-lint catalog declares implementation owners and
fault/control/metamorphic fixtures for each power rule. An audit found 14 owner
modules and only one existing owner route. `quality-gates.toml` now maps all 14
power owners to their catalogued fixture modules and the catalog-derived
architecture guard. The source/test map grows from 420 to 433 relationships,
from 1,203 to 1,263 edges, and from 317 to 356 unique test files.

The new guard recomputes the expected owner-to-test routes from the active rule
catalog, so adding a power rule without updating its source/test route fails the
focused architecture suite. The map itself does not establish test execution.
The focused power-map, rule-catalog, fixture-marker, and gate-catalog selection
passed 29 tests; Ruff check and format passed.

The pinned Alphus 0.0.2 catalog and all twelve configured profiles were
re-sniffed at HEAD `2cd6f4c51f3241877bb08a728b0978bda7936324`. All 25 plan/run/
catalog outputs were valid JSON with empty stderr, and Git/source fingerprints
were stable. Non-coverage findings match the previous scan exactly. The
source/test profile reports 468 information rows (467 unverified, one
incomplete; zero checked or missing) on this dirty checkout. APL-KT-033 is
partially addressed for power owners but remains open for other authoritative
registries. No lint predicate, policy, report schema, or module boundary was
changed.

Next: inspect the connector theme's catalog-derived owner/test routes and rank
its remaining omissions before selecting the next bounded capability slice.

## Active checkpoint — connector-footprint owner and fixture routes

The latest branch HEAD advanced to `08d8d1334f5d8b0b058ff2bac494a1d844b05baa`
after the power-map scan at `2cd6f4c51f3241877bb08a728b0978bda7936324`.
I reran all twelve pinned Alphus profiles plus the catalog on the current tree
after adding the connector-footprint source/test routes. The live v0.0.2 tag and
installed direct-URL metadata still resolve to
`3435f81aff7abac7716a5780d26319e8f314d61d`. Current main remains at
`2d23f9785210131b85be5ebddbea8e7f28c47f92` with three unreleased selectors;
there is no newly released gate to enable.

The connector-footprint catalog scope has 27 active owners and 59 distinct
fixture modules. The map now has 450 relationships, 1,358 edges, and 404 unique
test modules. The new architecture guard derives its expected routes from the
rule catalog. Sixteen other connector owners remain uncovered; the next
increment should use their capability groups rather than claim connector-wide
or project-wide completeness.

Validation passed: 30 focused tests; Ruff check and format; `git diff
--check`; 25/25 Alphus plan, run, and catalog outputs valid JSON with empty
stderr on stable HEAD/index/source inventory. Runtime-type, Python-style,
architecture, input-contract, complexity, and initializer advisory counts
match the pre-map scan. Coverage now reports 506 information rows (505
unverified, one incomplete), which remains freshness metadata rather than test
execution evidence.

## Active checkpoint — complete connector catalog-to-map routes

After closing the footprint family, the remaining connector inventory still
had 16 unowned rows. I expanded the guard from footprint rules to all active
connector rules and mapped all 46 owner modules and 146 distinct catalogued
fixture modules. The previous footprint-only guard was replaced by
`tests/test_design_lint_connector_source_test_map_architecture.py`; its owner
and fixture resolvers are shared with the power guard.

The source/test map now contains 466 relationships, 1,485 edges, and 481
unique test modules. The focused suite passed 30 tests and Ruff/format/diff
checks passed. A fresh scan ran all twelve pinned profiles plus the catalog at
stable HEAD `08d8d1334f5d8b0b058ff2bac494a1d844b05baa`: 25/25 outputs were valid
JSON with empty stderr. Non-coverage finding identities did not change. The
coverage profile reports 560 informational rows (559 unverified, one
incomplete), so route declarations remain distinct from test execution.

The current catalog-to-map audit prioritizes interfaces next: 103 rules, 91
owners, and 299 missing owner-fixture edges. Inspect protocol families,
source-bound evidence producers, and their consumer surfaces, then choose a
coherent interface slice. Components and PCB follow with 138 and 118 missing
owner-fixture edges respectively. No module split is on this route.

## Next interface cohort — I²C source-bound input and coverage route

Select the I²C cohort first because it exercises the existing SA-01 data-route
decision: authored pull-up coverage stays distinct from observed netlist
evidence and enters the theme as typed `I2cPullupSnifferInput`. The catalog
declares 13 active I²C rules, nine owners, and 29 distinct fixture modules; one
owner row is present, but 33 owner-to-fixture edges are still absent. Map and
guard this full I²C route before choosing another protocol. This selection
follows the data contract and its evidence semantics, not the cohort's size.

Next protocol audits can then compare SPI (14 owners), CAN (11), RS-485 (10),
serial (9), and USB-C (10) by source producer, typed requirement input, and
report consumer. Keep declared test routes separate from Alphus's dirty-source
freshness state and from actual test execution evidence.

## Active checkpoint — I²C source/test routes through the typed catalog

The I²C cohort has 13 active interface rules, nine owner modules, and 29
distinct catalog fixture modules. Its existing route specification separates
authored pull-up coverage from source-bound observed netlist evidence and
carries both through `I2cPullupSnifferInput`. The source/test map initially had
one owner row and 33 missing owner-fixture edges; it now maps all nine owners,
their fixtures, and the I²C completeness guard.

The power and connector map guards now read `DesignLintRuleMetadata` through
the canonical `rule_catalog()` loader too. `rule_fixture_references()` projects
typed fault/control/metamorphic fixture tuples into route assertions. The
extension checks use the validated rule catalog instead of hand-reading JSON
metadata.

The map now has 474 relationships, 1,527 edges, and 507 unique test modules.
The focused map/catalog/marker/gate suite passed 31 tests; Ruff check/format
and `git diff --check` passed. The pinned Alphus scan ran all twelve profiles
plus catalog on stable HEAD `08d8d1334f5d8b0b058ff2bac494a1d844b05baa`; all
25 outputs were valid JSON with empty stderr. Non-coverage finding identities
are unchanged. Coverage reports 571 informational rows (570 unverified, one
incomplete), which remains separate from execution proof.

Next: map the SPI cohort, whose catalog declares 14 owners and 35 owner-fixture
edges. Review its separate source/policy inputs alongside the shared electrical
bus coordination, then proceed to CAN and the remaining interface families.

## SPI checkpoint — typed policy and observation route (2026-12-08)

The SPI route guard now covers all 14 active implementation owners and their
34 distinct catalog fixture modules (35 owner-fixture edges). Together with
the completed power, connector, and I²C cohorts, the map contains 488 source
relationships, 1,576 edges, and 540 unique tests.

The authored roster is a source-bound `SpiRosterContext`. Binding withholds a
stale roster before candidate preparation; the observed netlist scan remains
separate and is revalidated against the current native-netlist identity. Typed
SPI coverage retains candidate source rows for report reconstruction and
validation. This is a sound extension route to preserve while moving through
the remaining interface protocols.

The focused map/catalog/marker/gate run passed 32 tests. Ruff and `git
diff --check` passed. A full pinned Alphus re-sniff emitted valid JSON with
empty stderr for all 25 profile/catalog commands; non-coverage findings are
unchanged. Dirty-tree coverage remains unverified and does not demonstrate
execution. No line-size split or production behavior change was part of this
checkpoint.

Next: map CAN after tracing its authored termination contract and observed
netlist evidence into the shared bus coordinator. Use the same typed
catalog-to-fixture route and keep any new complaint candidates in the separate
external Alphus ledger.

## CAN checkpoint — distinct policy and observation routes (2026-12-08)

CAN's authored `CanTerminationAnalysis` remains a typed electrical requirement
compared with current-source `ElectricalNetlistEvidence`. The design-lint
heuristic separately scans the observed `NetlistContract` and retains its
gap/excess source record for review projection. The heuristic does not consume
the authored requirement or claim physical bus endpoints.

All 12 active CAN rules map their 11 owners, 25 unique catalog fixtures, and
29 owner-fixture edges in `quality-gates.toml`; the guard also maps itself to
each owner. The full source/test map now has 499 relationships, 1,616 edges,
and 564 unique test modules. Focused CAN validation passed 53 tests, and the
catalog/marker/map selection passed 14. No production predicate, output
contract, or module boundary changed.

The pinned Alphus v0.0.2 scan completed all twelve profiles plus catalog with
valid JSON and empty stderr. Its source/test coverage output remains dirty-tree
freshness evidence, not proof that tests ran at this revision. Continue with
RS-485 by tracing its authored policy and observed evidence through the report
consumer before mapping fixtures.

## RS-485 route checkpoint — authored map, observed pair, report, and fixtures (2026-12-08)

The authored `ElectricalAnalysisContract` identity gates the RS-485 peer map.
Stale or missing identity withholds it as pending and blocks full evaluation.
The peer scan combines the admitted bus/pair endpoints with the current
`NetlistContract`; typed coverage binds the scan to that netlist and report
validation reconstructs findings from retained candidate rows. Authored pin
assignments remain a separate electrical-conformance path.

Observed open-pin rules do not consume that authored map. They derive
one-sided pairs from current transceiver pin inventories, validate role facts
in typed RS-485 evidence records, and use typed candidate factories for the
stable finding projection. The rule-owner map covers 10 active rules, 10
owners, 27 fixture modules, and 27 owner-fixture edges. The full configured
source/test map is 509 relationships, 1,653 edges, and 590 unique tests.

Validation: 150 RS-485 catalog-fixture and route-focused tests passed, with 20
deselected and exact native fixtures excluded; scoped strict Pyright had zero
diagnostics; Ruff check/format and `git diff --check` passed. All 12 pinned
Alphus plans/runs plus catalog emitted valid JSON with empty stderr. The 398
non-coverage identities match the previous same-HEAD scan. Coverage reports
629 information rows (628 unverified, one incomplete) and does not establish
execution on the current dirty revision. A broad interface sweep was
interrupted with failures in adjacent themes; it is recorded as partial, not
green. No production predicate or report schema changed and no module was
split for size.

Next: trace serial authored context through source binding, peer scan,
report replay, and catalog fixture ownership. Keep map freshness and actual
test execution as separate evidence questions.

## Serial peer-reference route — mapped

The serial peer-reference capability now has a declared owner-to-fixture route
in the Alphus source/test map. Its authored map is source-bound to the
electrical contract and withheld if stale; its observed `NetlistContract` is
scanned separately; typed coverage retains identities and candidate sources;
and report validation replays the canonical finding projection. The active
rule owner maps to nine catalog fixture modules and the completeness guard.

Validation passed for the focused serial source/report selection (56 passed,
nine deselected), scoped strict Pyright, Ruff, formatting, and diff checks.
The full pinned v0.0.2 re-sniff produced stable 25/25 JSON outputs and no
changed non-coverage finding identities. Five broader CLI/MCP serial-parity
tests remain blocked by their shared startup audit: it reports 24 stale
`tool-surfaces.json` mappings and MCP registration drift in `mcp_server.py`,
although the core parity status is PASS. Track this separately from the serial
data route and Alphus complaints. No line-driven splits or production
predicate changes were made.

The surface inventory gap described above was traced to one-level-only static
discovery: the live server and `tool-surfaces.json` already agreed, while the
scanner omitted the three nested visualization registrars. Recursive discovery
now follows only registrar functions called from the live startup path. Static
and live MCP inventories both contain 90 tools, and the surface audit passes
coverage and parity. The catalog did not need changes.

The next route is USB-C authored port policy through source identity, observed
endpoint evidence, and report consumers, followed by its owner-to-fixture
map. Assess remaining component, PCB, return, and schematic routes by evidence
source and report consumer. Do not use physical line count to choose the next
boundary.

## SA-06 — recursive MCP surface inventory and Alphus checkpoint (2026-12-08)

`surface_mcp_discovery.py` follows imported registrar calls recursively from
each registrar's own body. This captures the three leaf registrars called by
the visualization aggregator while excluding an uncalled helper. A regression
test covers both behaviors. Live and static inventories match at 90 MCP tools;
the full audit reports coverage PASS, parity PASS, and live verification. The
CLI inventory and catalog were already correct.

The focused surface/parity/model-architecture selection passed 34 tests.
Ruff check/format and production-module strict Pyright passed. Strict Pyright
across the existing `test_surface.py` file still reports 12 pre-existing
import-hook callback annotations; those diagnostics are outside this added
regression. Full consumer CI and exact native KiCad were not run.

Alphus remains pinned to the exact v0.0.2 tag commit
`3435f81aff7abac7716a5780d26319e8f314d61d`; both the dependency declaration
and installed direct-URL metadata agree. All twelve configured profiles
completed plan and run plus catalog: 25 JSON outputs valid, stderr empty,
stable dirty-tree snapshot, 398 normalized non-coverage identities unchanged.
Findings remain 78 runtime-types, 238 Python-style, 55 architecture, one
input-contract, 23 complexity, three module-size, and 630 coverage rows (629
unverified, one incomplete). Coverage is freshness metadata only.

Fresh upstream refs are unchanged: v0.0.2 at the pinned commit, v0.0.3 at
`997e4641c25339dcf31a510c3122aa50f8309ef1`, and main at
`2d23f9785210131b85be5ebddbea8e7f28c47f92`. Release catalogs remain at 62
selectors; three main-only candidates are not tag-backed, so no new gate is
ready to enable. Existing Alphus complaints were refreshed in the external
v447 ledger; no new complaint identity was found. Detailed findings remain
outside this repository. Raw scan evidence is under
`build/alphus-v0.0.2/surface-registration-recursive-pinned-resniff-20261208T225529Z/`.

## Active checkpoint — I3C saved-report candidate replay (schema 57, 2026-12-09 01:45 UTC)

The I3C source-route audit found that the four active rule families projected
live candidates into findings but did not retain enough common input to replay
the full candidate set from a saved report. Schema 57 now retains a typed scan
with the normalized observed `NetlistContract` and its netlist digest. Replay
uses the existing `two_wire_signal_candidates` coordinator and filters the
four I3C rule IDs; no predicate is copied. Connector reviewed-reference
selection now has one property shared by live peer evaluation and saved-report
replay. Complete reports require the scan when a netlist digest or I3C finding
is present, empty scans are retained, and incomplete blocked reports may omit
the scan. Schemas 56 and earlier remain readable without the new field.

The source/test map adds four source owners for the capture, typed record,
report validator, and connector projection. It now declares 538 source rows,
1,769 edges, and 659 unique test files. The report-source suite passed 306
tests; the adjacent architecture/input-route selection passed 57. Ruff check,
Ruff format, and strict Pyright with the project venv explicitly selected
passed; Pyright analyzed 1,589 files with zero diagnostics. `git diff --check`
and TOML parsing passed. No module was split by line count.

The post-change Alphus v0.0.2 sniff produced 25 valid JSON outputs with empty
stderr on a stable 2,222-entry dirty snapshot. The 78 runtime-type, 238
Python-style, 55 source-family, one input-contract, 23 complexity, and three
initializer finding counts are unchanged; source/test coverage is 676
information rows (675 unverified, one incomplete), including four new
unverified source rows. Source-family text changed with the inventory, but its
55 path/rule keys are unchanged. No new Alphus complaint identity or released
gate candidate was found. APL-KT-016 and APL-KT-033 remain open; dirty-tree
coverage is not revision-matched execution evidence. Raw results are in
`build/alphus-v0.0.2/i3c-schema57-route-resniff-20261209T0145Z/`.

## Active checkpoint — schema-58 I3C/Ethernet saved-report replay (2026-12-09 02:51 UTC)

The I3C replay contract previously introduced in schema 57 is preserved through
its legacy `i3c_candidate_source_scan` JSON field and continues to replay only
the four I3C rule IDs. Schema 58 expands the retained input to
`protocol_candidate_source_scan` and replays the four I3C plus seven Ethernet
candidate families through their existing owners. The route uses
`two_wire_signal_candidates`, `ethernet_candidates` with typed
`EthernetCandidateInputs`, and shared `bus_named_rail_candidates`; it does not
copy rule predicates. The scan is digest-bound, verifies the complete candidate
projection, retains empty scans, and allows incomplete blocked reports to omit
it. Older schema-57 Ethernet findings remain readable under their prior
I3C-only replay contract.

The source/test map adds six Ethernet predicate-owner rows and generalized
report-route declarations. Its completeness guard derives 11 active I3C and
Ethernet rule IDs across 10 owner modules, then requires catalogued fixture
routes, the replay suite, and the guard. The map now declares 548 source owners,
1,825 edges, and 683 unique test files; 76 of 91 active interface owners have
rows, with 15 still unmapped.

Focused report and route validation passed 372 tests. Ruff check and format
passed. Strict Pyright with the project venv analyzed 1,590 files with zero
diagnostics; `quality-gates.toml` parses and `git diff --check` passes. The
module arrangement follows the Ethernet capability and evidence route; no
line-count-driven split was made.

The final pinned Alphus scan used Python 3.11.18, Alphus 0.0.2, and Ruff
0.16.1. All 12 configured profile plans/runs plus catalog produced 25 valid
JSON outputs with empty stderr on a stable 2,224-entry dirty snapshot. Its one
new architecture-family advisory inventories six Ethernet-specific modules;
the largest is 299 lines. Source/test coverage remains unverified dirty-tree
metadata, not proof of tests executing on this revision. The live v0.0.3 tag
has the same 62 selectors as the v0.0.2 pin; main has 65 with three unreleased
candidates. No new gate or complaint identity is ready to enable. APL-KT-016
and APL-KT-033 remain open in the external ledger.

Raw profiles and live catalog comparisons are under
`build/alphus-v0.0.2/ethernet-schema58-final-resniff-20261209T025131Z/`.

## Active checkpoint — schema-58 USB 2.0 netlist replay (2026-12-09 04:00 UTC)

The current route has one explicit USB 2.0 netlist capability group shared by
live bus scanning and saved-report validation. Its three rule families consume
only the normalized netlist already stored by schema 58, so no report field or
schema migration was needed. The report-source completeness guard covers 15
I3C, Ethernet, and USB rule IDs across 14 owners. The source/test map now
contains 552 owners, 1,843 edges, and 692 tests, with 80 of 91 active
interface owners mapped.

The source boundary for the next increment is not another netlist-only check.
Open-drain candidates are the strongest replay candidate because their
predicate inputs appear available in the retained netlist. USB peer crossing,
generic connector, and unsupported-topology findings require the authored USB
data-path map and/or peer-path decisions alongside that netlist. Add a route
only when those exact source identities can be composed and replayed together.
Bus complementary-pair and named-differential-pair findings also need explicit
authored alias or requirement data before report replay can be claimed.

Next implementation: inspect the open-drain source projection and its policy
boundary, then add replay only if it preserves the existing review decision
semantics. Keep the source/test map's direct predicate ownership separate from
the saved-report replay inventory. Continue using Alphus family and module-size
findings as review input; do not split a cohesive file to satisfy a size
threshold.

## Active checkpoint — schema-58 open-output bias replay (2026-12-09)

Moved open-output candidate generation out of the control-input candidate
scanner into a dedicated typed capability. The evaluator invokes that owner
independently, and saved-report validation reruns it against the normalized
netlist already retained by the schema-58 netlist source scan. Both
open-collector and open-emitter findings are reconciled against the complete
saved report; empty candidate scans are replayed too.

The retained source digest must match the report's netlist digest. No report
field or schema migration was introduced. The existing control source model
continues reading open-output rows from older schema-36 through schema-57
reports, while current schema-58 reports use the netlist replay route. The
catalog still names `open_drain_heuristics#open_output_bias_gaps` as the
predicate owner; the new service only coordinates typed inputs and candidate
projection.

Validation: 35 focused tests passed, Ruff passed on touched Python files, and
full strict Pyright reported zero diagnostics. The source/test map declares
556 owners, 1,865 edges, and 695 unique test files. No rule behavior,
disposition, finding text, or electrical approval claim changed; no size-based
split was made.

Next route audit: bind USB peer crossing, generic-connector, and
unsupported-topology checks to the authored USB data-path map and peer
connector review scope. Preserve the distinction between retained netlist
facts, authored intent, and reviewer decisions.

## SA-01 / SA-03 / SA-05 — extend schema-58 USB named-rail replay (2026-12-09 03:34 UTC)

The next route was chosen after distinguishing source-map omissions from real
saved-report replay gaps. USB data-path, control-input, signal-divider, and
external-protection routes already retain or validate their relevant inputs.
The schema-58 protocol scan already retained the full normalized netlist, but
its replay rule set omitted `bus.usb_signal_on_named_rail`.

Saved reports now replay that finding through the shared
`bus_named_rail_candidates` coordinator. The typed source payload and schema
version do not change; schema-57 remains I3C-only. The source/test map now has
549 owners, 1,830 edges, and 686 unique tests; 77 of 91 active interface owners
have direct rows. The focused slice passed 67 tests; Ruff check and format
passed. No rule predicate or review meaning changed, and no module split was
made.

Next: continue ranking the remaining 14 unmapped interface owners by authored
contract, report replay coverage, and recoverability of reviewer decisions.

## Active checkpoint — schema-58 USB peer map-and-scope replay (2026-12-09)

The four USB peer findings now replay from the normalized netlist, the
authored USB data-path map and mapped execution identity, and the connector
references already retained in coverage. The route composes the canonical USB
peer scan and candidate coordinator, rebuilds peer coverage from those inputs,
and compares all four finding projections. The map digest, report digest, and
exact normalized netlist must agree. Schema 58 and its serialized shape remain
unchanged; the existing schema-57 I3C-only route remains intact.

The focused route, replay, and architecture selection passed 56 tests. Ruff
check and format passed; full strict project Pyright reported zero diagnostics;
`git diff --check` passed. The source/test map now has 566 owners, 1,897 edges,
and 702 unique test files. No predicate, policy mode, reviewer disposition, or
electrical approval meaning changed, and no module was split by line count.

The post-route Alphus v0.0.2 scan completed all twelve plans/runs plus catalog
with 25 valid JSON outputs and empty stderr on a stable dirty-tree snapshot.
There were no new runtime-type identities. One low-confidence source-family
candidate grouped the six USB peer capability modules; review found a cohesive
set with members between 44 and 438 lines, so it did not justify a split. The
current source/test coverage remains freshness metadata, not proof of
revision-matched execution. The external complaint ledger records the
source-family context recurrence; no new Alphus complaint ID or released gate
was added.

Next, audit remaining candidate families by replay readiness: identify the
observed netlist, authored data, policy and reviewer decisions needed by each
family, then prioritize only routes whose complete source identities can be
retained. Do not treat uncovered source/test declarations as proof that saved
report replay is missing.

## Active checkpoint — complete the USB peer source/test route map (2026-12-09)

The four schema-58 USB peer rule owners now all have direct source/test rows
covering their catalogued fixture modules and the saved-report replay suite.
The architecture guard derives the owners from the active catalog and checks
fixture reachability plus both replay tests. Two missing owner rows were
added; two existing rows gained their missing fixture/replay edges.

Validation: the focused architecture suite passed four tests; Ruff check and
format, TOML parsing, and `git diff --check` passed. The map has 568 source
rows, 1,928 edges, and 719 distinct test files. There are 91 active interface
owners, with 84 direct rows; seven are still unmapped and nine rows still lack
fixture edges. Dirty-tree Alphus coverage reports 741 unverified and one
incomplete record, so it does not prove revision-matched execution.

All twelve v0.0.2 profile plans/runs plus catalog emitted 25 valid JSON outputs
with empty stderr on a stable 2,235-row working-tree snapshot. Runtime-type,
style, architecture, input-contract, complexity, and module-size finding
identities match the prior same-HEAD scan. Source/test coverage added 13
information records. The installed v0.0.2 pin remains unchanged; current
released tags expose no new gate to enable, and no new complaint identity was
found. The scan receipt is under
`build/alphus-v0.0.2/usb-peer-owner-map-resniff-venv-ruff-20261209T0550Z/`.

Next: finish the remaining interface source/test rows and catalog fixture
edges, starting with existing source-bound report routes. Keep report replay,
test declaration, and actual test execution as separate evidence.

## Active checkpoint — USB data-path owner source/test route (2026-12-09)

The schema-54 USB data-path report route already captures authored map and
observed netlist identity and replays through the live candidate owner. Added
the missing `usb_data_paths.py` source row with all catalogued fault,
valid-control, and metamorphic fixture modules and the saved-report route
tests. Its architecture guard now checks the active owner and fixture
reachability from the rule catalog.

The focused report and architecture selection passed nine tests; Ruff check
and formatting passed. Alphus source-test-coverage plan/run completed with
valid JSON, empty stderr, and a stable 2,235-row status snapshot. It reports
743 information records (742 unverified, one incomplete). The map now has 569
rows, 1,942 edges, and 721 unique test files. Six of 91 interface owners
remain unmapped; eight owners still have fixture-edge gaps. Strict Pyright is
being checked for this increment.

No rule predicate, source contract, report schema, or policy semantics changed.
The remaining map gaps are separate from saved-report replay gaps. Next, rank
the remaining source-bound interface owners before resolving families that
still lack authored alias or reviewer-decision inputs.

## Active checkpoint — close active interface owner source/test routes (2026-12-09 06:25 UTC)

The catalog-driven interface route audit now covers all 91 active owners. Every
owner has a direct row in `quality-gates.toml`, its catalogued fault,
valid-control, and metamorphic fixture routes, and the shared architecture
guard. The regression derives the expected routes from the catalog so a new
interface rule cannot bypass the map. The map has 575 sources, 2,074 edges,
and 742 unique test files.

The focused report, behavior, and architecture selection passed 92 tests.
Ruff check and format passed, the TOML parsed, `git diff --check` passed, and
strict project Pyright returned zero errors, warnings, or informations. No
native KiCad checks or full consumer CI were run in this increment.

Alphus remains pinned and installed at v0.0.2 commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. The complete twelve-profile
re-sniff plus catalog produced 25 valid JSON results and empty stderr. All
non-coverage finding identities are unchanged from the previous full scan;
source/test coverage increased to 771 informational records (770 unverified,
one incomplete) because the checkout is dirty and the route map is larger.
Live release refs and the latest main ref are unchanged; released catalogs
still expose 62 selectors, with no new gate ready to enable. No new upstream
complaint was confirmed. See the dated architecture and Alphus quality-gate
records for exact counts and receipts.

Next: rank the remaining theme owners by decision impact and source-bound
inputs, then add one theme-specific route guard with matching fixture and
report paths. Do not split files to satisfy a line count.

## Current checkpoint — component owner routes and Alphus v0.0.2 re-sniff (2026-12-09 07:09 UTC)

The component catalog has 56 active rules across 38 predicate owners. Their
catalogued fault, valid-control, and metamorphic fixture references now all
resolve to 101 marked fixture modules and are represented on the owning source
rows. The corrected source/test map has 613 source rows, 2,000 edges, and 833
unique test files. The full component selection (`design_lint and
component_lint and not native_kicad`) passed 1,401 tests with 8,454 tests
deselected, using the separate public template checkout.

The map audit also found a consumer-side attribution mistake: 234 architecture
guard edges had been repeated across predicate owners even though those guards
read `quality-gates.toml` and `design_lint_catalog.py`. Those edges now live
only on the two sources the guards inspect. Focused guard, replay, and source
evidence tests passed 80 cases (two native tests skipped). Strict project
Pyright reported zero diagnostics; Ruff passed on the changed source and test
files; the map parses without duplicate source rows. No module split was made.

The complete v0.0.2 re-sniff generated 25 valid catalog/plan/run JSON files
with empty stderr on an unchanged 2,240-record dirty-tree snapshot. The source
test profile reports 787 informational records (786 unverified, one
incomplete); this does not establish revision-matched test execution. Other
finding identities match the previous same-HEAD scan. The v0.0.2 and v0.0.3
catalogs both expose 62 selectors; current main exposes the same 65 selectors
with only three unreleased candidates. No released gate or new Alphus complaint
was identified. Raw receipts are under
`build/alphus-v0.0.2/component-owner-route-resniff-20261209T0700Z/`.

Next: rank the remaining return, schematic, and PCB source/test gaps by the
authored data, saved-report replay inputs, and reviewer decisions each route
must preserve. Keep Alphus complaint tracking in the separate external bundle.

## Current checkpoint — schematic owner routes and Alphus release audit (2026-12-09 07:57 UTC)

The schematic catalog has 11 active rules across four predicate owners. Added
catalog-derived source/test routes for each owner's fault, valid-control, and
metamorphic fixtures, plus the saved-report replay suite. The route guard now
fails when a future active schematic owner or fixture is missing from the map.
The full map contains 617 source rows, 2,030 edges, and 847 unique test files.

The schema-34/58 replay exposed a real root-binding mismatch:
`SchematicGeometryReportSource.bindings_cover_findings` expected the root
sheet instance path to be `/`, while the scanner records the root occurrence
as `/<uuid>` and the root sheet path as empty. Root recognition now uses the
unique empty `sheet_path` and exact source path, then checks the digest. The
synthetic hashseed case now uses the scan's exact source hashes and project
identity. No rule predicate, report schema, approval meaning, or module split
changed.

The marked schematic selection passed 152 tests (9,705 deselected), and the
focused owner/catalog/report selection passed 44. Ruff and strict Pyright
passed on the changed paths. The full project CI and exact native KiCad lane
were not run.

The pinned v0.0.2 scan ran all 12 configured profiles plus catalog on HEAD
`08d8d1334f5d8b0b058ff2bac494a1d844b05baa`; all 25 JSON outputs were valid,
stderr was empty, and the 2,242-entry workspace snapshot was stable at SHA-256
`03e7d60ef99cf524aee80c25cdec9fcc73ff58602dbf599cf78daa25bea033e1`.
Findings remain 79 runtime-type errors, 238 Python-style errors, 57
architecture advisories, one input-contract warning, 23 complexity warnings,
three module-size advisories, and 810 source/test coverage information rows
(809 unverified, one incomplete). The non-coverage findings match the previous
same-HEAD scan. Coverage rows describe dirty-tree freshness and declared routes;
they do not establish tests executed on this revision.

The installed dependency and `pyproject.toml` still point to v0.0.2 commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. The latest version tag is v0.0.3
(`997e4641c25339dcf31a510c3122aa50f8309ef1`), whose catalog also has 62
selectors. Current main has 65, with only the three previously trialed
unreleased candidates. The `release/v0.1.0` branch at
`d25ded12d33a07858a34a784b9d9e73631dd249a` has 60 selectors and adds none;
it removes `source-test-coverage` and `repeated-numeric-limits`. It also
rejects this consumer policy at `checks.source_test_coverage`, so it is not a
drop-in upgrade. No new gate is ready to enable.

APL-KT-016 stays open. The v0.0.2 probe gives a specific rule for direct
static list/dict defaults and says Pydantic copies unhashable defaults per
instance. It does not explain when a dynamic factory carries required behavior,
and imported `StrictModel` bases in this project remain outside its recognized
model set, so the project scan supplies no contextual guidance. This is
recurrence evidence for the existing complaint, not a new ID. The release
branch configuration rejection is recorded separately as an adoption risk;
no upstream issue, pull request, or maintainer message was sent.

Next: rank the remaining return routes (five owners, 20 fixture edges) against
PCB routes (19 owners, 118 fixture edges) by authored inputs and saved-report
decision coverage, then route the next end-to-end review capability. Continue
to choose boundaries from ownership and data flow rather than line counts.

## Current checkpoint — return owner routes and full Alphus re-sniff (2026-12-09 08:23 UTC)

The active return theme has eight rules across six predicate owners. The
catalog-to-map audit found 20 missing fault, valid-control, and metamorphic
fixture edges across those owners; five owner rows were absent. Added all
catalogued fixture paths and a guard that derives expected owners and fixtures
from the active rule catalog. The guard also checks unique source rows and
maps itself to the two inputs it inspects: `quality-gates.toml` and
`design_lint_catalog.py`.

The `connector.return_distribution` owner now maps its existing saved-report
replay regression in
`test_design_lint_component_coverage_finding_consistency.py`. That validator
rebuilds findings from the exact authored coverage entry. This increment
closes source/test map routes; it does not claim saved-report replay for every
other return rule. The full map contains 622 sources, 2,053 edges, and 858
unique test modules.

Validation: the return fixture cohort passed 187 tests with native KiCad tests
excluded; the architecture/catalog/report selection passed 77. Ruff and
formatting passed, strict Pyright reported zero diagnostics, and
`git diff --check` passed. No rule predicate, report schema, policy
disposition, electrical approval meaning, or module boundary changed.

The full pinned Alphus v0.0.2 scan completed all twelve profile plans and runs
plus catalog: 25 valid JSON outputs with empty stderr. It used Python 3.11,
Ruff 0.16.1, and stable HEAD
`08d8d1334f5d8b0b058ff2bac494a1d844b05baa`; the 2,243-entry before/after
workspace snapshot matched at SHA-256
`9f9512ddbd37585b1ec66d2ff6283039b8277384e04c3f947b8102e870455829`.
Non-coverage finding identities match the prior same-HEAD scan. Source/test
coverage reports 817 information rows (816 unverified, one incomplete), which
describe the dirty tree and route declarations rather than executed tests.

No new Alphus complaint emerged. APL-KT-016 remains open with the default
factory scope documented in the separate feedback ledger; no dependency,
profile, selector, or threshold changed.

Next: audit the saved-report replay gap for return findings that lack an
authored coverage model, then compare the 19 unmapped PCB owners and 118
fixture edges against the source-bound report decisions they affect. Continue
to route by decision evidence, not line counts.

## SA-05 / SA-08 — active return replay and current gate inventory (2026-12-09 09:07 UTC)

Schema 59 replays seven netlist-backed return rules from the one retained
normalized netlist scan plus source-matched connector coverage. The existing
authored-coverage replay for `connector.return_distribution` remains separate.
The legacy serialized source key remains readable through a typed compatibility
alias; there is no duplicated netlist field. See the
[return data route](DESIGN_LINT_DATA_ROUTING.md#return-saved-report-replay-from-the-retained-netlist-schema-59).

Validation completed for the focused report/architecture slice (385 passed)
and the catalog-mapped return-owner selection (228 passed, 36 deselected).
The current pinned Alphus v0.0.2 scan completed all twelve configured profile
plans and runs plus catalog with 25 valid JSON outputs and empty stderr. Its
results and gate comparison are recorded in
[Alphus quality-gate history](ALPHUS_QUALITY_GATES.md). No new released gate
was ready to enable; the dependency and policy are unchanged.

Next: use PCB report decisions and distinct authored sources to prioritize the
next replay route. Keep each source capture and decision projection owned by
the capability that knows its semantics, and derive code movement from that
route rather than module size.

## Current checkpoint — typed custom DRC capture (2026-12-09 11:49 UTC)

The schema-61 custom-DRC route now has a typed source-scan model and capture
service. It preserves declaration order and severity clauses, distinguishes
absence from authored-empty input, and source-binds paired project and board
files when supported text variables require them. Capture uses the shared
stable no-follow file readers and canonical byte digest. The focused capture
and route-map selection passed nine tests; Ruff and strict Pyright passed.

The active source/test map has 635 source rows, 2,146 edges, and 897 unique
test files. Alphus v0.0.2 remains pinned; the current released catalog review
found no new gate to enable. All twelve profile plans and runs completed with
25 valid JSON outputs and empty stderr. Dirty-tree source/test coverage remains
unverified and is not execution evidence. Detailed gate counts and raw receipts
are in [Alphus quality-gate history](ALPHUS_QUALITY_GATES.md).

Next: route this scan through project inspection and evaluation, bind its rule
and paired-source digests to the report, and replay all seven complete finding
families. Enable schema 61 only after complete-report replay and failed-capture
blocking are covered. Keep the existing predicate owners and avoid
size-driven splits.

## Current checkpoint — pinned Alphus re-sniff (2026-12-09 12:08 UTC)

The pinned v0.0.2 dependency was verified from both `pyproject.toml` and the
installed direct-URL metadata. A full re-sniff completed all 12 profile plans
and runs plus the catalog as 25 valid JSON outputs with empty stderr. The
finding identities match the prior scan, and the source/test profile remains
dirty-tree freshness metadata rather than execution evidence. The latest
released catalog comparison found no new gate to enable; details and counts
are in [Alphus quality-gate history](ALPHUS_QUALITY_GATES.md).

Continue the schema-61 custom-DRC report route. The existing APL-KT-033
context complaint remains in the external feedback bundle; no new complaint
identity was established.

## Current checkpoint — schema-62 report replay and pinned Alphus re-sniff (2026-12-09 13:58 UTC)

Schema 62 now retains the complete per-violation PCB DRC exclusion settings
scan, binds it to project source inventory, replays the exact saved candidate
projection, and blocks complete reports on capture failure. The focused route
and adjacent DRC selection passed 46 tests; Ruff, formatting, `py_compile`,
strict targeted Pyright, and `git diff --check` passed. A broader report-model
architecture assertion still sees 705 lines against the stored 578-line
ceiling; the route extraction reduced that file by 17 lines and did not change
module boundaries or the ceiling. Full consumer CI and exact native KiCad were
not run.

The final pinned Alphus v0.0.2 re-sniff completed twelve profile plans/runs plus
catalog as 25 valid JSON outputs with empty stderr on a stable 4,787-path
snapshot. Source/test coverage remains dirty-tree freshness information, not
test execution evidence. The live release/catalog review found no newly
released gate to enable. APL-KT-033 remains the existing complaint; no new
complaint identity was established. See [Alphus gate history](ALPHUS_QUALITY_GATES.md)
and raw receipt `build/alphus-v0.0.2/pcb-drc-exclusion-schema62-final-resniff-20261209T1358Z/`.

## Current checkpoint — PCB measurement owner routes (2026-12-09 14:13 UTC)

The catalog/source-map audit found four unmapped predicate owners in the
existing schema-55 measurement route; the thermal-via owner had only a partial
fixture map. Added direct owner relationships for decoupling, protection-path,
track-width, reference-plane, and thermal-via rules, including every
catalogued fixture module and the shared saved-report replay suite. A
catalog-derived architecture guard now verifies those routes and their source
map inputs. No measurement, report, rule, or approval semantics changed.

The focused measurement, report replay, deterministic behavior, and CLI/MCP selection passed 126
tests; eight exact-native cases were deselected. The public template checkout was pinned for this
run at `ed89536f0dbbcb013145af2994fef41b2250143e`. Ruff, format, targeted strict Pyright, and
`git diff --check` passed. The targeted Alphus run completed six profile plans/runs plus catalog as
13 valid JSON outputs with empty stderr. Source/test coverage is 864 information rows (863
unverified, one incomplete, zero checked) on this dirty checkout. It is mapping/freshness metadata,
not execution evidence. See the
[measurement route](DESIGN_LINT_DATA_ROUTING.md#pcb-measurement-saved-report-replay-schema-55) and
[gate history](ALPHUS_QUALITY_GATES.md).

The source map now has 650 sources, 2,236 edges, and 920 unique test modules.
The active-rule audit leaves 13 unmapped PCB owners. Continue by comparing
those routes by reviewer decision and source-bound evidence; do not use module
size as the selection criterion.

## Current checkpoint — schema-44 inventory routes and Alphus catalog refresh (2026-12-09 15:08 UTC)

All six active schema-44 inventory/population predicate owners now map to their
catalogued fixture modules and the shared saved-report replay suite through a
catalog-derived architecture guard. The route uses the existing typed,
source-bound report and adds no new predicate or report field. A parity test
fixture was corrected to carry the selected board identity and the required
variant-presence source. The focused selection passed 100 tests, excluding
exact-native KiCad cases; Ruff, format, targeted strict Pyright, and diff
checks passed.

The route map now declares 655 sources, 2,283 edges, and 935 unique test
modules. The active-rule audit leaves eight PCB owners across seven modules
without direct source rows. Next route the switching-loop geometry owner,
then prioritize electrical-route DRC coverage and the mechanical/thermal
review owners by the reviewer decision and source evidence each consumes.
Avoid module movement driven only by line totals.

The full Alphus v0.0.2 profile sniff completed twelve plans and runs plus
catalog with 25 valid JSON outputs, no stderr, and stable 3,595 selected
inputs. The catalog has 62 selectors. The live v0.0.3 tag has the same exact
62 rule records; its feature-owned check morphology is useful architectural
reference, not a new gate. Current main's previously observed three
untagged candidates remain unavailable to enable from the released catalog.
APL-KT-033 continues without a new complaint ID. See
[Alphus gate history](ALPHUS_QUALITY_GATES.md), the
[schema-44 route](DESIGN_LINT_DATA_ROUTING.md),
and receipt build/alphus-v0.0.2/full-resniff-schema44-stable-20261209T1503Z/.

## Current checkpoint — differential-pair and signal-path DRC owner routes (2026-12-09 16:13 UTC)

The catalog-derived source/test guard now maps both active native DRC coverage
owners and all their fixture modules to `quality-gates.toml`. The live map has
666 sources, 2,366 edges, and 954 unique test modules. The focused DRC
regressions passed 109 tests with four exact-native cases skipped; the Docker
lane then passed all four native fault/control cases across pinned KiCad 10.0.0
and 10.0.5 images. The architecture guard passed, and the existing
switching-loop selector passed 34 tests. The native helper runs synthetic
fixtures in read-only containers with container networking disabled.

Five active PCB implementation sources remain unmapped: keepout intent,
mechanical edge clearance, RF antenna keepout, touch-pad reference clearance,
and explicit thermal-pad scope. Route keepout intent next, then reassess by
reviewer decision and available source-bound evidence. Full repository CI,
the full Alphus profile set, and fabricated-board continuity were not run.

## Current checkpoint — schema-60 PCB DRC replay and Alphus refresh (2026-12-09 16:49 UTC)

Complete schema-60-or-newer design-lint reports now replay differential-pair and signal-path DRC
findings through the existing requirement candidate owner. Retained typed coverage remains bound by
the existing project/native source identity checks; complete findings must match rule, subject,
message, evidence, and fingerprint, including an empty projection. Schema 59 and earlier preserve
their prior contract. No predicate, requirement status, disposition, source field, electrical
approval meaning, or module boundary changed. The route contract is in
[design-lint data routing](DESIGN_LINT_DATA_ROUTING.md#pcb-differential-pair-and-signal-path-drc-finding-replay-schema-60).

The focused report, owner-map, DRC, and switching-loop selection passed 83
tests with exact-native tests excluded. Ruff passed and `git diff --check`
passed. No size-driven split was made. Full consumer CI and exact native KiCad
were not run in this checkpoint.

The current source/test map has 676 sources, 2,400 edges, and 962 unique test
modules. Alphus v0.0.2 completed all twelve plans and runs plus catalog with 25
valid JSON outputs and empty stderr. The selected-input union contains 3,610
paths, including `quality-gates.toml` and `pyproject.toml`, and has the same
before/after SHA-256:
`d4cb5feb01765f8dfc8d9f95b79da99d24b659d594e4cd27f23468a402e6f1c5`.
Two concurrently modified architecture documents fell outside every selected
profile input and did not change the selected scan scope.

The pin and installed package resolve to published Alphus v0.0.2 commit
`3435f81aff7abac7716a5780d26319e8f314d61d`. Fresh live refs and isolated
catalogs show 62 identical selectors in v0.0.2 and v0.0.3. Current `main`
has 65 selectors, adding only the unreleased `argparse-precedence`,
`environment-boundary`, and `euler-rotation-matrix` candidates. No newly
released gate is ready to enable. The source/test profile reports 920 info
rows (919 unverified, one incomplete, zero checked); this is dirty-tree route
freshness, not execution coverage. APL-KT-033 remains the existing context
complaint; no new Alphus complaint ID was justified. APL-KT-016's
`default`/`default_factory` behavior was not probed.

Raw run and catalog evidence is in
`build/alphus-v0.0.2/pcb-drc-rule-coverage-replay-instrumented-resniff-20261209T164011Z/`.
The changed backlog and execution-plan documents during the scan were outside
the selected inputs. The next SA-05 route is mechanical-edge DRC coverage,
ranked by requirement and precedence evidence; keep the architecture choices
reviewer-driven rather than line-count-driven.

## SA-08 — source/test map refresh after mechanical-edge route (2026-12-09 16:55 UTC)

The full pinned v0.0.2 run immediately before the latest source-map-only edit
covered twelve profile plans/runs plus catalog as 25 valid JSON outputs with
empty stderr. Its source/test profile was then at 676 sources, 2,400 edges,
962 test modules, and 920 informational rows. The mechanical-edge route added
three source rows, 18 edges, and five unique test modules. Against the current
679-source, 2,418-edge, 967-test map, a fresh catalog plus source-test plan/run
completed as three valid JSON outputs with empty stderr and exit code zero.

The source-test snapshot included every mapped source and test path plus
`quality-gates.toml` and `pyproject.toml`: 1,648 paths with matching before/after
SHA-256 `de7e22d1428298277415ddcfaaf005e546518b283d71bfa204867ac30564a7c4`.
The latest result is 925 informational rows (924 unverified, one incomplete,
zero checked). These records describe dirty-checkout route freshness; they do
not establish test execution on a clean revision. The other eleven profile
results remain from the immediately preceding full run; only source/test map
relationships changed after it.

The focused report, architecture, source-map, and DRC selection passed 84
synthetic tests with exact-native tests excluded. Ruff and `git diff --check`
passed. The live pinned catalog remains at 62 selectors; v0.0.3 is identical,
and no additional released gate is available to enable. APL-KT-033 remains the
existing context complaint; no new complaint ID was added. APL-KT-016's
`default` versus `default_factory` behavior was not probed. No upstream contact
was made.

Raw catalog and source-test evidence:
`build/alphus-v0.0.2/latest-map-source-test-final-resniff-20261209T165335Z/`.

## SA-01 / SA-05 / SA-08 — schema-66 thermal-pad replay and full gate re-sniff (2026-12-09 17:33 UTC)

The PCB owner inventory is fully routed for the current 35 active rules. The
source/test map contains 690 sources, 2,519 source/test edges, and 982 unique
test modules. Thermal-pad scope now has a schema-66 saved-report route that
reuses the shared netlist scan and binds replay to the manifest identity and
authored thermal-via map. It checks the complete finding projection,
including empty output, while keeping legacy schemas and blocked dispositions
on their existing contracts.

The focused schema-66 report, CLI/MCP parity, catalog-derived owner-map, and
adjacent report-validation selection passed 116 tests with exact-native tests
excluded. Ruff check and formatting passed for the touched Python files.

The full v0.0.2 re-sniff covered all 12 configured profiles, with valid JSON
and empty stderr for all 25 catalog/plan/run outputs. Its 3,617 selected inputs
were stable at SHA-256
`f870476ab37fda0f6cf97b89647b780e403011827dd62db0d40c26067cc8ec13`.
Runtime types remain at 79 errors; Python style remains at 238 errors; the
correctly pinned Ruff 0.16.1 complexity scan reports the same 23 advisory
findings as the prior scan. The architecture-candidate count increased from
59 to 60 because the thermal additions form one low-confidence
`design_lint_pcb_thermal_*` filename family. This is an ownership review cue,
not a line-splitting task. Module-size candidates remain unchanged at three.

No active PCB owner route remains unmapped. Next work should compare the
remaining cross-domain architectural candidates by who owns the source data,
which service transforms it, how saved evidence can replay it, and which
reviewer decision it supports. Prefer source-bound route gaps and semantic
ownership problems over file-size or family-count advisories. No new Alphus
complaint identity was established.

## SA-05 / SA-08 — catalog-wide route audit and pinned re-sniff (2026-12-09 17:58 UTC)

The pinned and installed Alphus package remain v0.0.2 at
`3435f81aff7abac7716a5780d26319e8f314d61d`. The live version tags still end at
v0.0.3; the tag and current-main refs match the preceding catalog comparison.
v0.0.3 exposes the same 62 selectors as v0.0.2. Current `main` adds only the
unreleased candidates `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`; GitHub has no release entries. No new release-backed
gate was available to enable.

All twelve configured plans and runs plus the catalog completed as 25 valid
JSON outputs with empty stderr on HEAD `08d8d1334f5d8b0b058ff2bac494a1d844b05baa`.
All twelve run documents are identical to the previous accepted schema-66
scan. The selected input set contained 3,617 paths and stayed stable during
this scan. Results: runtime-types 79 errors, all with null structured
`path`/`line`; Python-style 238 errors (including the known
`pin_connectivity_models.py:40` `Field(default_factory=...)` false positive);
Pydantic practices 0; architecture candidates 60 warnings; input contracts 1
warning; complexity 23 warnings; test quality 0; module roles 0; CI workflows
0; shared utility duplication 0; module size 3 advisories; source/test
coverage 945 information rows (944 unverified and one incomplete aggregate).
Module-size findings remain review prompts, not a split instruction.

The current catalog-wide static map audit resolves every owner source and
fixture route for all 291 active design-lint rules across seven themes: 3,210
fixture references, zero unmapped owners, zero unresolved fixtures, and zero
missing owner-to-fixture edges. This is a declared route audit. The dirty
checkout's unverified source/test rows do not prove those tests ran against a
clean revision. Focused and native execution are represented separately in
their own receipts.

The scan refreshes existing complaints APL-KT-002, APL-KT-007, APL-KT-016,
and APL-KT-033 in the separate Alphus feedback bundle. The `default` versus
`default_factory` behavior probe was not repeated. No new complaint ID or
upstream submission was made. The full scan receipt is
`build/alphus-v0.0.2/goal-continuation-tag-resniff-20261209T1758Z/`.

## Active checkpoint — ProductRepository index identity (2026-12-09 19:12 UTC)

`ProductRepository` now gives its parts, interface, project, product-source,
and supporting-file maps named ID-keyed contracts and checks every key against
its contained identity. Retained catalog documents and product-record inputs
also reconcile the parts, interface, and product-source indexes to the exact
captured values. The generation route document and capability map now name this
owner. The focused route suite passed 15 tests, Ruff check/format passed, and
strict Pyright reported zero diagnostics for the production owner. No report
shape changed and no module was split. Continue SA-01 route selection by
reviewer decision loss, source replayability, owner, and consumers.

## Active checkpoint — post-route Alphus re-sniff (2026-12-09 19:16 UTC)

After the ProductRepository index contract change, the full pinned v0.0.2
sweep completed all twelve plans and runs plus catalog with 25 valid JSON
outputs, empty stderr, and a stable 3,619-path snapshot. All finding identities
match the immediately prior full scan. The source/test profile remains at 945
unverified relationships plus one incomplete aggregate and does not establish
execution on the dirty revision. Fresh upstream tags and main expose no new
released selector, so no gate was enabled. Complaint triage remains in the
separate external feedback bundle. Gate history is in
[Alphus quality-gate history](ALPHUS_QUALITY_GATES.md), with raw reports at
`build/alphus-v0.0.2/product-index-identity-route-resniff-20261209T1912Z/`.

## Active checkpoint — release project-record route identity (2026-12-09 19:32 UTC)

The release capture boundary now reconciles the complete `ProductRepository`
project index against the captured registry and requires its selected project
configuration selection to reuse the related capture's exact source objects.
Focused regressions cover both altered project records and independently
recreated source records. The source/test route is mapped to the focused
repository suite and release behavior suites. Continue SA-01 by auditing the
next high-consequence handoff where a consumer decision depends on multiple
captured authorities; keep source identity, policy, and derived index roles
distinct.

## SA-08 — post-owner gate re-sniff (2026-12-09 20:30 UTC)

The exact v0.0.2 dependency and installed distribution are unchanged. The latest
published release remains v0.0.3 with the same 62 selectors as the pin; current
main remains at 65 selectors with the same three unreleased candidates. No
release-backed gate is newly available. The twelve pinned profiles produced
valid JSON and empty stderr, but the selected Python snapshot changed during
the run, so this is a diagnostic snapshot rather than a stable finding
comparison. See the dated SA-08 backlog entry for profile counts and exact
input changes.

## SA-01 / SA-04 — hardware policy diagnostic boundary (2026-12-09 20:44 UTC)

The `kicad_tooling.hardware check` route is resolved as an ephemeral
`PRODUCT_POLICY` diagnostic. It calls the shared `product.check`, whose
repository inputs are checked for freshness, then checks generated-view drift
when policy passes. `ProductPolicyReport` already makes its policy lane and
`build_authorized: false` status explicit. It does not claim a stable
whole-checkout result or retain a receipt.

Keep this CLI report narrow; do not add a full-checkout source comparison to
`ProductPolicyReport`. The selected-project portable pipeline remains the
source-stable aggregate. The boundary is documented in
`PROJECT_STATIC_PIPELINE_DATA_ROUTING.md` and linked from the architecture map.
The retained `hardware.snapshot` and `verify-snapshot` route was resolved in
the snapshot identity and typed CLI checkpoints below; its source-capture and
artifact-integrity meanings remain separate.

## Completed checkpoint — snapshot identity route (2026-12-09 21:18 UTC)

The snapshot route now captures and rechecks the exact configured source path
map, commit, and porcelain status before creating retained output. This closes
the observed consistency windows between source hashing, Git identity, and
publication while keeping source identity separate from `verify_snapshot`'s
artifact-integrity-only result. Focused tests, Ruff, and strict Pyright pass.
The first full Alphus sweep flagged the new helper's concrete `set[str]`
parameter; it now uses `AbstractSet[str]`, and focused profile reruns show no
finding on `generation.py`. The full sweep remains a dirty-tree diagnostic, and
untracked Gerber route findings are left for their active owner. No Alphus
selector was enabled.

The downstream consumer review is completed in the typed CLI presentation
checkpoint below; source freshness, artifact integrity, authenticity, and
authorization remain separate decision facts.

## Active checkpoint — typed snapshot CLI presentation (2026-12-09 21:59 UTC)

The retained snapshot service already returns typed `SnapshotManifest` and
`SnapshotVerification` records, but the CLI text formatter converted them to
generic JSON-shaped mappings before presenting them. Snapshot text hid the
number of captured source paths; verification text named artifact integrity
without explicitly saying that it does not recheck current source freshness.

`hardware.py` now formats both typed results directly. Snapshot text shows the
source-path count and capture-time freshness boundary, while JSON continues to
carry the full path-to-digest inventory unchanged. Verification text labels
PASS as retained artifact-byte and inventory integrity only, and states that
source freshness and manifest authenticity are not checked. `quality-gates.toml`
maps this adapter to `tests/test_hardware_cli.py`; the source/test profile
reports the new source route as unverified because this checkout is dirty.

The CLI selection passed seven tests and two subtests. Ruff check/format, strict
Pyright for `hardware.py`, and Rumdl for the route document passed. The focused
source/test profile produced valid plan/run JSON and added one unverified
`hardware.py` record. No schema, CLI operation, MCP surface, or quality-gate
selector changed, and no module was split.

**Next route audit:** continue SA-01 through the next multi-authority reviewer
handoff. Keep authored policy, captured source facts, derived indexes, replay
evidence, and reviewer disposition as distinct owners before changing any
report schema.

## Active checkpoint — review handoff source-relation replay basis (2026-12-09 22:51 UTC)

`review-handoff` already labeled each saved overview `CURRENT`, `HISTORICAL`,
or `UNKNOWN` using the current declared-source hashes and selected project
manifest digest. The serialized packet kept the label but omitted that current
comparison basis, so an offline reader could not independently reproduce the
relation.

`project_source_identity.project_source_relation` now owns the shared
classification and verification history calls the same helper. A new frozen
`HandoffCurrentSourceIdentity` retains the exact manifest digest and
path-to-digest inventory as optional `ReviewHandoffReport.current_source_identity`.
The model validator recomputes both snapshot relations when the basis is
present. Existing schema-1 packets without the optional field remain readable;
the HTML summary identifies the retained basis and `handoff.json` contains the
full inventory. Freshness verification still checks the captured identity
before and after staged publication.

The focused handoff/history/CLI-MCP selection passed 45 tests. Ruff check and
format passed; targeted Pyright for the new identity and report-model owners
reported zero diagnostics. The latest full Alphus scan maps both handoff
surfaces but leaves all mapped source/test relations unverified on this dirty
checkout. Its detailed scan and separate complaint dispositions are recorded
in the gate history and external feedback ledger. No module split or new gate
was made.

**Next route audit:** resume the dependency-ranked SA-01/SA-03 report inventory
from the capability map, choosing the next route where an offline reviewer
cannot reconstruct a decision from retained source, policy, and evidence.

## Active checkpoint — supplier freshness comparison basis (2026-12-09 23:24 UTC)

The supplier analysis and timeline routes previously serialized a freshness
status and reason, but discarded the current comparison inputs. The canonical
`project_source_hashes.capture_source_inventory_comparison` service now returns
a typed `SourceInventoryComparisonBasis` that captures expected and observed
path digests plus missing/unavailable states. Each supplier report also retains
the current project manifest digest and declared-source inventory. Its model
validator checks the expected paths against the retained parts report and
replays the freshness result. The HTML identifies the current basis and leaves
the full map in the JSON receipt.

Supplier-analysis schema 4 and supplier-timeline schema 3 add the optional
compatibility path; schema versions 1–3 and 1–2 respectively remain readable
without the basis. Existing stale-input behavior and purchase/build authority
remain unchanged. No module split was made. The source-route, legacy-wire,
publication, and shared-freshness selection passed 71 tests. Ruff check and
format, targeted Pyright, Rumdl for the route page, and `git diff --check`
passed.

The post-change pinned Alphus catalog and all twelve profile plans/runs were
captured, but two full attempts saw the Python/policy inventory change during
execution. Their JSON is valid, but the results are provisional and do not set
a new baseline. The current catalog comparison found no new released selector;
no gate was enabled. Detailed counts, ref identity, complaint disposition, and
the v0.0.3 tag-versus-release correction are recorded in
`docs/ALPHUS_QUALITY_GATES.md` and the external complaint ledger.

The stable full v0.0.2 profile sweep is complete and recorded in the gate
history. Continue SA-01/SA-03 from the next highest-impact report route, ranked
by reviewer facts lost, replayability, ownership, and consuming surfaces. Keep
source-route declarations, replayable reports, test execution evidence, and
clean-revision proof distinct.

## Current checkpoint — supplier handoff outcome validation (2026-12-10 00:07 UTC)

`SupplierHandoffReport` now rejects status/evidence combinations that cannot
represent the submission operation. `PREPARED` carries no attempt receipt,
URL, or issues; `SENT` requires its receipt and supplier URL; `UNCERTAIN`
requires a receipt and issue detail without a URL; `BLOCKED` requires a receipt
and issue detail while allowing a URL if the supplier responded before final
freshness failed. State transitions construct a newly validated report. No
wire fields, schema version, retry behavior, CLI/MCP surface, or purchase/build
authority changed.

Submission also rereads the bounded `payload.json` disclosure copy and checks
it byte-for-byte against the canonical payload in the handoff plan. A changed
or missing review copy blocks submission before the durable attempt is
reserved.

The focused handoff/model-owner selection passed 16 tests and 30 subtests.
Ruff check/format and targeted Pyright passed with zero diagnostics, and Rumdl
passed for the route note. `quality-gates.toml` maps the service and model
owners to the behavior suite; the source/test profile declares both but marks
them `unverified` because this checkout is dirty. Current route-map counts are
698 owners, 2,549 edges, and 995 unique test modules.

The post-change Alphus profiles report 80 runtime-type errors and 250
Python-style errors, with no finding on the changed handoff owners; Pydantic
practices and test quality are clear. The stable full-profile snapshot remains
the 23:34 UTC run documented in the gate record. Continue SA-01/SA-03 by
selecting the next cross-domain saved decision from the capability map; keep
status separate from supporting evidence and continue avoiding size-driven
splits.

## Active checkpoint — native dependency replay (2026-12-10 01:32 UTC)

The missing offline dependency route is implemented. A focused wheelhouse owner
records exact wheel metadata, ABI tags, sizes, and SHA-256 values, creates a
deterministic hash-pinned requirements file, and revalidates the retained
wheelhouse. Native preparation installs from the captured files with network
access disabled. Runtime receipt schema 2 binds that inventory to the same
installed dependency set; schema-1 receipts remain readable. The verification
manifest selectively indexes the small `policy-deps/wheelhouse/` while
excluding the installed overlay. The 64 MiB limit, supported CPython/Linux
target, and `pip install --no-index --require-hashes` replay recipe are
documented. No module split or new CLI surface was added.

The wheelhouse/preparation/receipt/manifest selection passed 24 tests; related
review-manifest and Alphus policy checks passed nine. Ruff check/format,
`git diff --check`, and Pyright for the five production files passed. The
project-wide Pyright run remains red at 559 errors, so only the scoped result is
green. Full container/native execution was not run; the template-backed
container selection lacks `KICAD_TEMPLATE_ROOT` in this environment.

The fresh pinned v0.0.2 Alphus re-sniff completed all twelve profiles, plans,
and the catalog. Every non-coverage finding identity matches the latest v487
scan; source/test coverage adds four unverified rows for the new dirty route.
The pin stays at the exact v0.0.2 tag commit. v0.0.3 has the same 62 selectors;
main has only the same three unreleased candidates. No gate or complaint ID
changed. Profile evidence is recorded in `docs/ALPHUS_QUALITY_GATES.md`; the
cumulative complaint/evidence package is the external v488 bundle.

Continue with the next source-bound decision route. SA-09 remains dependent on
project-owned review evidence; the shared catalog does not gain a generic
reviewer or approval model from this tooling-only work.

## SA-08 — user-requested tag confirmation and re-sniff (2026-12-10 01:49 UTC)

The development dependency and active environment still resolve to Alphus
v0.0.2 at its exact tag commit. Live tag and branch refs are unchanged;
v0.0.2 and v0.0.3 still expose the same 62 selectors, while main has the same
three unreleased candidates. GitHub has no published release entry, so no new
release-backed gate was enabled.

The corrected full scan completed all 12 profile plans and runs plus catalog
with 25 valid JSON files and empty stderr. It reproduced the prior finding
identities. The source/test profile's 957 records remain unverified on the
dirty checkout. The first attempt used system Ruff 0.17.4 and failed the
configured version check; the `.venv/bin`-first rerun restored the existing
23 complexity warnings. No new Alphus complaint ID resulted, and the separate
v488 feedback package remains current. Detailed evidence is in
`docs/ALPHUS_QUALITY_GATES.md`.

Continue SA-01/SA-03 by ranking saved decision routes for missing retained
facts, replayability, ownership, and consumers. The generation-snapshot route
already preserves capture-time source identity separately from offline
artifact-integrity verification. SA-09 remains dependent on actual
project-owned part-review evidence.

## Active checkpoint — explicit project-test execution state (2026-12-10 02:09 UTC)

The selected-project pipeline previously allowed an empty command inventory to
report `project_tests.status=PASS`, which did not say whether tests had run.
`ProjectTestsReport.execution_state` now distinguishes `EXECUTED` from
`NOT_RUN` and validates that value against its frozen command inventory.
Payloads without the additive field remain readable and derive the state from
their commands. The CLI summary states when no suites ran; JSON and MCP retain
the typed state. No project test is made mandatory, and aggregate acceptance
behavior remains unchanged.

The focused model/CLI/source-route selection passed 21 tests; the quality-gate
catalog suite passed four. Ruff check/format and scoped Pyright passed, and
`git diff --check` passed. The broader MCP scope-parity and surface suites
could not initialize because `KICAD_TEMPLATE_ROOT` is unset; the populated
KiCAD-Test checkout was not used as a template substitute. The post-change
Alphus scan found no new count or issue in runtime types, Python style,
input-contracts, Pydantic, test quality, module roles, or CI reuse. The
architecture count remains 61; all messages include changed shared parse
budget context, and two family summaries also reflect changed source details.
See `docs/ALPHUS_QUALITY_GATES.md` for profile details and the comparison
caveat.

Next, continue SA-01/SA-03 by ranking saved decision routes for missing
retained facts, replayability, ownership, and consumers. Keep any future test
suite requirement in project-owned policy rather than inferring it from an
empty directory.

## Active checkpoint — Alphus pinned re-sniff and v0.1.0 branch audit (2026-12-10 02:19 UTC)

The exact v0.0.2 pin and installed metadata agree. All twelve profiles and the
catalog completed cleanly at the command level; only the three existing
finding-threshold profiles returned nonzero. The full results and complaint
interpretation are recorded in `docs/ALPHUS_QUALITY_GATES.md` and the external
v489 bundle.

The live `release/v0.1.0` branch is not tagged or published. Its 60 selectors
add none over v0.0.2, and the branch rejects this checkout's policy, so no
gate or dependency upgrade is ready. Continue SA-01/SA-03 at the next
source-bound decision route whose saved report cannot replay its facts.

## Active checkpoint — local rescue state matches findings (2026-12-10 02:52 UTC)

`LocalRescueReport` now enforces the link between `local_inspection` and its
retained findings: `NEEDS_REPAIR` requires a blocking finding, and `CLEAR`
allows review-only findings but no blocking finding. Its `UNVERIFIED_GLOBAL`
authority and schema-v1 JSON shape are unchanged. The model contract and
compatibility-owner regression passed; Ruff and scoped Pyright passed.

Three focused tests passed. Ten additional rescue integration cases could not
initialize without `KICAD_TEMPLATE_ROOT`. The fresh Alphus v0.0.2 catalog and
all twelve profile plans/runs matched the 02:19 counts; its 62-rule catalog
was identical, so no gate or complaint was added. See the latest checkpoint
in [the architecture backlog](ARCHITECTURE_BACKLOG.md) and the detailed scan
in [the Alphus gate record](ALPHUS_QUALITY_GATES.md).

Continue with the next route whose retained facts cannot reproduce its saved
status. Keep project-owned acceptance requirements in the project repository.

## Active checkpoint — project import status follows retained issues (2026-12-10 03:37 UTC)

`ProjectImportReport` now requires `PASS` exactly when its issue tuple is
empty, and `FAIL` exactly when at least one issue is retained. This matches
all successful and failed import producers while preserving the saved JSON
shape and review-required authority.

The focused model, import-publication, and source-hash selection passed 11
tests. Ruff and scoped Pyright passed. One full project-model architecture
test still fails on the existing ProjectConfig schema hash; its expectation
was left intact while the thermal-via and immutable-validation-index schema
origin is tracked separately.

The corrected v0.0.2 Alphus sweep used pinned Ruff 0.16.1 and produced 25 valid
JSON catalog/plan/run outputs with empty stderr. Counts: 80 runtime types,
253 Python style, 61 architecture warnings, 9 input-contract warnings, 23
complexity warnings, one shared-helper error, three module-size advisories,
and 964 source/test information records (963 unverified, one incomplete).
The catalog remains identical at 62 rules and live v0.0.2/v0.0.3/main refs
match the earlier audit; no new gate is ready to enable. See the current
[Alphus gate record](ALPHUS_QUALITY_GATES.md) and the latest external complaint
bundle v490.

Continue SA-01/SA-03 with the next saved decision route whose result cannot be
reproduced from its retained facts. Do not split modules to satisfy line
counts.

Next, close `ProjectScaffoldReport.status` over its retained issues using the
same domain-owned status rule as import receipts. Its only producer already
returns `PASS` with no issues and `FAIL` with a retained issue; keep the JSON
shape unchanged and add the architecture regression to the existing mapped
project-model suite.

## Active checkpoint — close project lifecycle report status routes (2026-12-10 04:00 UTC)

The shared typed status predicate now closes `ProjectScaffoldReport`,
`ProjectImportReport`, and `TemplateInventoryReport` over their retained issue
collections. The producers already used the same `PASS` iff issue-free rule;
the models now reject both contradictory directions. Issue element types,
report fields, import review requirements, and JSON shapes remain unchanged.
The helper is shared because three real producers consume the exact same
domain relation, not to satisfy a module size target. The route is documented
in [project report status routing](REPORT_STATUS_DATA_ROUTING.md).

The scoped model, inventory, import-publication, and source-hash selection
passed 17 tests; Ruff check/format, scoped Pyright, and the route-map review
passed. `project_models.py` is 493 lines after the shared helper moved to its
own owner; no line-count target drove the change. The previously observed
ProjectConfig schema-hash mismatch remains outside this selection and its
expected hash was not changed.

The corrected pinned v0.0.2 sweep completed all twelve profile plans and runs
plus catalog: 25 valid JSON outputs, empty stderr, and a stable 2,329-entry
worktree status digest. Counts are 80 runtime-type errors, 254 Python-style
errors, 61 architecture warnings, 10 input-contract warnings, 23 complexity
warnings, one shared-helper error, three module-size advisories, and 967
source/test information records (966 unverified, one incomplete). Pydantic
practices, test quality, module-role boundaries, and CI workflow reuse remain
clear.

The live v0.0.2 and v0.0.3 catalogs match at 62 selectors. Current `main`
(`2d23f9785210131b85be5ebddbea8e7f28c47f92`) has 65 selectors, with three
main-only additions: `argparse-precedence`, `environment-boundary`, and
`euler-rotation-matrix`. None is available from a tagged consumer release, so
no gate or dependency change is made. Existing Alphus complaint IDs were
refreshed in external bundle v491; the separate ledger remains outside this
repository. No upstream communication was sent.

**Next route:** audit `GovernanceLintReport.status` across its direct producer
and existing pipeline/native-summary construction sites before deciding
whether it satisfies the same issue-closure relation.

## Re-sniff qualification — concurrent source and policy edits (2026-12-10 04:21 UTC)

The latest twelve-profile pinned scan completed all 25 catalog/plan/run
commands with valid JSON and empty stderr. Its Git status digest was stable at
2,333 entries, but the selected-input manifest changed during the scan from
`eb01edf836a9c515d4332efed491194ebd78081840b1ef753af1c6f60b68109a` to
`da20c974ecd1e78badbe6bec301cd75c012f2ee2aaf6bda853b95790b6c2db12`. The
changed inputs were four Gerber X2 production modules. Earlier attempts also
observed edits to `quality-gates.toml` and Gerber X2 test modules. Because the
profiles ran over changing inputs, their results are not treated as one
coherent baseline; the prior complaint IDs are carried forward without fresh
profile revalidation.

The stable catalog comparison remains useful: v0.0.2 and v0.0.3 match at 62
selectors, while current main has 65 with three unreleased additions. No
release-backed gate can be enabled, and the v0.0.2 pin remains. Repeat the
full profile scan after the concurrent edits settle. No code or gate changes
were made to the Gerber X2 files in this task.

## Active checkpoint — close GovernanceLintReport status (2026-12-10 04:47 UTC)

The governance producer and static-pipeline capture-failure path now have a
matching model contract: `GovernanceLintReport.status` is `PASS` exactly when
its retained issue tuple is empty. The model reuses the typed invariant in
`hwrepo/report_status.py`. Constructor audit found one synthetic failed-stage
fixture with an empty issue tuple; the fixture now retains its failure reason.
No JSON field or schema changed.

The focused pipeline and native-summary architecture suites passed 23 tests;
Ruff and format checks passed, as did scoped Pyright for the production model
under the project interpreter. `quality-gates.toml` maps the new regression
route. The full pinned Alphus sweep completed 25 catalog/plan/run commands
with valid JSON, empty stderr, and stable input and worktree-status digests.
Its 972 source/test information records comprise 971 unverified relationships
and one incomplete aggregate, so this dirty checkout does not establish test
execution freshness.

Fresh remote tags show v0.0.2 and v0.0.3 catalogs identical at 62 selectors.
Current main has 65 selectors and no newer release tag is present. A separate
main-only Pydantic-profile trial returned zero findings. No new released gate
is ready to enable; the exact v0.0.2 pin remains. The corrected catalog audit
uses an environment whose installed commit metadata matches the v0.0.3 tag.

Continue with `GenerationReport.status`: inspect every constructor and confirm
that a failed report retains an issue before applying the shared relation.

## Active checkpoint — close GenerationReport status (2026-12-10 05:25 UTC)

`GenerationReport` now enforces the status relation already used by
`project_static_pipeline.generation_report`: it is `PASS` exactly when its
retained generation issues are empty. Direct constructors were audited and
failed cases retain their generation issue. The model uses the shared typed
invariant in `hwrepo/report_status.py`; its fields and JSON schema are
unchanged. The existing source/test map already routes the model to its
architecture and source-routing suites.

The focused regression selection passed 79 tests; Ruff check/format and
scoped Pyright passed. The broad selection exposed two unrelated existing
failures: a 521-line source-state model against a 500-line ceiling and a
schema-identity mismatch against concurrently dirty aggregate models. Neither
failure was changed or addressed by splitting modules.

The corrected pinned v0.0.2 Alphus re-sniff completed all twelve plans and runs
plus catalog as 25 valid JSON outputs with empty stderr using Ruff 0.16.1.
Before/after input and worktree digests matched. The selected-input manifest
contains 15,321 rows over 3,671 unique paths; the dirty worktree has 2,337
entries. Current source/test findings are 974 informational records (973
unverified, one incomplete), not evidence that mapped tests ran on a clean
revision. Detailed complaint dispositions remain outside KiCad-Tooling.

Fresh refs still show v0.0.2 and v0.0.3 at identical 62-selector catalogs;
main has three untagged additions. The candidate `argparse-precedence` trial
is unassessed on the dynamic hosted CI parser, `environment-boundary` requires
consumer-owned exact contracts, and `euler-rotation-matrix` does not match a
configured target here. No new gate is ready to enable; the v0.0.2 pin remains.

Continue with `ProjectStaticPipelineReport.status`: identify how the aggregate
status replays from its child stages and source-capture state before selecting
another validator.

## Active checkpoint — portable aggregate status (2026-12-10 05:51 UTC)

`ProjectStaticPipelineReport` now closes status over its five child stages and
the checkout comparison when source-bound: it is `PASS` exactly when every
stage passes and the comparison is `STABLE`. The pipeline carries typed stage
results until the checkout comparison is known. Legacy unbound reports remain
readable but cannot establish stability; the schema is unchanged. The focused
route selection passed 64 tests, and Ruff, format, strict Pyright, and the diff
check passed. A schema-hash assertion in the broader MCP selection remains a
known dirty aggregate-model mismatch and was not edited.

The post-change v0.0.2 Alphus catalog and all twelve profiles ran as 25 valid
JSON outputs with empty stderr. Live refs still show v0.0.3 as the newest
release and no new release-backed selector. The source manifest changed during
both profile windows due to concurrent Gerber X2 edits; the final focused
regression also changed after the last scan. Counts are provisional. Preserve
both receipts and repeat the sweep when those edits settle. The detailed
complaint ledger remains outside this repository.

Continue the report-route audit by whether each retained status can be
replayed from typed child outcomes, source identity, and policy state. Keep
module ownership ahead of physical line counts.

## Active checkpoint — repository-wide static aggregate status (2026-12-10)

`StaticPipelineReport` now replays source-bound `repository_static` status from
its six child reports, two command return codes, and stable source comparison.
Stable report source identity is bound to the before capture. The saved-report
compatibility path without `source_capture` remains readable. The source/test
map now routes the model to both its architecture suite and source-capture
suite. Six focused model regressions and all 19 source-capture tests passed;
Ruff, format, scoped CI-configured Pyright, and diff checks passed.

The post-route full Alphus v0.0.2 scan is stable across 15,340 profile/path
rows and 2,407 worktree entries. The source/test profile reports 978
unverified routes and one incomplete route, so it does not establish test
execution freshness on this dirty checkout. The dependency remains pinned to
the v0.0.2 commit; the released v0.0.3 catalog adds no selector over v0.0.2,
and current main's three reviewed additions remain outside the enabled gate
set. Exact counts and receipts are recorded in
`docs/ALPHUS_QUALITY_GATES.md`; complaint identities stay in the external
feedback ledger.

Continue with the next aggregate report whose producer defines a replayable
status basis. Preserve compatibility where evidence is optional and keep the
consumer's policy in its capability owner.

## Active checkpoint — schema-v2 verification status (2026-12-10)

`ProjectVerificationReport` now validates schema-v2 status from the producer's
selected-depth evidence in both directions. `FAIL` requires missing or
non-PASS required evidence; `ERROR` requires retained detail and is the only
status that may carry `error`. Schema-v1 reports remain readable. The existing
model-architecture and source/test route cover the change; the model suite
passed 31 tests, service tests passed 11, and MCP failure-receipt parity passed
one. Ruff, format, Pyright, and diff checks passed.

The next slice remains the composite-report/data-route audit. Keep evidence
and policy with their current capability owners, and defer physical module
splits until the desired data routes are decided.

## Active checkpoint — schema-v2 verification status and qualified Alphus sweep (2026-12-10 07:08 UTC)

`ProjectVerificationReport` schema 2 now validates status from selected-depth
evidence in both directions. `FAIL` needs missing or non-PASS required
evidence; `ERROR` requires detail and alone may carry `error`. Schema 1 stays
readable. The model suite passed 31 tests, project verification passed 11, and
MCP failure-receipt parity passed one; Ruff, format, and scoped Pyright checks
passed.

The qualified Alphus v0.0.2 sweep completed all twelve profiles with stable
inputs and pinned Ruff 0.16.1. Its 24 complexity warnings include one new
consumer-side candidate, `pcb_gerber_x2_regions.region_object_attributes`
(36 against the configured 30). Keep that with the current Gerber X2 feature
owner for a behavior-level review; it is not an upstream Alphus complaint and
does not authorize a module split. The detailed complaint ledger remains
external. Fresh release refs and catalog comparison found no newly released
gate to enable; the three main-only candidates remain unready. Full counts and
snapshot identities are recorded in
[`ALPHUS_QUALITY_GATES.md`](ALPHUS_QUALITY_GATES.md).

Continue SA-01/SA-03 by selecting the next composite report whose status can be
replayed from typed child outcomes, source identity, and policy. Keep capability
ownership ahead of file-count changes.

## Active checkpoint — sourcing status replay (2026-12-10 07:42 UTC)

`SourcingSnapshotReport` status now replays from the exact `PolicyIssue` set
produced by `sourcing.check`: catalog load errors, duplicate offer keys, and
unknown part references produce `FAIL`; an issue-free catalog check produces
`PASS`. The model uses the existing shared status contract. Schema fields,
version, and the non-authorizing purchasing/build boundary are unchanged.
`quality-gates.toml` maps the model owner to its status, architecture, producer,
and CLI/MCP parity tests.

The focused status, model, sourcing, catalog, and parity selections passed;
Ruff passed, and targeted strict Pyright on `sourcing_models.py` and
`report_status.py` reported zero diagnostics. The package-wide strict Pyright
run still reports 559 diagnostics on this dirty checkout. The source/test
coverage gate sees the new route. The full pinned Alphus sweep is recorded separately in
[`ALPHUS_QUALITY_GATES.md`](ALPHUS_QUALITY_GATES.md). No module was split.

**Next route:** continue the producer-first audit of source-bound report status
and reviewer decision facts; preserve saved-report compatibility and keep the
full Alphus complaint ledger outside this repository.

## Active checkpoint — Alphus pin, gate review, and route-drift re-sniff (2026-12-10 08:14 UTC)

The development dependency and installed environment remain pinned to Alphus
v0.0.2 at `3435f81aff7abac7716a5780d26319e8f314d61d`. Live remote refs still
resolve v0.0.3 to `997e4641c25339dcf31a510c3122aa50f8309ef1` and `main` to
`2d23f9785210131b85be5ebddbea8e7f28c47f92`. The v0.0.3 catalog still has no
selector absent from the pinned catalog, so no new release-backed gate is
ready to enable.

The latest qualified consumer scan remains the 07:33 UTC receipt. Three later
full re-sniffs at 07:54, 08:00, and 08:03 UTC were discarded because selected
source/test files changed during their profile windows. The current
`quality-gates.toml` snapshot is SHA-256
`b0529b285e2802d624c443f438648c129241babf1a5c0ac045f0fdc481c01cf6` and maps
732 owners to 2,661 edges and 1,034 test modules. It is newer than the
qualified scan, so those runs do not refresh finding totals or complaint
counts. The next full scan must use a stable source/test snapshot.

The external feedback bundle v498 preserves the six existing complaint IDs
and contains no new upstream complaint or selector. Its final ZIP has 2,227
members (1,750 unchanged v497 members and 477 additions), with its corrected
validation counts and SHA-256 sidecar. The complaint ledger remains outside
KiCad-Tooling. See [`ALPHUS_QUALITY_GATES.md`](ALPHUS_QUALITY_GATES.md) for the
scan qualification details. No module was split.

## Active checkpoint — template adoption stage status replay (2026-12-10 08:23 UTC)

Audited `TemplateAdoptReport` against all four producer branches in
`adoption.adopt` and its explicit CLI-only surface entry. The report retains
preflight, initialization, and portable acceptance outcomes, and the producer
sets `PASS` only when all three pass. The model now enforces that relation in
both directions, including saved JSON replay. Schema version, JSON fields,
`build_authorized=false`, and the surface exception are unchanged.

Added focused regressions for contradictory states and each retained failed or
unrun phase. The architecture ownership guard still verifies model identity
and unchanged JSON schema, the source/test map now routes both the model and
producer to their regressions, and the focused status/model/adoption/catalog
selection passed 25 tests. Targeted Pyright reported zero diagnostics; Ruff
format was applied after its check identified one formatting adjustment.
No module was split.

**Next route:** continue the source-bound report and decision-fact audit. Keep
the adoption receipt's summary boundary explicit; do not widen its schema to
copy child reports without a consumer that needs those facts.

The targeted Alphus v0.0.2 `source-test-coverage` run after the route-map
update found zero missing declarations, but also zero relationships checked
and 988 unverified because the checkout is dirty. It does not establish test
execution freshness or qualify a full re-sniff. The receipt and parsed summary
are under
`build/alphus-v0.0.2/template-adoption-route-map-20261210T0826Z/`. The current
map is 734 owners, 2,667 edges, and 1,037 test modules; `quality-gates.toml`
SHA-256 is
`cc48850a604c97f7417a8ad1eea6788c1ae57d9cd9a08600a938a1952ce4d54f`.

## Active checkpoint — adoption-stage order and corrected route mapping (2026-12-10 08:32 UTC)

The adoption model now rejects stage tuples that skip a producer phase, in
addition to requiring top-level `PASS` exactly for three passing stages. The
final focused model/adoption/catalog selection passes 28 tests; Ruff check and
format, targeted Pyright, and `git diff --check` pass.

Review removed a model-only test from the `adoption.py` source row because it
does not exercise that service. The corrected current map has 734 owners,
2,667 edges, and 1,038 unique test modules; its `quality-gates.toml` SHA-256 is
`ef1a658ca163b09a4304752dd9ac4c71148d424ce75c2a73b3da47e3cc78d446`. The
08:32 targeted source/test receipt reports zero missing routes, zero checked,
and 988 unverified because the worktree remains dirty. It does not establish
execution freshness or qualify the full scan.

## Active checkpoint — close product, repository, and docs policy (2026-12-10 10:07 UTC)

The producers `product.check`, `repository.check_repository`, and
`documentation.check` all derive `PASS`/`FAIL` from whether policy issues
remain after evaluation. Their typed report models now enforce that producer
relation on direct construction and saved-report parsing through the existing
`report_status.py` helper. The product `open_items` index remains independent
review guidance and can be non-empty alongside `PASS`; it does not authorize a
build. Documentation exceptions are applied before retaining issues. No wire
fields, report schemas, policy rules, or authorization meaning changed.

Added direct contradiction and JSON round-trip regressions for the three
models, updated the documentation owner dependency guard, and mapped the new
owners and documentation producer in `quality-gates.toml`. Two synthetic
native-summary children now retain policy issues for their `FAIL` status; no
project expectation was changed. The focused status, producer, static-pipeline,
native-summary, and surface selection passed 88 tests and two subtests. Ruff
check/format and scoped Pyright passed.

The pinned Alphus `source-test-coverage` profile completed with exit 0 and
empty stderr: 987 informational records, 986 unverified and one incomplete,
with no errors. The new and existing model routes are declared, but the dirty
checkout prevents revision-matched execution claims. Receipt:
`build/alphus-v0.0.2/status-contract-route-20261210T0953Z/`.

The follow-up pinned Python-gate scan parsed valid JSON for all three selected
profiles: `runtime-types` reported 83 findings, `python-style` 256, and
`pydantic-practices` zero. It identified the existing
`Variant.board_variants` `Field(default_factory=dict)` style complaint; that
metadata now lives in `Annotated` at the typed field, preserving the frozen
mapping and JSON object. The post-fix scan reports 255 Python-style findings,
with no finding in `product_models.py`; runtime-types remains at 83 and
Pydantic-practices remains clear. The focused model suite passed six tests,
Ruff check/format passed, and Pyright reported zero diagnostics. No gate
setting or external complaint record changed.

The 10:07 source/test-coverage recheck exited 0 with empty stderr and 987
informational findings, with zero errors. It confirms the route map still
resolves after the product-model field metadata cleanup; because the checkout
is dirty, it does not prove revision-matched test execution. Saved JSON is in
`build/alphus-v0.0.2/status-contract-followup-20261210T1007Z/`.

## Active checkpoint — bind foreign-PCB PASS to retained evidence (2026-12-10 10:24 UTC)

`foreign_pcb.convert_pcb` now emits schema 2 `ForeignPcbReport` values with the
captured typed `ToolchainRecord`. The model requires schema-2 `PASS` reports to
retain source and board digests, the selected runner, successful version and
conversion commands, an error-free native summary, and a passing dry-run
preview containing the captured board digest. It checks the observed version
against the retained record. Schema-1 receipts, including older successful
receipts without the snapshot, remain readable; failure receipts may retain
partial evidence. Build authorization remains false.

The route and report-status docs now state this contract and the schema-1
evidence limit. The surface capability record notes both CLI and MCP return
the same schema-2 service report. The model-ownership, surface-model, and
capability architecture selection passed 41 tests; Ruff check/format and
scoped Pyright passed. The model schema-hash guard records the intentional
versioned shape change.

The pinned Alphus re-sniff reported 83 runtime-type findings, 254 Python-style
findings (154 legacy-field findings), and zero Pydantic-practice findings.
There are no diagnostics in the changed foreign-PCB production or test files.
The source/test route gate exited 0 with 987 informational findings and no
errors; modified paths remain unverified because this checkout is dirty. Full
CLI/MCP conversion behavior still needs the separate public template checkout
selected through `KICAD_TEMPLATE_ROOT`.

**Next route:** continue the report-evidence audit, prioritizing contracts that
can preserve a source or policy snapshot without confusing saved evidence with
current-checkout freshness or engineering approval.

Continue the SA-01/SA-03 audit by choosing the next report whose saved status
can be reproduced from its retained evidence and policy. Keep model movement
and contract changes tied to a demonstrated consumer decision.
