# Capability and dependency map

This map describes where capabilities live today. It is an extension guide,
not a mandate to move working modules into new packages. Project repositories
own design files, requirements, per-project policy, and approvals. This package
owns reusable services, typed contracts, native adapters, and their regression
fixtures.
See the [architecture execution plan](ARCHITECTURE_EXECUTION_PLAN.md) for the
current work order and [architecture backlog](ARCHITECTURE_BACKLOG.md) for the
dated rationale behind it.

## Capability flow

```mermaid
flowchart TD
    CLI[CLI: __main__.py dispatcher and focused commands]
    MCP[MCP adapters: composed by mcp_server.py]
    CI[CI workflow: ci.py, ci_hosted.py, and ci_hosted_preview.py]
    OP[Capability orchestration]
    INTENT[Project manifest, contracts, and policy]
    NATIVE[Native evidence adapters]
    SERVICE[Typed domain services]
    REPORT[Typed reports, findings, and receipts]
    CLI --> OP
    MCP --> OP
    CI --> OP
    OP --> INTENT
    OP --> NATIVE
    OP --> SERVICE
    INTENT --> SERVICE
    NATIVE --> SERVICE
    SERVICE --> REPORT
    REPORT --> CLI
    REPORT --> MCP
    REPORT --> CI
```

An adapter validates transport-specific arguments and permissions, then calls
the same typed operation used by other surfaces. Operations select source
scope, check project intent and policy, request native evidence where needed,
and coordinate domain services. A domain predicate must not import or call a
CLI, MCP, browser, or CI surface. CI orchestration is allowed to call domain
services; domain predicates do not call back into CI.

## Code dependency direction

The previous flow describes how a request and its evidence move. The code
dependencies follow this separate direction:

```mermaid
flowchart TD
    SURFACE[CLI / MCP / CI adapters] --> OP[Application operations]
    OP --> DOMAIN[Domain services]
    OP --> EVIDENCE[Native and project evidence adapters]
    SURFACE --> CONTRACTS[Typed contracts and primitives]
    OP --> CONTRACTS
    DOMAIN --> CONTRACTS
    EVIDENCE --> CONTRACTS
```

The adapter layer translates transport inputs and permissions. Application
operations own orchestration and select the domain and evidence owners. Domain
and evidence modules use their typed contract owners; they do not import
application surfaces. Capability-specific domain-to-domain edges stay with
the owner descriptions and their focused architecture checks.

`surface.inspect_tool_surfaces` is a cross-surface inspection operation. Its
optional live mode composes the full MCP server only to read registered tool
names and parameter schemas; it never invokes a registered tool. It is not a
domain service. `hwrepo/models.py` is the shrink-only compatibility registry,
not a service owner. These two named modules are the only non-`mcp_*`
exceptions in the backend-to-surface import check.

## Owners and authority

Foreign PCB conversion keeps native command results in a read-only
`CommandEvidenceInventory` on its review-required report; the exact source,
toolchain, converted board, and preview closeout route is documented in
[foreign PCB conversion routing](FOREIGN_PCB_CONVERSION_DATA_ROUTING.md).

Saved PCB measurement findings are reconciled by `design_lint_report_pcb_measurement_validation.py`
from the typed measurement coverage reports. It calls the same canonical candidate translator used
during live evaluation and requires an exact finding projection for schema 55 onward; older reports
retain their compatibility behavior. The source and test route is documented in
[design-lint data routing](DESIGN_LINT_DATA_ROUTING.md#pcb-measurement-saved-report-replay-schema-55).
The source/test map connects all five measurement predicate owners to their catalogued fixture
suites and this replay test. The guard derives the expected routes from the active catalog; its
dirty-checkout freshness finding remains distinct from actual test execution.

| Capability                             | Primary owners                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               | Inputs and authority                                                                                                                                                                          | Output and surface                                                                                                                                                                                                                                                                                                                                                   |
| -------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Project discovery and selection        | `hwrepo/layout.py`, `hwrepo/discovery.py`, `selection.py`, `hwrepo/project_source_access.py`, repository catalog services                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    | Explicit project root, source-bound discovery policy and manifest snapshot, portable paths; `ProjectOwnedSourcePath` names absolute and repository-relative forms of a selected authored file | Resolved project scope to CLI, MCP, and CI operations; `load_registry` remains a compatibility projection                                                                                                                                                                                                                                                            |
| Project configuration provenance       | `hwrepo/catalog_source_models.py`, `hwrepo/catalog_source_documents.py`, `hwrepo/project_configuration_sources.py`, `hwrepo/project_configuration_identity_models.py`                                                                                                                                                                                                                                                                                                                                                                                                                                                        | Captured registry selection, exact project manifest and checks contract, and the selected toolchain-catalog bytes                                                                             | Shared capture plus role-tagged `ProjectConfigurationIdentity`; kept distinct from repository `SourceState` and project source-root hashes                                                                                                                                                                                                                           |
| Project-authored validation contracts  | `hwrepo/project_models.py`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   | Authored `ProjectConfig` and `ProjectTestContract`; `ProjectValidationContract` is a discriminated union over the five supported project validation kinds                                     | Typed validation variants preserve kind-specific requirements; `ProjectConfig` enforces that its project kind matches the selected validation contract                                                                                                                                                                                                               |
| Native toolchain                       | `hwrepo/native_toolchain_models.py`, `hwrepo/native_toolchain.py`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            | Expected version from the checked-in catalog and observed version from the selected CLI                                                                                                       | Exact toolchain record, resolved executable, and version assessment for native owners                                                                                                                                                                                                                                                                                |
| Native dependency preparation          | `hwrepo/native_dependency_models.py`, `hwrepo/native_dependency_wheelhouse.py`, `hwrepo/native_dependencies.py`; `native_deps.py` CLI adapter                                                                                                                                                                                                                                                                                                                                                                                                                                                                                | Strict request with checkout root, digest-pinned image, observed CPython ABI, and ignored `build/` destination                                                                                | Hash-locked target wheels are retained under `policy-deps/wheelhouse/`; the installed overlay and copied tooling stay outside the report artifact inventory                                                                                                                                                                                                          |
| Native capture                         | `hwrepo/native_project_validation.py`, `hwrepo/project_configuration_sources.py`, `native_project_check_models.py`, `native_project_validation_models.py`, `native_report_parsing.py`, `native_command.py`, KiCad-specific services and CI adapters                                                                                                                                                                                                                                                                                                                                                                          | Typed request, captured project configuration, declared project inputs, exact KiCad version and native output                                                                                 | Typed source-bound evidence with version, project-input hashes, and toolchain-catalog identity                                                                                                                                                                                                                                                                       |
| Native component-lint fixtures         | `ci_hosted_component_lint.py` coordinates; `ci_hosted_component_lint_models.py` owns fixture and run evidence; shared `ci_hosted_native_fixture_models.py` owns source and netlist evidence                                                                                                                                                                                                                                                                                                                                                                                                                                  | Typed relative fixture cases, expected subjects, project selection, and exact native version                                                                                                  | Source hash, command receipt digest, snapshot-backed paired netlist/ERC/lint evidence for hosted CI fixture acceptance                                                                                                                                                                                                                                               |
| Contract coaching                      | `hwrepo/contract_coach.py`, `electrical_project_context.py`, `contract_coach_models.py`, `electrical_netlist_evidence.py`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    | Named authored electrical context, observed netlist, project identity, and exact current source hashes                                                                                        | Non-authorizing `ContractCoachReport`, admitted only after identity checks                                                                                                                                                                                                                                                                                           |
| Design lint                            | `hwrepo/design_lint.py` facade; `design_lint_*` coordinators; connector no-connect evidence in `design_lint_connector_no_connect_evidence.py`; PCB text-report composition in `design_lint_pcb_report.py` with typed measurement, layout, and inventory section renderers; theme-owned predicates/models; electrical-contract identity in `electrical_contract_source_binding.py`; PCB source identity in `pcb_board_source_binding.py`; PCB fitted-reference map binding in `design_lint_pcb_component_inventory_policy.py`; `netlist_contract_models.py`                                                                   | Project-authored maps/policy plus admitted netlist, current contract identity, and native schematic or PCB evidence                                                                           | Catalogued findings and coverage through CLI, MCP, and CI                                                                                                                                                                                                                                                                                                            |
| Electrical analysis and simulation     | `hwrepo/electrical_*`, `netlist_contract_models.py`, `electrical_report_models.py`, `simulation_*`, `grounding_view.py`, `grounding_view_models.py` ([Grounding View route](GROUNDING_VIEW_DATA_ROUTING.md)), and their typed requirement/model owners                                                                                                                                                                                                                                                                                                                                                                       | Project-authored requirements, observed netlists, declared model inputs, tool-bound measurements                                                                                              | Analysis reports; no implicit approval or manufacturing decision                                                                                                                                                                                                                                                                                                     |
| Measured-series import                 | `hwrepo/measured_series.py` owns import and `MeasuredSeriesFreshnessEvidence`; `measured_series_models.py` owns channel and report contracts; shared `source_bound_receipt_publication.py` owns staged atomic publication                                                                                                                                                                                                                                                                                                                                                                                                    | Project-owned CSV captured as exact bytes and SHA-256, selected time/channel columns and units                                                                                                | Typed report and full-precision retained CSV; verifies staged source, report identity, artifacts, and live source before publishing the shared CLI/MCP operation                                                                                                                                                                                                     |
| Measured-run comparison                | `hwrepo/measured_comparison.py` coordinates; `measured_comparison_evidence.py` owns receipt admission, optional voltage evidence, and freshness; comparison models, interpolation, HTML, and shared publication retain their focused owners                                                                                                                                                                                                                                                                                                                                                                                  | Two successful measured receipts, selected exact channel, explicit time alignment, and optional paired captures/shared requirement                                                            | Schema-preserving comparison receipt; exact source, report, HTML, and staged artifact checks precede atomic CLI/MCP publication; stale-at-selection stays historical                                                                                                                                                                                                 |
| Physical voltage review                | `hwrepo/physical_voltage.py` owns typed review and freshness; `measured_channel_evidence.py` owns retained measurement and authored-record admission through `ProjectModelCapture` and `OptionalProjectModelRead`; `physical_voltage_models.py` owns capture, requirement, and report contracts                                                                                                                                                                                                                                                                                                                              | Selected measured-series receipt, exact capture record, optional authored requirement, and project-owned CSV                                                                                  | Exact decimal sample review with frozen artifact-map JSON and staged source-bound publication; shared CLI/MCP operation without physical-origin authentication or approval authority                                                                                                                                                                                 |
| Thermal review                         | `hwrepo/thermal_review.py` owns captured-input evaluation and `ThermalReviewFreshnessEvidence`; `measured_channel_evidence.py` owns retained measurement and authored-record admission through `ProjectModelCapture` and `OptionalProjectModelRead`; `thermal_review_models.py` owns capture, requirement, and report contracts                                                                                                                                                                                                                                                                                              | Selected measured-series receipt, exact capture record, optional authored requirement, and project-owned CSV                                                                                  | Exact Celsius sample review with frozen artifact-map JSON; verifies staged page, report, and inventory before shared CLI/MCP publication; no build authority                                                                                                                                                                                                         |
| Connectivity atlas                     | `hwrepo/connectivity_atlas.py`, `connectivity_atlas_models.py`, `connectivity_atlas_html.py`; native netlist admission in `hwrepo/native_netlist_evidence.py`                                                                                                                                                                                                                                                                                                                                                                                                                                                                | Current project source roots, selected versioned native summary, checked netlist and command receipts                                                                                         | Exact source-bound pin membership and searchable offline report; no inferred path or approval claim                                                                                                                                                                                                                                                                  |
| Authored power-tree view               | `hwrepo/power_tree_view.py`, `power_tree_view_models.py`, `power_tree_view_html.py`, `electrical_view_evidence.py`, `pcb_connectivity_evidence.py`                                                                                                                                                                                                                                                                                                                                                                                                                                                                           | Authored rail, retained analysis, current netlist, optional source-bound PCB snapshot                                                                                                         | Typed per-rail report; stale or unavailable evidence remains visible; no inferred power path or approval                                                                                                                                                                                                                                                             |
| PCB authored return-path view          | `hwrepo/pcb_return_path_view.py`, `pcb_return_path_view_models.py`, `pcb_connectivity_evidence.py` ([route](PCB_RETURN_PATH_VIEW_DATA_ROUTING.md))                                                                                                                                                                                                                                                                                                                                                                                                                                                                           | Authored return domain, saved electrical receipt, and retained PCB snapshot/probe/command evidence                                                                                            | Typed report preserves project, native, connectivity, endpoint, and output-map states separately; no claim of manufactured continuity or approval                                                                                                                                                                                                                    |
| Parts, CAD, BOM, and supplier analysis | `hwrepo/parts_*`, `parts_preparation_publication.py`, `part_picker_publication.py`, `part_selection_sources.py`, `auto_cad_models.py`, `part_selection_models.py`, `cad_bundle_inspection.py` (captured source bytes and bundle checks), `cad_library.py` (project import transaction), other `cad_*`, purchasing, supplier-analysis inputs and models, supplier comparison/timeline, `purchasing_models.PurchasingReportStatus`, `sourcing_models.SourcingSnapshotReport` and `sourcing.check` (issue-replayable local catalog validation), `bom_compare_models.BomComparisonReport`, and the staged `bom_compare.py` route | Project identity, reviewed CAD/parts, source hashes, saved supplier snapshots, explicit absent-input preconditions, and supplier intent                                                       | Typed selection, staged purchasing review, currency-separated comparison, ordered timeline, and source-bound handoff; supplier reports retain the current project identity and replayable expected/observed freshness comparison in schemas 4 and 3; digest inventories remain frozen; never authorizes purchase or build [route](SUPPLIER_ANALYSIS_DATA_ROUTING.md) |
| KiCad source-expression parsing        | `hwrepo/kicad_sexpr.py`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      | Raw KiCad schematic, board, footprint, symbol-library, and rule source                                                                                                                        | Typed spans/tokens and a read-only named property index consumed directly by source-domain services                                                                                                                                                                                                                                                                  |
| BOM/design cross-probe                 | `cross_probe_operation_models.py` owns the typed request; `cross_probe_admission.py` admits and revalidates receipts and retained evidence; `cross_probe.py` composes anchors and publishes; `cross_probe_reconciliation.py` owns location projection and variant population; `cross_probe_variant.py`, `cross_probe_board.py`, `cross_probe_schematic.py` own their source readers                                                                                                                                                                                                                                          | Current source hashes, admitted parts and findings receipts, retained drawings, and optional named-variant evidence                                                                           | `CrossProbeReport` and reversible local marker view through the shared typed operation used by CLI, MCP, and variant review; no approval or build authority                                                                                                                                                                                                          |
| Generated artifact access              | `hwrepo/artifact_access.py` validates configured scopes and owns typed `capture_artifact_digest`; `hwrepo/contracts.py` owns `StableFileRead`, `StableFileDigest`, `FileFingerprint`, and stable reads [route](GENERATED_ARTIFACT_ACCESS_DATA_ROUTING.md)                                                                                                                                                                                                                                                                                                                                                                    | Configured build scopes, exact bytes or stable streamed digests, and descriptor/path identity used for freshness checks                                                                       | Checked artifact paths, `ArtifactDigestCapture`, and tuple-compatible named file captures for services and adapters                                                                                                                                                                                                                                                  |
| Typed JSON boundary                    | `hwrepo/contracts.py` owns `parse_json_value`, `parse_model_text`, and model file reads; capability owners validate decoded values into their domain models                                                                                                                                                                                                                                                                                                                                                                                                                                                                  | Decoded JSON values with duplicate object keys and non-finite numbers rejected                                                                                                                | External GitHub API payloads are hashed after canonical JSON decoding, then validated into hosted API and report models                                                                                                                                                                                                                                              |
| Validated report receipts              | `hwrepo/report_receipt_access.py` owns `selected_report_receipt_path`, typed `bind_report_receipt_directory`, and exact-byte `read_report_receipt`; `parts_receipts.py` and `measured_series_receipts.py` own typed receipt readers; `review_overview_evidence.py` retains compatibility aliases [route](REPORT_RECEIPT_DATA_ROUTING.md)                                                                                                                                                                                                                                                                                     | Selected report path, typed directory-binding state, validated model type, and the exact regular-file bytes parsed                                                                            | `LoadedReportReceipt` binds path, report, and SHA-256; the directory result distinguishes MATCHED, DIFFERENT, and INVALID; fourteen internal consumers select paths and thirteen bind directory identity                                                                                                                                                             |
| Retained electrical evidence           | `hwrepo/electrical_evidence.py`, `electrical_evidence_contract_checks.py` coordinator, `electrical_netlist_contract_replay.py`, `electrical_pcb_retained_replay.py`; `electrical_artifact_access.py`, `report_receipt_access.py`, `pcb_test_access_board.py`                                                                                                                                                                                                                                                                                                                                                                 | Digest-bound report artifacts plus one stable current PCB capture for source freshness and optional footprint parsing                                                                         | Typed netlist and PCB replay owners return ordered check groups; PCB receipt artifacts and current board source are each captured once                                                                                                                                                                                                                               |
| Project source inventory               | hwrepo: `project_source_hashes.py`, `project_source_identity.py`, `evidence.py`, `source_state_models.py`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    | Root, declared roots, selected project manifest, or Git commit                                                                                                                                | Immutable `SourceHashInventory`, paired `CurrentProjectSourceIdentity`, and observed Git identity for verification                                                                                                                                                                                                                                                   |
| Repository source capture              | `hwrepo/source_state_models.py` owns `SourceStateCaptureResult` and `SourceStateCaptureComparison`; `hwrepo/evidence.capture_source_state` captures commit and tracked bytes; release, export, MCP, electrical, native validation/evidence, repository-static, readiness, and hosted candidate decisions retain typed outcomes [route](SOURCE_STATE_CAPTURE_DATA_ROUTING.md)                                                                                                                                                                                                                                                 | Git HEAD, tracked working-file digests, worktree status, committed blob digests, and before/after capture outcomes                                                                            | `CAPTURED` (clean or dirty), `INVALID`, or `UNAVAILABLE`; paired results derive `STABLE`, `CHANGED`, `INVALID`, or `UNAVAILABLE`; `source_state` remains compatibility-only                                                                                                                                                                                          |
| Source freshness comparison            | `source_state_models.py` owns comparison modes and `SourceInventoryFreshnessResult`; `project_source_hashes.compare_source_inventory_freshness` owns exact-inventory and expected-path comparisons; overview retains a compatibility adapter [route](SOURCE_FRESHNESS_DATA_ROUTING.md)                                                                                                                                                                                                                                                                                                                                       | Captured current source inventory plus receipt-recorded path-to-digest evidence                                                                                                               | Explicit CURRENT, STALE, or UNAVAILABLE result with a typed reason; consuming capability retains its own stale, reject, or report disposition                                                                                                                                                                                                                        |
| Project source reads and edits         | `hwrepo/project_source_access.py`, `bounded_file_content.py`; stable capture and fingerprint from `hwrepo/contracts.py`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      | Project scope, exact read bytes, final stat identity, validated authored text, and expected digest                                                                                            | Bounded reads and optimistic edits use named capture fields and share behavior across CLI and MCP                                                                                                                                                                                                                                                                    |
| Retained review snapshots              | `hwrepo/generation_snapshot_models.py` owns `SnapshotManifest` and `SnapshotVerification`; `hwrepo/generation.py` captures and rechecks the frozen `SourceHashInventory` and Git identity before publication, then verifies snapshots                                                                                                                                                                                                                                                                                                                                                                                        | Commit/tree state, source and artifact hashes, check states                                                                                                                                   | Artifact inventory and hash integrity only; no authenticity, source reconstruction, release approval, or MCP mapping                                                                                                                                                                                                                                                 |
| Documentation policy                   | `hwrepo/documentation_models.py`, `documentation.py`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         | Repository-authored roots and narrowly scoped, expiring exceptions                                                                                                                            | Typed Markdown graph findings through static and CI reports                                                                                                                                                                                                                                                                                                          |
| Governance contracts                   | `hwrepo/governance_models.py` owns team policy and project records; `hosted_governance_models.py` owns hosted API capture and report contracts; `governance_records.py` captures local authored bytes; `hosted_governance.py` evaluates read-only GitHub observations [route](HOSTED_GOVERNANCE_DATA_ROUTING.md)                                                                                                                                                                                                                                                                                                             | Exact local policy and record hashes plus ordered API payload digests and UTC observation intervals; sequential reads are explicitly non-atomic                                               | Typed hosted-control status and partial API uncertainty; no build, team-identity, or hardware approval authority                                                                                                                                                                                                                                                     |
| Project diagnostics and rescue         | `hwrepo/diagnostics_models.py`, `diagnostics.py` for project diagnosis, `diagnostics_import.py` for import diagnosis, `diagnostic_input_identity.py` and `diagnostic_input_identity_models.py`, `rescue.py`, `import_review_models.py`                                                                                                                                                                                                                                                                                                                                                                                       | Project/import observations and selected portable or native evidence                                                                                                                          | Typed coaching status follows blocking findings; rescue retains UNVERIFIED_GLOBAL; neither authorizes a build                                                                                                                                                                                                                                                        |
| Foreign PCB conversion                 | `hwrepo/foreign_pcb_models.py` owns `ForeignFormat` and `ForeignPcbReport`; `foreign_pcb.py` owns `ForeignPcbFreshnessEvidence` and conversion coordination; `mcp_conversion.py` adapts MCP input                                                                                                                                                                                                                                                                                                                                                                                                                            | Captured external-board bytes, exact selected toolchain record, converted-board digest, import-preview copy digests, and retained command evidence                                            | Review-required conversion report; source, toolchain, board, and preview are rechecked at closeout; CLI `template convert-pcb` and MCP `convert_pcb` share the route                                                                                                                                                                                                 |
| Template lifecycle                     | `hwrepo/template_models.py`, `template.py`, `initialization.py`, `adoption.py`, `generation_outputs.py`, `metrics.py`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        | Versioned template contract, declared paths, project selection, and authored upgrade catalog                                                                                                  | Non-authorizing preflight, bootstrap, adoption, upgrade, and metrics reports; `TemplateAdoptReport.status` replays from preflight, initialization, and portable-stage outcomes; generated schemas                                                                                                                                                                    |
| Product and release                    | `hwrepo/product.py`, `product_repository_models.py`, `product_source_inputs.py`, `product_netlist_identity.py`, `product_catalog_inputs.py`, `product_validation_inputs.py`, `product_models.py`, release contracts/reports/packages and repository services, `ci.py` orchestration                                                                                                                                                                                                                                                                                                                                          | Product hierarchy, captured supporting files, source-bound native identity comparison, authored release manifest, and generated evidence                                                      | Portable acceptance, staged product views, and release evidence through CI/CLI; supporting-file identities are rechecked through generation and release publication                                                                                                                                                                                                  |
| CLI surface                            | `__main__.py` command dispatcher and focused top-level command modules                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       | User arguments and local permissions                                                                                                                                                          | Calls typed operations and formats their results                                                                                                                                                                                                                                                                                                                     |
| MCP surface                            | `mcp_server.py` composition root; `mcp_response_models.py` owns MCP response contracts; capability-owned `mcp_*` registration adapters                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       | MCP request, capability permissions, scoped paths                                                                                                                                             | Calls typed operations and maps the same typed results                                                                                                                                                                                                                                                                                                               |
| Changed-path check planning            | `hwrepo/impact_models.py` owns `ImpactPlan` and discriminated scope requests; `hwrepo/impact_planning.py` owns Git/path resolution, selection, sharding, and `plan_impact`; `hwrepo/impact.py` owns changed-path-to-project mapping                                                                                                                                                                                                                                                                                                                                                                                          | Typed Git-diff, explicit-path, full-scope, or manual-selection request plus project and product catalogs                                                                                      | Fail-closed scope report; CLI `impact.build_plan`, MCP `plan_impact`, and hosted CI `plan_scope` adapt into the same operation without running checks                                                                                                                                                                                                                |
| Hosted CI                              | `ci_hosted.py`, `ci_hosted_*` including `ci_hosted_preview.py`, GitHub workflow and tool-surface registry                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    | Pinned environment and checked-out revision                                                                                                                                                   | Reproducible gates, annotations, and release artifacts                                                                                                                                                                                                                                                                                                               |

Mapped power-sequence source replay is owned by
`power_sequence_report_source_models.py` (saved contract),
`design_lint_power_sequence_report_sources.py` (capture and restore), and
`design_lint_report_power_sequence_validation.py` (rule validation).
`design_lint_report_power_validation.py` coordinates it with the other power
report routes; the generic source-bound validator delegates there. This keeps
the project-authored sequence map, native mismatch/cycle observations, and
report projection in the same capability route without changing rule policy.

`cad_source_transaction.py` owns the shared automatic-CAD and sourced-library
source-edit transaction, including source rollback and staged plan/diff/report
publication. The route contract is documented in
[`PART_SELECTION_DATA_ROUTING.md`](PART_SELECTION_DATA_ROUTING.md).

Connectivity Atlas and Power Tree View keep their evidence indexes under the
shared path-digest contract. Their report models copy and freeze source and
artifact maps, and the builders freeze artifact indexes added after rendering
before writing the JSON report. Connectivity Atlas stages both report files,
then rechecks captured configuration, project sources, and exact native
summary/netlist/command identity before publication. The serializer keeps
these maps as ordinary JSON objects; freshness checks remain owned by each
view operation.

External-protection admission in `hwrepo/external_protection.py` compares
contract-derived coverage with the current `ElectricalContractSourceIdentity`.
It shares the identity owner used by control-input and I²C heuristic coverage;
stale contract dispositions are blocked before findings are generated.

`ProjectSourceInventoryInput` retains the declared roots, captured inventory,
and one runtime-checked state: `MISSING`, `UNAVAILABLE`, or `EVALUATED`.
Unavailable captures require a non-empty issue and no hashes; evaluated
captures require a non-empty declared root, while an empty directory may
validly have an empty inventory. Git commit identity stays separate from the
current-checkout capture.

MCP file-access registration lives in `hwrepo/mcp_file_tools.py`. The
composition root passes the bound checkout, shared operation lock, permission
annotations, and edit opt-in. Artifact and project-source behavior remains in
`mcp_files.py` and `project_source_access.py`; the adapter preserves bounded
reads, digest-bound edit previews, and the separately gated apply operation.
MCP planning registration lives in `hwrepo/mcp_planning_tools.py`. It binds
changed-path planning and retained sourcing-snapshot inspection to the shared
planning service. Model-map draft creation belongs to the 3D model lifecycle
adapter, `hwrepo/mcp_3d_tools.py`, and remains conditional on export capability.
Both adapters keep their existing annotations and shared operation lock. MCP
handler registration now lives in focused capability adapters; `mcp_server.py`
defines only `create_server` and composes the bound checkout, source scopes,
shared operation lock, host permissions, and adapter registration order. Each
handler maps transport inputs and permissions to its shared typed operation;
domain decisions remain in that operation. The architecture suite guards this
composition boundary, so new tools belong in a capability adapter and are
registered through the root.

Project import preview, directory triage, diagnosis, and reviewed import
registration live in `hwrepo/mcp_import_tools.py`. The adapter keeps all source
resolution within the configured checkout/import roots, preserves the
pre-authorization symlink guard for directory scans, and retains the distinction
between read-only previews, receipt-producing diagnosis, and project writes
gated by `allow_writes`. Import behavior remains in the existing inventory,
workflow, review, and import services.

Design-lint inspection, report reconciliation, and rule-catalog discovery
register through `hwrepo/mcp_design_lint_tools.py`. Inspection and
reconciliation delegate to the same typed workflow used by the CLI and keep
native-summary and baseline-report validation in that workflow. The optional
`reconcile_design_lint_with_current_report` tool returns the exact report from
the same inspection, with report, source, policy, and changed-field digest
checks. Catalog lookup reads the packaged rule catalog without project
evidence. All four MCP tools remain read-only; lint findings are review
guidance and do not approve a design.

Model-map draft creation, static model inventory, assignment preview, reviewed
plan application, and native 3D export register through
`hwrepo/mcp_3d_tools.py`. The adapter delegates to the existing typed planning
and 3D workflow services and retains the independent export, edit, and check
gates. The five handlers remain guarded out of the composition root.

Parts preparation and selection register through `hwrepo/mcp_parts_tools.py`,
exact-source CAD review and import through `hwrepo/mcp_cad_tools.py`, and
supplier handoff preparation/submission through `hwrepo/mcp_supplier_tools.py`.
These adapters pass the bound checkout and shared operation lock to existing
typed services. Edit, export, native-check, download, and supplier-submission
authorities remain independent; preparing a handoff does not contact a
supplier. The composition root retains registration order and host gates, and
the public MCP/CLI surface contract is unchanged. `SupplierHandoffReport`
validates status-specific attempt, URL, and issue evidence; the handoff service
maps directly to its behavior/parity suite.
Before submission, it also verifies that the separate disclosure payload copy
matches the canonical payload embedded in the reviewed plan.

Supplier-handoff preparation and submission share a validated
`SupplierPartsReviewCapture` containing the selected report path, parsed
`PurchasingReport`, and digest of the exact bytes. The persisted plan and report
schemas remain unchanged. The complete source, payload, and single-attempt
submission route is mapped in
[`SUPPLIER_HANDOFF_DATA_ROUTING.md`](SUPPLIER_HANDOFF_DATA_ROUTING.md).
The plan keeps project-source hashes separate from source preconditions and
freezes both path/digest indexes through the shared source-state owner.

Project check execution and contract evidence registration live in
`hwrepo/mcp_verification_tools.py`. Contract inspection is read-only; native
and portable checks, diagnosis, contract capture, and selected-scope checks
remain behind `allow_checks`. The adapter calls the existing typed verification
and workflow services, preserving source-bound report validation and the
diagnostic receipt symlink guard. Shared run metadata is owned by
`hwrepo/diagnostic_journal_models.py`; its root and start time are represented
as an absolute `Path` and UTC `datetime`, with the existing string values
preserved in `run.json`. `hwrepo/diagnostic_journal.py` persists that versioned
model while operation reports remain in their capability-owned models.

Project interface and library catalog contracts are owned by
`hwrepo/interface_catalog_models.py` and
`hwrepo/library_catalog_models.py`. Their consumers in connector coverage,
governance, product, population, generation, release, and hosted CI import the
records from those owners. For these records, `models.py` preserves the legacy
compatibility exports. `hwrepo/catalog_source_documents.py` owns stable typed
catalog reads, exact-byte identities, and source freshness checks.
`hwrepo/product_catalog_inputs.py` captures the parts and interface catalogs
from one registry snapshot; product repository loading and generation retain
those same values. Product visualization writes the retained parts bytes and
records both catalog digests from that capture.

Product output projections live in `hwrepo/generation_outputs.py` and consume
the typed `ProductRepository` with its captured index and product identities.
Full output captures also retain the configured libraries catalog as a typed
`LibraryCatalogSource` in `hwrepo/library_catalog_source.py`; its path and digest
identify the exact bytes used for the library SBOM. Capture and freshness checks
are coordinated in `hwrepo/generation_output_inputs.py`, while the projector
consumes only the typed catalog and repository values. Snapshot source hashes
reuse that catalog digest, so the SBOM input and recorded source identity match.
The public `library_sbom(root)` and `expected_outputs(root, ...)` compatibility
adapters remain in the generation coordinator, outside the pure projection owner.
Release preparation passes its already validated repository capture into this
projector, so candidate outputs derive from the same repository snapshot used
to select projects and products.
`release_repository.ReleaseRepositoryCapture` verifies that the complete project
index is the record projection of that same captured registry. A selected
configuration scope must also reuse the exact per-project source objects in its
related capture; this prevents independently captured project facts from
crossing the release boundary.
`hwrepo/generation.py` owns publication, drift checks, and retained review
snapshot operations; `generation_snapshot_models.py` owns their typed
`SnapshotManifest` and `SnapshotVerification` contracts. A snapshot records
commit and worktree state, source and artifact hashes, and check states. Its
producer rechecks the exact configured source path map, commit, and porcelain
status before publication. Verification covers artifact inventory and hash
integrity only; it does not
establish authenticity, reconstruct source, or authorize a release. Repository
lookup maps and snapshot check/source/artifact inventories are defensive
read-only copies, so callers cannot mutate those captured indexes after model
validation. The [snapshot route](GENERATION_SNAPSHOT_DATA_ROUTING.md) records
the producer, manifest, verifier, and CLI ownership boundary.

`generation.generate` publishes the pure output projection through one
source-freshness boundary. It retains prior output bytes, atomically replaces
files, then rechecks the full captured input set; caught write or stale-source
failures restore prior files and remove outputs created by that attempt.
Unselected stale files remain for explicit drift review. Because outputs span
several directories, this is rollback on caught failures rather than
crash-atomic multi-file visibility. The user-facing contract is in
[`GENERATION_OUTPUT_DATA_ROUTING.md`](GENERATION_OUTPUT_DATA_ROUTING.md).

`DesignLintPolicy` is owned by `hwrepo/design_lint_policy_models.py`. Production
services, hosted-CI adapters, and scripts import it from that owner; the
compatibility registry remains available to external Python callers.

Product visualization parses its captured index bytes into a
`ProductIndexDocument` and passes that same document into shared-catalog
loading. Its frozen `ProductVisualFreshnessEvidence` retains the registry,
catalogs, index and product identities, project configuration selection, and
selected board-observation captures. The shared staged publisher verifies
these sources after report serialization before publishing the retained inputs,
HTML, and JSON report. The route is documented in
[`PRODUCT_VISUAL_DATA_ROUTING.md`](PRODUCT_VISUAL_DATA_ROUTING.md).

Prerelease lint selection is owned by `scripts/lint_gate_scope.py` and invoked
by the GitHub workflow. It validates annotated area/rule selectors, test paths,
and native fixture switches before emitting the pytest expression and lane
environment. Domain services remain independent of this CI adapter.

The names above are entry points and owner families, not an exhaustive file
inventory. Before adding a feature, follow its existing service imports and
`tool-surfaces.json`; extend the current owner when one exists. Keep source
requirements and per-project approvals in the project repository. Keep
synthetic failure/control inputs and reusable checks in this repository.

Prepared design-lint evaluation uses `hwrepo/component_roles.py` as the
component-role resolution owner. It binds role assignments to the observed
netlist and current authored role map before the evaluator consumes them.

## Representative operation routes

These are starting points for extending existing operations; the surface
registry remains the authoritative inventory of commands, MCP names, parity
tests, and adapter exceptions.
Each `surface-catalog` tag links a representative route to a live entry in
`tool-surfaces.json`; the script-only rehearsal route is marked `none`.

The prepared-corpus rehearsal is also script-only. `rehearsal_models.py` owns
its queue, inventory, and receipt shapes; `scripts/rehearse_corpus.py` owns
process execution and runner lifecycle state. It preserves each evaluated
tool's nonblank status label verbatim, while runner results use closed
`RUNNING`/`RECORDED`/`RUNNER_ERROR` states and summaries use `RECORDED` or
`INCOMPLETE`. Rehearsal receipts never authorize a build.

The selected-project portable pipeline freezes its test command inventory,
product-policy open-item map, and authored variant board map at their model
owners. Its route page records how these maps serialize and how empty test
discovery currently affects stage status.

| Operation                   | Shared entry point and inputs                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  | Result and effects                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 | Registered surface mapping                                                                                                                                                                                                                                                                                                             |
| --------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Project verification        | `project_verification.verify_request` composes portable/electrical stages; `project_verification_native.run_native_verification_stage` owns runner readiness, local/container execution, and source-bound native closeout; both receive typed requests/captured configuration                                                                                                                                                                                                                                                                                                                                                                                  | `ProjectVerificationReport`; schema 2 replays `PASS`, `FAIL`, and `ERROR` from selected-depth evidence and retained error detail; schema 1 remains readable                                                                                                                                                                                                                                                                                                                                                        | CLI `kicad_tooling.verify` and MCP `check_project` use the same operation; the old positional Python API adapts to its request [surface-catalog:project-verification; entry=`check_project`] [route](PROJECT_VERIFICATION_DATA_ROUTING.md)                                                                                             |
| Native playtest review      | `playtest_verification.assess_native_verification`: strict verification envelope, selected project root, and manifest path                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     | `NativeVerificationAssessment` distinguishes `VERIFIED`, coherent `REVIEW_REQUIRED`, and `INVALID`; a review requires matching source hashes and diagnosis, and never grants authorization                                                                                                                                                                                                                                                                                                                         | `scripts/playtest.py` only; this is a rehearsal adapter, not a product CLI or MCP operation [surface-catalog:none]                                                                                                                                                                                                                     |
| Project diagnostics         | `diagnostics.diagnose_project_request`, `diagnostics_import.diagnose_import_request`, `rescue.rescue_project_request`; typed requests carry project/source/toolchain and optional portable/native/BOM evidence                                                                                                                                                                                                                                                                                                                                                                                                                                                 | Versioned local `input-identity.json` records configuration and portable checkout hashes, captured native summary/artifacts, consumed netlist, BOM and catalog identities with explicit closeout state; public coaching schema unchanged                                                                                                                                                                                                                                                                           | Template CLI and MCP workflow route through the same request contracts; positional Python functions remain compatibility adapters [surface-catalog:diagnose-designs; entry=`diagnose_project`] [surface-catalog:rescue-project; entry=`rescue_project`]                                                                                |
| Portable project lane       | `portable_pipeline.run_portable_pipeline`: root plus the discriminated `RepositoryStaticPipelineRequest` or `ProjectStaticPipelineRequest`; scope owners are `repository_static_pipeline.py` and `project_static_pipeline.py`                                                                                                                                                                                                                                                                                                                                                                                                                                  | Full-scope `StaticPipelineReport` replays status from six child stages, successful `rumdl` and `mdrepo` commands, and a `STABLE` source comparison; its `source` must match the before-capture identity. Selected-project `ProjectStaticPipelineReport` returns `PASS` exactly when all child stages pass and checkout capture is `STABLE`; `project_tests.execution_state` distinguishes executed suites from none without making suites mandatory. Older reports may omit capture but cannot establish stability | CLI `ci.static_pipeline`, MCP `check_scope`, and template adoption call the same typed operation; the CLI wrapper keeps its compatibility signature [surface-catalog:scope-checks; entry=`check_scope`]; [project static route](PROJECT_STATIC_PIPELINE_DATA_ROUTING.md); [source capture route](SOURCE_STATE_CAPTURE_DATA_ROUTING.md) |
| Native project checks       | `native_project_check.run_native_project_check`: root plus `NativeProjectCheckRequest` (output, CLI, optional project IDs)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     | `CheckAllSummary` and per-project native evidence; writes only to the caller-scoped output directory                                                                                                                                                                                                                                                                                                                                                                                                               | `check_all`, `ci --kicad`, MCP native-scope, and project verification share the service [surface-catalog:native-scope-checks; entry=`check_native_scope`] [surface-catalog:project-verification; entry=`check_project`]                                                                                                                |
| Native project validation   | `native_project_validation.validate_project`: root plus `NativeProjectValidationRequest` (output, CLI, config path)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            | `ValidationSummary` from `native_project_validation_models.py`; runs exact native commands and binds artifacts to declared project source                                                                                                                                                                                                                                                                                                                                                                          | `native_project_check` and release operations call the service; `validate.py` adapts its CLI and legacy positional API [surface-catalog:low-level-policy-and-native-checks; entry=`kicad_tooling.validate`]                                                                                                                            |
| Native dependencies         | `native_dependencies.prepare_native_dependencies`: `NativeDependencyPreparationRequest` (checkout root, image, output)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         | The wheelhouse owner records package/version, target tags, hashes, and a generated requirements lock; the runtime receipt binds it to the exact installed overlay and copied tooling                                                                                                                                                                                                                                                                                                                               | Release preparation calls the service; `native_deps.py` keeps its CLI and positional compatibility adapter [surface-catalog:ci-planning-and-tooling; entry=`kicad_tooling.native_deps`]                                                                                                                                                |
| Toolchain assessment        | `native_toolchain.assessment(record, observed_version)`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        | `ToolchainAssessment` reports an exact declared/observed version match; it does not certify profile compatibility, native execution, or project correctness                                                                                                                                                                                                                                                                                                                                                        | `check_toolchain.py` CLI and compatibility import; no MCP mapping [surface-catalog:low-level-policy-and-native-checks; entry=`kicad_tooling.check_toolchain`]                                                                                                                                                                          |
| Governance lint             | `governance_lint.lint`: root and optional project IDs; typed discovery, policy, record, product, and evidence owners                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           | `GovernanceLintReport`; report schema 1 validates authored inputs and rechecks captured sources without claiming an atomic receipt                                                                                                                                                                                                                                                                                                                                                                                 | Governance CLI adapter, portable/native lanes, and project-policy consumers [surface-catalog:repository-audits; entry=`kicad_tooling.governance_audit`]                                                                                                                                                                                |
| Project selection           | `selection.select_projects`: `ProjectRegistry`, `ProjectSelector`, optional `ProductIndex`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     | Deterministic `ProjectRecord` tuple; rejects unknown or duplicate selections                                                                                                                                                                                                                                                                                                                                                                                                                                       | Used by selection-aware operations; see their mappings in `tool-surfaces.json` [surface-catalog:project-inventory; entry=`list_projects`] [surface-catalog:selected-project-record; entry=`get_project`]                                                                                                                               |
| Project detail              | `project_detail.read_project_detail`: repository root and `ProjectDetailRequest`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               | `McpProjectReport`; reads the registered manifest and optional authored check contract without side effects                                                                                                                                                                                                                                                                                                                                                                                                        | MCP `get_project`; response name remains compatible with its schema [surface-catalog:selected-project-record; entry=`get_project`]                                                                                                                                                                                                     |
| Comparison state            | `comparison_change.change_state`: same-typed optional baseline and candidate values                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            | `Change` in `comparison_change_models.py`; distinguishes added, removed, changed, and unchanged values                                                                                                                                                                                                                                                                                                                                                                                                             | Shared by BOM, board/product variant, and verification-history services; `bom_change.py` remains a compatibility export [surface-catalog:bom-comparison; entry=`compare_parts_bom`] [surface-catalog:verification-history; entry=`export_verification_history`]                                                                        |
| Product visual export       | `product_visual.build_product_visual`: root, selected product/variant, optional explicit electrical-receipt map                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                | `ProductVisualReport` keeps authored relations distinct from scoped board observations; `ProductVisualFreshnessEvidence` rechecks every selected input before staged atomic publication                                                                                                                                                                                                                                                                                                                            | CLI `kicad_tooling.product_visual` and MCP `export_product_visual` share the operation [surface-catalog:product-visual-review; entry=`export_product_visual`]; [route](PRODUCT_VISUAL_DATA_ROUTING.md)                                                                                                                                 |
| Findings-view export        | `findings_view.build_findings_view`: project root/ID, saved native summary, optional lint report                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               | `FindingsViewReport` freezes source and output digests as shared path/digest inventories; captured inputs are rechecked around staged publication, and saved evidence is read without rerunning native tools                                                                                                                                                                                                                                                                                                       | `findings-view`: CLI `kicad_tooling.findings_view` and MCP `export_findings_view` [surface-catalog:findings-view; entry=`export_findings_view`]                                                                                                                                                                                        |
| Connectivity atlas          | `connectivity_atlas.build_connectivity_atlas`: root, project ID, selected native-summary path, optional output                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 | `ConnectivityAtlasReport` retains current project-source hashes, native summary/netlist/command identities, and exact pin-to-net membership; staged publication rejects stale inputs; it infers no paths                                                                                                                                                                                                                                                                                                           | CLI `kicad_tooling.connectivity_atlas` and MCP `export_connectivity_atlas` share the operation [surface-catalog:connectivity-atlas; entry=`export_connectivity_atlas`]                                                                                                                                                                 |
| Authored power-tree view    | `power_tree_view.build_power_tree_view`: root, retained analysis receipt, exact authored rail ID, optional output                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              | `PowerTreeViewReport` combines authored source/load/budget records with retained netlist membership and optional source-bound PCB pads/copper; no power-path or approval claim                                                                                                                                                                                                                                                                                                                                     | CLI `kicad_tooling.power_tree_view` and MCP `export_power_tree_view` share the operation [surface-catalog:power-tree-view; entry=`export_power_tree_view`]                                                                                                                                                                             |
| Verification history        | `project_source_identity.current_project_source_identity` captures current source hashes with the selected project manifest; `verification_receipts.inspect_verification_output_manifest` returns a typed LOADED/MISSING/INVALID/UNAVAILABLE result; review overview and history keep their own policy [manifest route](VERIFICATION_MANIFEST_DATA_ROUTING.md); `verification_history_snapshot_models.SavedSnapshot` owns the loaded record shared by history, timeline, readiness, freshness, and review handoff; `verification_history.compare_verification_history` retains source identity plus selected snapshots and optional release/readiness receipts | `VerificationHistoryReport` schema 4 compares manifest status and typed named approvals separately from computed readiness and freshness; `artifact_comparison_available` prevents one-sided manifest selection from becoming artifact additions/removals; identity authentication remains `NOT_PROVIDED`; staged publication remains; catalog provenance stays separate from project-source changes                                                                                                               | CLI and MCP `export_verification_history` share the saved-evidence comparison service [surface-catalog:verification-history; entry=`export_verification_history`]; [route](VERIFICATION_HISTORY_DATA_ROUTING.md)                                                                                                                       |
| Verification timeline       | `verification_timeline.build_verification_timeline`; `verification_timeline_models.MAX_TIMELINE_POINTS` owns the shared point limit; frozen `VerificationTimelineFreshnessEvidence` retains current source identity and every ordered saved point                                                                                                                                                                                                                                                                                                                                                                                                              | Schemas 1–4 remain readable; schemas 2–4 validate each readiness transition against adjacent points; schema 4 also binds artifact-comparison availability to selected manifests; ancestry requires Git proof; report and HTML are reconstructed before staged atomic publication; no approval or authorization claim                                                                                                                                                                                               | CLI and MCP `export_verification_timeline` share the saved-point comparison service [surface-catalog:verification-timeline; entry=`export_verification_timeline`]; [route](VERIFICATION_TIMELINE_DATA_ROUTING.md)                                                                                                                      |
| Design lint inspection      | `design_lint_project_inspection.inspect_design_lint_request`; root plus `DesignLintInspectionRequest` (project ID and native summary path); `design_lint.py` retains the compatibility adapter                                                                                                                                                                                                                                                                                                                                                                                                                                                                 | `DesignLintReport`; combines project-owned policy with source-bound native evidence                                                                                                                                                                                                                                                                                                                                                                                                                                | CLI, MCP workflow, native project checks, and project verification call the same typed operation [surface-catalog:design-lint; entry=`inspect_design_lint`]                                                                                                                                                                            |
| Electrical analysis         | `electrical_runner.analyze_request`: root plus `ElectricalAnalysisRequest` (project, output, evidence, tools, runner)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          | `ElectricalAnalysisReport` and source-bound receipt under the configured build scope                                                                                                                                                                                                                                                                                                                                                                                                                               | CLI, MCP, verification, release preparation, and scope checks use the same operation [surface-catalog:electrical-analysis; entry=`analyze_electrical`] [surface-catalog:electrical-scope-checks; entry=`check_electrical_scope`]                                                                                                       |
| Parts preparation           | `parts_workflow.prepare_request` delegates to `parts_preparation_publication.publish_parts_order_review`; typed `PartsPreparationRequest` binds project, output, evidence, preferences, quantities, and runner                                                                                                                                                                                                                                                                                                                                                                                                                                                 | `PurchasingReport` freezes `source_hashes` and `input_hashes`; `PurchasingPreferences` uses a frozen `DigiKeySkuInventory`; the final receipt is staged, rechecked, and atomically published [parts order-review route](PARTS_ORDER_REVIEW_DATA_ROUTING.md)                                                                                                                                                                                                                                                        | CLI, MCP, and local assistant share the operation; MCP gates fresh checks and export permissions [surface-catalog:parts-preparation; entry=`prepare_parts`]                                                                                                                                                                            |
| Release readiness           | `release.check` and `release_readiness_view.capture_release_readiness`; captured `ReleaseManifest` and source                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  | Schema-4 receipt binds manifest release ID, status, and typed approval beside computed readiness; ID agreement is validated; identity authentication is `NOT_PROVIDED`; policy and source freshness barriers remain; read-only readiness check grants no release authorization; see [release approval data routing](RELEASE_APPROVAL_DATA_ROUTING.md)                                                                                                                                                              | `release-readiness`: CLI and `check_release` MCP [surface-catalog:release-readiness; entry=`check_release`]                                                                                                                                                                                                                            |
| Release archives            | `packaging.package`, `packaging.verify`, and `packaging.restore`; `release_package_models.py` owns `ReleasePackageIndex` and `ReleasePackageReport`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            | Commit-bound archive index plus package digest; fresh ignored ZIP/checkouts; verification runs no restored project code; see [release package data routing](RELEASE_PACKAGE_DATA_ROUTING.md)                                                                                                                                                                                                                                                                                                                       | `mcp_release.register_release_tools`; package and restore require export permission [surface-catalog:release-packaging; entry=`package_release`] [surface-catalog:package-verification; entry=`verify_package`] [surface-catalog:package-restore; entry=`restore_package`]                                                             |
| Retained review snapshots   | `generation.snapshot(root, output)` and `generation.verify_snapshot(output)`; contracts in `generation_snapshot_models.py`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     | `SnapshotManifest` freezes check/source/artifact inventories as path-keyed JSON objects; verification checks retained artifact inventory and hashes only                                                                                                                                                                                                                                                                                                                                                           | CLI `snapshot` and `verify-snapshot`; no MCP mapping [surface-catalog:catalog-snapshots; entry=`kicad_tooling.hardware snapshot`]                                                                                                                                                                                                      |
| Surface registry inspection | `surface.inspect_tool_surfaces`: project root and source-derived CLI/MCP declarations; `surface_models.py` owns the report                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     | `ToolSurfaceReport`; checks declaration coverage and core parity without running behavior tests or authorizing a build                                                                                                                                                                                                                                                                                                                                                                                             | CLI `kicad_tooling.surface` and MCP `inspect_tool_surfaces`; optional live mode inspects registration without executing tools [surface-catalog:surface-inventory; entry=`inspect_tool_surfaces`]                                                                                                                                       |

Product, measured, and connectivity report routes have dedicated records:
the CLI-only hardware check is an ephemeral `ProductPolicyReport`; see
[its routing note](PROJECT_STATIC_PIPELINE_DATA_ROUTING.md). Full-checkout
stability belongs to the portable project pipeline.
[Product Visual](PRODUCT_VISUAL_DATA_ROUTING.md) keeps authored product
relations separate from optional board observations; [Product Variant
BOM](PRODUCT_VARIANT_BOM_DATA_ROUTING.md) binds both selected views to one
source revision and stages the nested reports together; [Measured
Comparison](MEASURED_COMPARISON_DATA_ROUTING.md) retains exact run/source
identities and freezes its staged artifact inventory; [Connectivity
View](CONNECTIVITY_VIEW_DATA_ROUTING.md) joins exact authored net roles with
optional retained observation, freezes its source/artifact digest maps, and
passes an immutable `ConnectivityViewRequest` through both adapters. Its saved
CLI and MCP reports preserve the selected receipt path and digest.

Diagnostic `project_id` and `toolchain_id` values remain raw selectors until
their registry owners resolve them. Diagnose and rescue requests preserve
unknown or malformed selectors long enough to return repair findings such as
`RESCUE_SELECTION`; they are not canonical `Identifier` values at request
admission. `DiagnosticJournal` sanitizes the selector-derived directory prefix
but retains the raw project selector in journal metadata and exact scope. A
resolved registry record supplies the canonical identity for later operations.

Electrical chart export is a post-analysis projection owned by
`hwrepo/electrical_charts.py`. It reads the retained electrical report and
`requirements.json`; shared high-frequency context is projected only when the
authored `high_frequency` section has mode `required`. Pending and
not-applicable states yield no settings, and chart export does not rerun
simulation or change the saved analysis result. Retained inputs flow through
`hwrepo/electrical_artifact_access.py`, which verifies and parses the same
captured bytes. Waveform parsing accepts that byte buffer directly so the
samples and receipt digest refer to one source snapshot.

Project verification validates the aggregate identity boundary: the portable and native
selected-project records and the design-lint, electrical, and diagnostic child reports
must all match the root report project ID. A root `PASS` also rejects any included stage
whose status is not `PASS`. Schema 2 additionally requires stable portable capture and
all stages selected by the requested depth; schema 1 remains readable for historical
receipts.

Fresh release readiness reports retain the `SourceState` captured before
evaluation alongside the policy issues. They enforce that `PASS` has no policy
issues and `FAIL` has at least one. A source change during evaluation is
represented by a `RELEASE_SOURCE_CHANGED` issue and the report still identifies
the captured starting source. The source field remains optional when reading
historical saved readiness views created before it was added; those records are
not backfilled with the current checkout identity. The saved readiness view
separately retains selected-manifest and source-freshness evidence; its
computed outcome and receipt freshness remain distinct.

### Release evidence and archive route

The authored `ReleaseManifest` and evidence references belong to
`release_contract_models.py`. Export execution captures the project
`SourceState`, selected toolchain and settings, command records, and artifact
digests in `ReleaseExportReport`, owned by `release_report_models.py`. The
selected portable lane uses `ScopedReleasePortableReport`, which keeps its
source identity and selected project set beside `ProjectStaticPipelineReport`;
it cannot be admitted as the repository-wide static pipeline report.

The export report copies and freezes its command and artifact indexes when
validated. `CommandEvidenceInventory` and its JSON-object serializer are owned
with `CommandEvidence` in `command_evidence_models.py`; Contract Coach reuses
that command inventory type. Artifact hashes use the shared
`SerializedPathDigestInventory` contract. `ReleasePackageIndex` applies the
same path-digest contract to its payload inventory, so caller mutation cannot
change a retained release receipt and serialized fields remain JSON objects.

`release_export_contract.py` owns the exact command-name set and required
artifact inventory derived from `ReleaseExportSettings`. Export capture,
report construction/restoration, and export verification use this same
contract. A `PASS` report requires clean committed source, all expected
commands with successful captures, no issues, and the required named artifact
digests plus fabrication outputs. A `FAIL` report may have no policy issue
when the failure came from incomplete artifacts or source instability.

Timeout records use the shared
`command_evidence_models.command_evidence_for_timeout` constructor: code 124,
UTF-8-decoded partial output, and the capability's own diagnostic. Code 127
remains a process-start failure. The helper does not own command policy; each
consumer decides whether the operation was required and how its receipt
affects the result. See [command evidence data routing](COMMAND_EVIDENCE_DATA_ROUTING.md).

`packaging.package` first checks the authored manifest, then writes the source
commit, manifest path, and payload digests in `ReleasePackageIndex` before
verifying a restore in an isolated checkout. `ReleasePackageReport` records
the archive digest and source identity; a completed restore also returns its
destination in `restored_to`. Temporary verification restores clear that field
before returning. `build_authorized` remains false. Invalid or stale archives
raise an operation error: CLI reports a nonzero command exit, and MCP reports a
tool error without a success-shaped result. Both failures leave the requested
restore destination absent. Packaging and MCP workflow services import these
records from the release owners. The `models.py` registry re-exports the same
class objects for Python compatibility.

Project-configuration freshness is checked during native, electrical, export,
and release verification. `ProjectConfigurationSources.identity` names the
selected manifest, checks contract, and toolchain catalog with their captured
hashes and the selected project and toolchain IDs. Native `ValidationSummary`,
`ElectricalAnalysisReport`, and `ReleaseExportReport` schema 2 receipts retain
that identity while keeping `SourceState` separate; their schema 1 forms remain
readable for historical receipts. The release manifest and readiness report
continue to carry repository source identity and policy evidence. The schema 2
`ReleasePackageIndex` is the authoritative release handoff for one identity per
selected project, and restore compares those identities with the same fresh
configuration capture used to verify the restored release. A mismatch fails
before the restore destination is published.

### Release outcome and error channels

Readiness and export policy outcomes are typed reports. A readiness `FAIL`
prints or returns the same `ReleaseReadinessReport` with its captured source and
issues; the CLI exits 1, and MCP returns the structured report. Export returns
`ReleaseExportReport` for command or inventory failures as well as success.
Invalid arguments, stale configuration, and malformed archives remain
operation errors: the CLI reports an argument error and exits 2, while MCP
returns a tool error without a success-shaped report. Release preparation
returns a `ReleaseManifest` only after a complete candidate passes its checks;
pre-output validation failures leave no candidate directory. If execution
fails after the fresh output directory is created, the shared operation writes
`preparation-failure.json` there with the starting `SourceState`, the failure,
and SHA-256 references to retained regular files. Its inventory says when
symlinks or read errors prevented complete enumeration. The CLI exits 2 and
MCP returns a tool error that names the same receipt; neither returns a
success-shaped manifest. Command receipts remain in the ignored build scope.
These distinctions keep policy findings, precondition failures, and candidate
creation separate across the two surfaces.

The schema 3 failure receipt also records whether the retained-output tree was
stable across two no-follow observations around per-file stable reads. This is
a bounded consistency check, not an atomic filesystem snapshot; an unstable
inventory is always marked incomplete. See
[release preparation data routing](RELEASE_PREPARATION_DATA_ROUTING.md).

Release BOM population checks consume the typed `ReleaseExportReport` returned
by export verification. `capture_release_bom_population` reads the named BOM
once through the stable regular-file reader, checks those exact bytes against
the retained artifact digest, and returns a read-only reference-to-part map
with the export report identity, project, source commit, and assembly variant.
Release readiness and release preparation both compare that same captured
record against product population. The path-based
`verify_board_population` remains a compatibility adapter for direct callers;
production release routes use the report-bound source.

### Connector no-connect evidence route

`design_lint_candidate_input_preparation` admits schematic no-connect markers
through `source_bound_schematic_no_connect_markers`. It requires the geometry
coverage and scan to agree on source path, source SHA-256, source-tree
SHA-256, KiCad version, and sorted per-sheet source bindings, and it requires
retained netlist identity. The `SchematicNoConnectMarker` record keeps marker
UUID, source path and digest, sheet instance, coordinates, and exact matched
pins. `design_lint_candidate_aggregation` passes these typed records to
`design_lint_connector_no_connect_evidence.bind_schematic_no_connect_markers_to_connector_findings`.
That owner enriches connector peer-open and eligible footprint-only passive-pin
findings only for uniquely matched pins. The marker remains review evidence and
never suppresses a finding or supplies policy disposition. CLI and MCP share
the inspection operation; the mapped behavior and parity suites cover the
owner's three declared runtime routes.

### USB-C VBUS capacitor review route

`design_lint_project_contexts.usb_c_port_roster_context` reads the authored
electrical contract, captures its repository path and digest together as a
`UsbCPortRosterSourceIdentity`, and returns that with the typed
`UsbCPortRosterContext`. Project inspection rechecks that source before it
returns. The staged design-lint operation sends the admitted native netlist and
roster context through `design_lint_peer_scan.scan_peer_candidates` to
`design_lint_usb_c_candidates.usb_c_vbus_capacitance_candidates`; the
predicate owner `usb_c_vbus_review.usb_c_vbus_capacitance_gaps` produces the
typed port/capacitor observation, and
`design_lint_usb_c_vbus_candidate_evidence.py` projects the existing report
fields while retaining that observation. The catalog and normal finding
disposition path apply the project's review/block/off/ignore policy. CLI and
MCP use the same inspection operation. The exact-version native fixture lane
checks repeatable export, the missing-cap fault, and fitted-cap control.

This is a review heuristic from schematic identity and net assignments. It
does not establish a universal capacitance requirement, value, placement,
return geometry, copper continuity, or USB compliance.

### PCB 3D inventory, assignment, and export route

`three_d_models.py` owns static footprint-model inventory, authored model maps,
non-authorizing population plans, and 3D export receipts. The MCP list-input
DTO is owned by `mcp_3d_models.py`. `model_inventory.inspect_models` reads
placed board footprints against declared project assets;
`model_population.populate_models` binds map plans to board and manifest
digests and applies edits only from a retained reviewed plan. `three_d.generate`
captures exact runner, toolchain, source, command, and artifact evidence.
`kicad_tooling.visualize` and the MCP inventory, preview/apply, and export
operations use those same services. No receipt establishes physical fit or
manufacturing approval; the `tool-surfaces.json` registry holds parity details.
`ModelPopulationReport.model_sha256` is a copied, frozen path-to-digest
inventory derived from captured model-source bytes. The locked map separately
retains per-footprint assignments. The JSON shape and schema version remain
stable, and the report stays non-authorizing; see
[3D model population routing](MODEL_POPULATION_DATA_ROUTING.md).
`ThreeDReport` likewise freezes the captured project source, command-evidence,
and retained-artifact indexes after validation while preserving their JSON
object shape and schema version. See
[3D export data routing](THREE_D_EXPORT_DATA_ROUTING.md).
`three_d_gallery.finalize_gallery` returns a frozen `GalleryFinalization`
containing the final status, next actions, and the shared `PathDigestInventory`
path-to-SHA-256 contract. It copies and filters the incoming inventory rather
than mutating the caller's map, so the receipt builder receives those three
related outcomes through one named result.

Governance lint parses each shared catalog from one stable regular-file read.
Its parts, interface, library, and toolchain indexes retain that catalog's
repository path and SHA-256. `load_registry_snapshot` retains the repository
layout adapter source state and digest, discovery-policy identity, and each
project manifest's exact path and digest beside its typed value; `load_registry`
remains the compatibility projection. The operation uses the captured layout
for team-policy selection, library roots, and project configuration, then
rechecks the layout adapter, discovery policy, and every project manifest before
returning. The configured team policy is read once and passed to each
`GovernanceRecordReview`, which pairs its source identity with the exact
project-record bytes evaluated. `GovernanceSourceCapture` pairs the source
identity with the exact bytes used for team-policy and assignment parsing and
checks their SHA-256 binding; release approval receives a typed
`GovernanceRecordDocument`. Its final barrier also rechecks shared
catalogs and policy, the product index, selected project check contracts,
reviewed governance records, selected product records, selected library
evidence, production mechanical handoffs, project-source inventories, and
project-file membership. The report does not retain all input identities or
claim an atomic snapshot or durable provenance receipt. See the governance
routes in the architecture backlog and the
[governance data-routing decision](GOVERNANCE_LINT_DATA_ROUTING.md).

`governance_lint_scope.py` resolves the requested project set, its dependent
products, and the referenced part/interface/library/toolchain IDs into an
immutable `GovernanceLintProjectScope`. The coordinator sends each captured
registry entry and `GovernanceLintSharedInputs` through a
`GovernanceLintProjectPolicyRequest` to `governance_lint_project_policy.py`.
That owner returns project issues with the config document, governance-record
review, and source inventory that the coordinator needs for its final
freshness checks. `governance_lint_catalog_policy.py` consumes the captured
registry snapshot, shared catalog indexes, and project scope. It applies
library-path and release-policy rules repository-wide while restricting
interface, part, library, and toolchain record checks to selected dependencies.
`governance_lint.py` retains ordered orchestration and freshness coordination;
a caller audit found no current need to persist those input identities in the
public governance report.

`governance_lint_filesystem_inputs.py` owns library provenance/licensing and
mechanical handoff inputs. `project_source_hashes.py` owns declared source-file
inventories, while `project_file_membership.py` owns bounded KiCad project-file
discovery. `governance_records.py` provides their stable file identity.

These entries describe current routes and their typed request boundaries. The
legacy design-lint `inspect_summary` function maps its arguments into the typed
inspection request; project inspection owns source freshness and constructs a
`DesignLintEvaluationRequest`, while `evaluate_request` owns policy and finding
evaluation. The public `evaluate(...)` function remains a compatibility
adapter over that typed route.
The electrical `analyze` function remains a compatibility adapter; application
surfaces use `ElectricalAnalysisRequest`. Authored component contracts and
observed netlists are owned by `netlist_contract_models.py`; `models.py` and
`project_models.py` retain compatibility exports while production services
import the owner directly. The [electrical data-routing
decision](ELECTRICAL_ANALYSIS_DATA_ROUTING.md) records its authored-intent,
capture, evaluation, and receipt handoffs.
Diagnosis and rescue requests enforce the selected project, native/BOM pairing,
captured portable-report identity, and receipt checkout/project identity before
evaluation or receipt writes.
`electrical_netlist_evidence.admit_netlist_evidence` retains the complete
`ContractCoachReport` from `contract_coach_models.py` while checking project
and source identity before its observation reaches requirement predicates.
`models.py` retains its identity-compatible export. I²C, CAN, USB-C, and SPI state
dispatch belongs to
`electrical_bus_evaluation.evaluate_electrical_bus_requirements`. It receives
only those typed requirements and the admitted netlist, then delegates
calculations to the existing predicate owners. Requirement `mode` and netlist
evidence `state` are the discriminators for capture planning and evaluation;
the shared checker is bounded to the four active bus requirement models.
Pending and not-applicable reports retain their authored outcome. PCB return-path and test-access
stages similarly route through `electrical_pcb_evaluation` with
family-specific requests. The PCB evidence union retains `NOT_REQUESTED`,
`UNAVAILABLE` with capture context, and `OBSERVED` with the successful command
and typed snapshot. Capture remains in the operation, which preserves its
command index and snapshot receipt writes. Simulator version and case
evaluation now use `electrical_simulation_evaluation`; its request checks case
source hashes, and its result retains the exact version command, authored
cases, per-case commands, and findings. Project verification keeps its CLI
module as a thin adapter and retains the former positional Python call
while CLI and MCP construct `ProjectVerificationRequest` for the
capability-owned orchestrator. Parts preparation retains its positional
`prepare` adapter for existing callers. CLI, MCP, and the local assistant use
`PartsPreparationRequest`; `parts_preparation_publication` owns staged report
publication and final source/evidence freshness checks.

The contract-to-case projection lives in `electrical_simulation_cases` and
defines the shared order for fresh analysis, retained verification, source
binding, setup, diagnostics, charts, and hosted simulator selection.
`electrical.py` keeps a compatibility export; internal services import the
projection from its simulation-owned module.

## Project validation contract route

`project_models.ProjectValidationContract` is the named `TypeAlias` for the
`Annotated` union discriminated by `kind`. It is shared by `ProjectConfig` and
`ProjectTestContract`; Pydantic selects one of the five project-owned
validation records, and `ProjectConfig` additionally checks that its own kind
matches the selected record. Product, native verification, and project-policy
services narrow to the specific validation owner before reading kind-specific
fields. The alias describes authored intent only; captured project
configuration identity and source freshness remain owned by
`project_configuration_sources.py`.

PCB and schematic contract component/net indexes are detached and frozen
after model validation while preserving their JSON object shapes and schema
hashes. The comparison route and its source, policy, and approval boundaries
are detailed in
[project validation contract data routing](PROJECT_VALIDATION_CONTRACT_DATA_ROUTING.md).

## Product hierarchy source route

`product_source_inputs.capture_product_source` validates a `ProductRecord` and returns a named
`ProductSourceCapture` pairing its identity with the exact bytes whose digest it carries. The
tuple-returning `read_product_source` remains a compatibility adapter.
`ProductRepository.product_sources` keeps that identity alongside the parsed
product. Governance input capture reads the product index once and
passes its typed value plus the already captured part/interface catalogs into selected product
loading. Selected product records retain an explicit availability state and are rechecked before the
diagnostic returns. `product.product_occurrence_index` produces an immutable
`ProductOccurrenceIndex`; its typed instance paths use the empty string for the root and dot-joined
authored references for children. Generation, product visualization, saved BOM comparisons, and
release population checks pass that same source-bound index. The existing `product.occurrences`
function remains a compatibility projection. Product instance path values remain strings in report
JSON. Variant and revision BOM comparison share a read-only `VariantBomInstanceIndex` keyed by
`ProductInstancePath`; comparison report paths use the same domain type while retaining their string
JSON representation.

Ordinary product loading captures typed parts and interface catalog documents through
`product_catalog_inputs.capture_product_catalog_inputs`. `GenerationOutputInputs` retains that exact
pair beside its registry snapshot and rechecks both sources before output publication. Product
visualization passes the same documents to product validation, uses the captured parts bytes for
`parts-catalog.json`, and retains both catalog identities in its freshness owner through staged
publication. A stale catalog or selected receipt leaves no partial visual receipt.

`product_validation_inputs.capture_product_supporting_files` owns the selected
product's evidence-document and mechanical-drawing path set. Its frozen
`ProductSupportingFileCapture` records stable digests and explicit missing or
unavailable states. `validate_product` consumes that capture instead of
reopening files. `ProductRepository.product_supporting_files` retains captures
per product, and `require_sources_current` rechecks the product index, selected
product records, and the same supporting-file path sets. Generation and release
use this repository freshness boundary; Product Visual retains its selected
capture through staged publication and adds present support-file digests to its
source inventory. Missing references remain review issues, while a changed
support file invalidates the operation.

Product revision BOM comparison reloads both explicitly selected visual receipts and their retained
product/catalog/page artifacts through `product_revision_bom._load_view`. Its frozen
`ProductRevisionBomFreshnessEvidence` retains the two selected receipt paths and fully loaded saved
views, including the separately labeled current/historical source relation. The comparison stages
`index.html` and `comparison.json`, rechecks both saved views after serialization, then publishes
atomically. `ProductRevisionBomReport.artifacts_sha256` is a frozen
`SerializedPathDigestInventory`; its JSON object shape remains stable, and the generated-page digest
stays distinct from the two saved-view identities. Historical BOM projection uses each view's own
retained product and parts catalog.

Saved parts-receipt comparison uses `bom_compare.compare_bom` and the shared
`parts_receipts.read_parts_receipt` admission path. Frozen
`BomComparisonFreshnessEvidence` retains both parsed reports and exact report digests, then reloads
each report and retained netlist before publishing the staged HTML and JSON. Recorded source hashes
remain historical comparison data; this route intentionally does not require a current-source match.
The parts report has no variant identity, so the comparison reports `NOT_RECORDED` rather than
inferring a product variant.

Release variant resolution uses `layout.read_repository_layout` and the stable
product-source readers in `product_source_inputs.py`. It rechecks the captured
layout, index, and selected product records before returning the existing typed
`ReleaseVariant` values. `releasing.prepare` then validates those revisions
against its own product repository capture and binds candidate publication to
the clean Git source state.

The release CLI and MCP review workflow construct `ReleasePreparationRequest`
and call `releasing.prepare_request`. The legacy positional `releasing.prepare`
function only adapts its arguments into that request. The authored
`ReleaseManifest` and its JSON schema remain separate and unchanged.

## Schematic geometry candidate source identity

The schematic geometry, text-placement, and symbol-body candidate projectors
share `SchematicGeometrySourceIdentity`, owned by
`design_lint_schematic_geometry_candidate_evidence.py`. It retains the exact
child schematic path and digest, sheet-instance path, human-readable sheet
path, root schematic path and digest, and canonical source-tree digest. Each
projector turns that frozen identity into the established report fields at the
candidate boundary. Their serialized keys and order remain unchanged.

## Schematic hierarchical reference route

`schematic_geometry_source.schematic_instance_references` resolves each placed
symbol UUID to its exact project reference for one hierarchical sheet
occurrence. It returns a `SchematicInstanceReferenceResolution` owned by
`schematic_geometry_models.py`, with the source path and digest, project name,
sheet-instance path, a read-only reference index, and parse issues. The
schematic geometry tree checks the digest against the retained source bytes
before scanning; cross-probe uses the same resolution for symbol anchors. A
missing or ambiguous instance reference remains an issue and keeps geometry
coverage partial. The route changes no serialized report fields.

`SchematicGeometryCoverage` retains per-rule modes, coverage status, and
unsupported reasons as typed mapping fields. Its model copies and freezes each
mapping after validation and normalizes nested reason lists to tuples, so
coverage policy and evidence cannot change through a caller-held dictionary.
Field serializers still produce ordinary dictionaries for Python and JSON
dumps; the established coverage report shape is unchanged.

`design_lint_schematic_coverage.resolve_schematic_geometry_coverage` owns the
evaluation boundary for that report. It checks scan source bindings against
the canonical source-tree digest and, when available, current native source
hashes. It derives coverage from the current scan, netlist digest, and authored
rule modes, and blocks mismatched precomputed summaries. An opted-in geometry
rule without its current scan remains blocked; an already blocked scan result
is preserved when its mode and netlist context still match. This keeps
candidate scanning and reported coverage on one admitted route without adding
a report field.

`design_lint_report_schematic_evidence_validation.py` owns restored-report
reconciliation for scanned geometry. It compares the aggregate candidate
count against serialized findings for the closed `SchematicGeometryRuleId`
set, while the adjacent validator binds the scan's schematic tree and netlist
to the report's source inventory. Reconciliation runs only for `COMPLETE`,
`PARTIAL`, and `UNSUPPORTED` scans: `DISABLED` coverage deliberately reports
zero localized candidates even when rule-off findings remain visible. The
source binding is also retained for disabled scans that still have visible
rule-off findings.

`schematic_geometry_report_source_models.py` owns the schema-34 discriminated
rows for all eleven supported geometry observations. The adjacent projection
module captures/restores those rows and their full sheet-instance bindings.
Restored rows pass through `schematic_geometry_candidates` and the canonical
candidate projection validator, which checks rule, subject, message, evidence,
and fingerprint for every visible geometry finding. The source row is part of
report reconciliation, so a baseline comparison surfaces changes to retained
geometry facts even when aggregate coverage counts are unchanged. Schema 33
remains readable without these rows.

## Cross-probe schematic symbol-anchor route

`cross_probe_schematic.schematic_symbol_anchors` consumes an already captured
`VerifiedSchematicSourceTree` and returns a `SchematicSymbolAnchorResolution`
owned by `cross_probe_schematic_models.py`. The result binds the project and
root schematic context to a read-only reference-to-anchor index, issues, and
hashes for only the visited schematic sources. `COMPLETE`, `PARTIAL`, and
`BLOCKED` distinguish resolved hierarchy, retained mapping issues, and a
missing root source. `CrossProbeLocationEvidence` keeps this result intact and
checks its source hashes against the admitted project inventory before
projecting anchors. The 32 MiB cross-probe read bound and serialized report
fields remain unchanged.

`cross_probe_schematic.schematic_drawing_bindings` returns a
`SchematicDrawingBindingResolution` from the same model owner. It retains the
exact schematic drawing records, current hashes for sources used in binding,
the canonical inventory digest, a read-only sheet-instance index, and binding
issues. `COMPLETE`, `PARTIAL`, and `NOT_REQUESTED` distinguish a complete
unique map, a missing/stale/ambiguous mapping, and an input with no schematic
drawings. `CrossProbeLocationEvidence` keeps the resolution intact and checks
its source hashes before projecting the index. The legacy single-root SVG
fallback and published report fields remain unchanged.

## Cross-probe board-marker route

`cross_probe_board.resolve_cross_probe_board_markers` returns a
`CrossProbeBoardMarkerResolution` that binds the board path and SHA-256 to the
read-only footprint-anchor index. It also retains the exact findings-view
receipt, candidate PCB drawings, and explicit `UNAVAILABLE`, `UNIQUE`,
`AMBIGUOUS`, or `UNSUPPORTED` drawing state. A verified board with no
placements is `COMPLETE`; a missing or stale board is `BLOCKED`.
`CrossProbeLocationEvidence` retains this result and checks its board digest
against the admitted source inventory before reconciliation. Existing report
fields, marker behavior, and issue text remain unchanged.

## Part selection and CAD source preconditions

`part_selection_sources.py` owns the source set used by part selection,
automatic CAD assignment, and sourced CAD-library import. It consumes the
named `ModelSourceResolution` from `model_population_sources.py` and shared-root
policy functions from `model_population.py`; model paths, manifest slots, and
KiCad references remain separate fields. Its immutable
`PartCadSourceSnapshot` binds the project ID to declared project-source hashes,
catalog and policy inputs, registered project manifests, eligible reviewed CAD
assets, and the preferences path even when that file is absent. Freshness
checks recapture the same set and reject a different project or any changed,
added, removed, or newly present input.

`part_picker.py` retains its old private snapshot helpers only as local
compatibility projections. `auto_cad.py` and `cad_library.py` import the shared
capture and freshness owners directly. Persisted `PartSelectionMap`,
`AutoCadPlan`, and `CadImportPlan` keep their existing JSON object fields for
preconditions and output hashes; the in-memory maps are defensive read-only
copies. A null precondition still means the named optional source was absent
when the plan was reviewed. These plans authorize only their established
source-edit operations and do not imply electrical or physical approval.

`auto_cad_models.py` owns the automatic assignment item, source-index plan,
asset provenance, and non-authorizing report. The automatic CAD service, CAD
library adapter, and MCP adapters import these records from that owner;
`models.py` retains identity-compatible exports. Their existing JSON schemas
remain unchanged, and the provenance record continues to state that physical
fit was not verified.

`part_selection_models.py` owns the component snapshot, proposed source edits,
part-selection map, and picker/selection reports. The picker, CAD editor,
parts assistant, report view, and MCP adapters import these records from that
owner; `models.py` retains identity-compatible exports for existing Python
callers. Their JSON schemas are unchanged.

`part_selection_publication.py` owns the staged selection diff, locked map,
and rendered report. The source-edit transaction publishes the staged receipt
only after its final source-hash check; publication failure runs the existing
source rollback. CLI, MCP, and the local assistant return the operation's
report without a later adapter-owned save.

`cad_step.py` captures the exact source-cache bytes through the shared
`SourceHashInventory`, keyed by checkout-relative repository paths, and uses
that same inventory for its before/after freshness check. `CadStepReport` owns
the serialized artifact-digest inventory and a finite set of command names;
both maps are copied into read-only views at model validation and serialize as
JSON objects. The report still records review evidence only and keeps both
alignment and physical-fit approval false.

`cad_source.py` carries a `CadSourceCacheSelection` through cache lookup and
build, pairing the validated `CadSourceBundle` with its content-addressed cache
directory. The parts CLI, MCP workflow, local assistant, and STEP review route
through the same source owner. STEP review revalidates and compares both parts
of that selection before consuming the bundle. The complete source and evidence
flow is mapped in [`CAD_SOURCE_DATA_ROUTING.md`](CAD_SOURCE_DATA_ROUTING.md).

The complete reviewed-parts route from catalog eligibility through source
edits, product-population verification, and release approval is mapped in
[`PART_SELECTION_DATA_ROUTING.md`](PART_SELECTION_DATA_ROUTING.md).

## Remaining model owners and compatibility routes

| Contract family                 | Owner                              | Internal consumer             | Compatibility or evidence boundary                                                                                                                                                                                                                             |
| ------------------------------- | ---------------------------------- | ----------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Pinned schematic text metrics   | `schematic_text_metrics_models.py` | `schematic_text_geometry.py`  | Validates packaged version, native image identity, calibration metadata, and exact glyph set; its direct model round-trip is covered by `test_remaining_model_owners_architecture.py`, while overlap behavior is covered by `test_schematic_geometry_text.py`. |
| Product/netlist identity result | `netlist_identity_models.py`       | `product_netlist_identity.py` | Owns the named read-only netlist component index, field-name type, and report; the comparison owner consumes captured XML and the exact project configuration.                                                                                                 |
| Project CI matrix               | `ci_matrix_models.py`              | `ci_matrix.py`                | Typed project rows and the enclosing matrix keep their existing wire shape.                                                                                                                                                                                    |
| Native fault probes             | `fault_probe_models.py`            | `fault_probe.py`              | The report retains `not_for_manufacture=true`; it is test evidence only.                                                                                                                                                                                       |
| CI check outcomes               | `ci_check_models.py`               | Legacy Python callers         | Current production code has no consumers; the three supported record names remain identity-compatible exports.                                                                                                                                                 |

`product.py` owns product repository composition, product policy, and wiring
contract checks. `product_netlist_identity.py` owns native product identity
comparison over one captured netlist. Native validation and saved-evidence
verification import that owner directly; `product.py` preserves the established
path and captured-input function exports for Python callers.

`project_models.py` owns the discriminated `ProjectValidationContract` used by
product policy and native identity comparison, plus the concrete validation
records consumed by `native_project_validation.py` and `native_evidence.py`.

The schematic text-metrics route loads packaged `schematic-text-metrics.json`
through `schematic_text_geometry.schematic_text_metrics`, validates it with
`SchematicTextMetricsResource`, and supplies the cached typed measurements to
text-overlap evaluation. `tests/test_schematic_geometry_text.py` is the runtime
behavior route; `tests/test_remaining_model_owners_architecture.py` continues to
check static ownership, schema identity, and compatibility without claiming
runtime behavior coverage. Native SVG comparisons remain a separate
corroboration lane.

Product repository validation, visualization project identities, harness
observations, and native project validation share one
`ProjectConfigurationSelection` over the captured registry and toolchain
catalog. Related assembly and wiring-project contracts extend that same
capture. Native governance, repository, product, system-wiring, harness, and
netlist checks consume the selected project config without reopening its
manifest or checks contract. Scoped portable release verification also passes
the captured selection into repository validation and rechecks it before
returning.

`hwrepo/content_digest.py` owns SHA-256 for already captured bytes. Catalog
source documents import this lower-level helper directly; `evidence.py`
re-exports it for existing callers. This keeps catalog byte validation out of
the evidence service's import graph.

These owners use the shared primitive layer and remain independent of their
services. Production consumers import records from the owning modules;
`hwrepo/models.py` is now free of class definitions and retains its compatibility
exports. Architecture tests guard direct imports, module bounds, schema hashes,
and round trips. The current production import audit found no remaining imports
through this compatibility registry.

## Dependency rules

1. Adapters depend on typed operations and shared services. Services do not
   depend on adapters.
2. Project-authored intent and native observations remain separate inputs.
   A heuristic candidate is not an authored requirement or approval.
3. Native evidence records the exact source identity and supported tool
   version. A native check does not establish electrical or manufacturing
   approval by itself.
4. A design-lint rule has one predicate owner in its declared theme family.
   Coordinators may dispatch typed theme services but do not accumulate
   individual electrical predicates.
5. CLI, MCP, and CI expose the same typed operation unless
   `tool-surfaces.json` documents a narrow adapter exception.

`design_lint_report_models.py` validates source-bound lint reports, and
`design_lint_reconciliation_models.py` owns baseline/current comparison
records. Both retain source inventories through the shared serialized
path-to-digest contract and freeze them at model construction.

Project verification coordinates the typed portable and native services; it
no longer imports the `ci.py` or `check_all.py` CLI modules. Their public
positional functions remain compatibility adapters. Standalone diagnostics and
release preparation also call `project_static_pipeline.run_project_static_pipeline`
with `ProjectStaticPipelineRequest`; the CI wrapper stays a compatibility
adapter. Governance lint now owns
catalog and authored-policy evaluation under `hwrepo`; internal services share
`project_source_hashes.hash_project_sources` for declared input inventories.
`validate.hashes` remains a compatibility export. Single-project native
validation now lives in `native_project_validation.validate_project` and takes
`NativeProjectValidationRequest`; `validate.py` retains its CLI and positional
compatibility adapter.

The shared design-lint candidate aggregator passes the complete
`PcbCandidateInputs` group to `design_lint_pcb_candidates`. That coordinator
routes measurements, requirements, inventory, thermal-pad scope, and prepared
DRC candidates to their existing owners and returns the candidates with
derived peer identities. It does not own rule predicates, source binding, or
missing-evidence policy.

MCP registration can live in a capability-owned adapter when that keeps
`mcp_server.py` focused on composition. For example,
`mcp_project_inventory.py` owns project inventory/detail registration.
`mcp_visualization_exports.py` coordinates registration for the layout,
product, and evidence adapters; `mcp_visualization_layout_exports.py` owns
the findings-view handler and calls the shared typed `build_findings_view`
service. These adapters keep startup permissions and transport argument
conversion at the edge, then call the shared typed service; they do not
duplicate domain evaluation. Release
checks and archive operations are registered by `mcp_release.py`; their
shared request, source-freshness, export, preparation, and archive workflow is
owned by `mcp_release_workflow.py`. `mcp_workflow.py` retains compatibility
exports for existing imports, while MCP release registration uses the release
owner directly.

`tests/test_capability_architecture.py` derives top-level CLI modules from the
surface registry and scans every `hwrepo/**/*.py` backend module except the
MCP-prefixed adapters and the two named boundaries above. It detects static
absolute or relative imports of CLI, CI, and MCP composition surfaces. New
backend modules enter the check automatically. The registered `validate.py`
CLI keeps a narrow compatibility exception, while capability owners use
`native_toolchain`, `native_project_validation`, `native_report_parsing`, and
`native_command` directly. The check does not detect dynamic imports or enforce
every domain-to-domain edge. Purchasing preferences uses the same
project-source operations as MCP through its transport-neutral owner. The
rule-catalog architecture suites verify that active owners resolve to
theme-owned functions and guard fixture reachability and theme markers. Other
architecture suites check module size, native version lanes, and surface
parity.
`tests/test_design_lint_architecture_candidate_source_registry.py` also checks
that candidate source records remain typed and that rule identity and report
evidence are projected and validated from the same record across all
design-lint candidate modules. Its production scan requires candidate
construction to use the validated `from_source_evidence` factory.

## Design-lint field-validation evidence route

`DesignLintRuleMetadata.field_validation_evidence` binds each reviewed,
repository-relative evidence path to its content digest when a rule claims
`field_validated` maturity. The field uses the shared `PathDigestInventory`
contract and `freeze_path_digest_inventory` owner; validation rejects unsafe
paths before retaining a read-only copy. `SerializedPathDigestInventory`
keeps Python and JSON dumps in the existing path-to-digest mapping shape. This
is tool-owned catalog provenance, separate from project rule modes and
engineering approval. Focused regressions cover admission, mutation
rejection, and serialization.

## Audited catalog-to-surface design-lint routes

These end-to-end audits identify distinct input contracts while sharing
catalog disposition, report assembly, and CLI/MCP evaluation.

| Rule                                        | Authored/native input boundary                                                                                                                              | Predicate owner                                                                            | Limit of the result                                                                                                                            |
| ------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| `connector.mapped_supply_domains_share_net` | Source-matched connector coverage plus native schematic netlist                                                                                             | `design_lint_connectors_supply_domains.py#mapped_supply_domains_shared_net_candidates`     | Distinct authored domain labels on one net prompt review; they do not prove voltage incompatibility or a board fault.                          |
| `pcb.custom_drc_text_variable_review`       | Verified `.kicad_dru`, `.kicad_pro`, and `.kicad_pcb` paths/digests plus configured KiCad version                                                           | `pcb_dru_rule_review.py#text_variable_custom_drc_rule_candidates`                          | Reports unresolved text-variable use; it does not resolve values or certify DRC intent.                                                        |
| `pcb.schematic_pcb_value_mismatch`          | Source-bound schematic netlist and shared native PCB snapshot; named variants also require matching exports                                                 | `pcb_component_values.py#compare_schematic_pcb_values`                                     | Compares CAD value text; it does not establish component identity, assembly intent, or physical population.                                    |
| `pcb.schematic_pcb_pad_net_mismatch`        | Source-bound schematic pin assignments and shared native PCB pad snapshot, schema 12 through 18                                                             | `pcb_pad_net_comparison.py#compare_schematic_pcb_pad_nets`                                 | Compares exact same-reference/pin assignments; it does not infer copper continuity or physical conduction.                                     |
| `bus.usb_unmapped_multi_pin_topology`       | Native unsupported multi-pin USB topology plus current authored data-path map scope                                                                         | `usb_peer_unsupported_topology.py#unsupported_usb_multi_pin_path_candidates`               | Requests exact map coverage; it does not assert component conduction, a data path, or a defect.                                                |
| `bus.spi_generic_connector_triad_review`    | Exact native netlist and complete IC/connector inventories, plus optional source-matched connector-pin coverage                                             | `spi_generic_connector_candidates.py#generic_spi_connector_triads`                         | Partial/stale maps do not suppress review; a prompt does not prove connector identity or intended wiring.                                      |
| `connector.generic_peer_pin_all_open`       | Native netlist, complete peer-pin inventories, reviewed connector roles, and optional source-matched peer-assignment scope                                  | `connector_peer_pin_all_open.py#all_open_generic_connector_peer_pin_candidates`            | An open generic contact prompts review; it does not prove required wiring or electrical approval.                                              |
| `connector.generic_peer_pin_open_outlier`   | Native netlist, complete peer-pin inventory and native metadata, exact peer identity or matched PART_ID, shared anchors, optional source-matched peer scope | `connector_numeric_peer_open_outliers.py#generic_numeric_connector_peer_pin_open_outliers` | Numeric-only open contacts prompt pinout review; retained similarity evidence does not establish a required connection or electrical approval. |
| `connector.peer_pin_assignment_divergence`  | Fully assigned generic peer pins, exact-symbol or PART_ID identity, and any reviewed comparison scope or required common anchor                             | `connector_peer_pin_findings.py#connector_peer_pin_assignment_divergences`                 | Differing assignments prompt review; similarity and anchors do not establish a required connection.                                            |

Each route reaches project inspection, typed candidate generation, the shared
`evaluate_request` disposition service, and report assembly. CLI and MCP
inspection and reconciliation use the same typed services. Their route detail
and focused synthetic regressions are in `DESIGN_LINT_DATA_ROUTING.md`.
`design_lint_reconciliation.py` owns finding and report-context comparison.
It ignores only generated PCB geometry run IDs when comparing semantic evidence;
snapshot digests and all other report fields still participate.

The `connector.generic_peer_pin_all_open` report route uses
`connector_peer_pin_report_source_models.py` for serialized source rows,
`connector_peer_pin_report_candidates.py` for stable reconstruction, and
`design_lint_report_connector_peer_pin_validation.py` for exact finding
comparison. Candidate policy and disposition remain in design-lint evaluation;
the report validator checks source and projection identity only. The schema-23
source-row boundary and schema-22 compatibility are specified in
[`DESIGN_LINT_DATA_ROUTING.md`](DESIGN_LINT_DATA_ROUTING.md).

The `connector.generic_peer_pin_open_outlier` report route uses
`connector_peer_pin_report_source_models.py` for typed assignment, native pin
function and electrical type, peer identity, shared anchor, source-reviewed
comparison scope, and schematic no-connect marker rows.
`connector_numeric_peer_open_report_projection.py` supplies the common
candidate projection and renderer used to reconstruct report findings.
Schema 25 requires these source rows; schema 24 remains readable through its
prior count-based compatibility path. The report validator checks source
coverage against the native netlist digest and compares the complete finding
projection. The rule remains `REVIEW`: an open numeric-only contact is a
pinout-review prompt and does not establish a required connection.

The `connector.repeated_pin_function` report route retains the exact grouped
pin assignments, native per-pin symbol functions, and project-reviewed return
pins in `ConnectorRepeatedPinCandidateSource` from
`connector_peer_pin_models.py`. `connector_peer_candidate_evidence.py` owns
the shared live/report evidence projection;
`connector_peer_pin_report_candidates.py` owns the row conversion; and
`design_lint_report_connector_peer_pin_validation.py#validate_connector_repeated_pin_findings`
reconstructs and checks the complete finding projection. Schema 27 requires
the rows, while schema 26 keeps the previous count-based compatibility path.
The source addition preserves review context without changing detection or
electrical policy.

## Source-bound schematic-to-PCB component checks

The schematic-to-board inventory, population, value, and pad-net checks share
native PCB acquisition but keep their predicates and evidence owners separate.

| Stage                            | Owner                                                                                                                                              | Contract and boundary                                                                                                                                                  |
| -------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Project intake                   | `design_lint_project_inspection.py`                                                                                                                | Admits the native schematic netlist, authored policy, project identity, and source hashes.                                                                             |
| Shared native PCB capture        | `design_lint_pcb_geometry_capture.capture_pcb_geometry_source`                                                                                     | Verifies board identity, exact KiCad version/image, probe identity, refilled zones, command shape, and snapshot/command receipts; returns `PcbGeometrySourceEvidence`. |
| Shared inventory coordination    | `design_lint_pcb_component_inventory_scan.scan_pcb_component_inventory` and `pcb_component_inventory.evaluate_native_component_inventory_coverage` | Routes the same source receipt to inventory, population, value, and pad-net comparisons while retaining comparison-specific coverage states.                           |
| Pad-net predicate                | `pcb_pad_net_comparison.compare_schematic_pcb_pad_nets`                                                                                            | Compares exact schematic pin and native same-numbered pad assignments for matching references and footprints; supports snapshot schemas 12 through 18.                 |
| Pad-net candidate and projection | `design_lint_pcb_pad_net_candidates.py` and `design_lint_pcb_pad_net_candidate_evidence.py`                                                        | Projects either a mismatch or a blocked comparison with the shared source receipt.                                                                                     |
| Evaluation and surfaces          | `design_lint_evaluation.py` and the registered design-lint adapters                                                                                | Applies catalog policy/disposition and exposes the same typed route through CLI, MCP, and reconciliation.                                                              |

The inventory coordinator may report overall inventory coverage as complete
while an individual predicate comparison is blocked. Missing or stale shared
source evidence blocks the comparisons that depend on it; an explicit `off`
mode is disabled coverage. `pcb_variant_population_capture.capture_variant_population`
distinguishes a skipped scan (`DISABLED`) from a completed inspection with no
declared variants (`NOT_APPLICABLE`); partial exports remain diagnostic and
cannot be used as complete sources. The pad-net predicate does not infer
connector bonding, routed copper continuity, or physical conduction. The
detailed handoffs are recorded in
`DESIGN_LINT_DATA_ROUTING.md` and
`PCB_VARIANT_POPULATION_DATA_ROUTING.md`.

Both the pad-net comparison and touch-pad clearance service consume
`pcb_pad_net_comparison.schematic_pad_net_assignments`. Its named
`SchematicPadNetAssignments` mapping preserves case-folded component identity,
exact pin-number spelling, exact native net-name spelling, and explicit
unconnected pins, and is read-only. It is a derived projection of the admitted
netlist; authored clearance requirements and native PCB observations retain
their separate owners.

`PcbConnectivitySnapshot` owns the versioned native observation contract in
`pcb_connectivity_snapshot.py`. Its ordered validators separate schema-field
requirements from cross-observation relationships; a private read-only
`_PcbConnectivityIndex` carries normalized pad, via, zone, and track identities
between those checks. Zone references use a named case-folded key. Schema
requirements use their introduction version, so a later schema inherits
earlier inventory requirements without repeating an expanding version set.
Capture and receipt owners still verify the snapshot bytes against the board,
probe command, and source identities; the model validates internal evidence
consistency only.

Native PCB snapshot production belongs to `pcb_return_path_capture.py`. Its
`native_probe_source` assembles the ordered `native_pcb_probe*.py.in` parts;
`_decode_native_snapshot_payload` accepts only a JSON object represented by
recursive JSON value types. Capture adds the pinned image and assembled-probe
digest, strictly validates `PcbConnectivitySnapshot`, then compares board and
optional access, touch-clearance, and thermal-via request digests through the
typed snapshot fields. `pcb_connectivity_evidence.py` separately admits saved
receipts and checks their freshness for consuming routes. The native producer,
snapshot model, and saved-receipt admission remain distinct owners.

The standalone native prelude describes KiCad polygon construction and
collision with local protocols: filled-zone access returns a polygon set, the
constructor accepts the line chains and polygon sets used by capture, and
collision calls name the native shapes or points they consume. When a pad has
no effective shape, zone-island extraction reports no touch. The generated
`.py.in` source has a local architecture regression because Alphus's Python
profiles select `.py` files only. The KiCad 10 API references are
[`PAD`](https://docs.kicad.org/doxygen-python-10.0/classpcbnew_1_1PAD.html),
[`ZONE`](https://docs.kicad.org/doxygen-python-10.0/classpcbnew_1_1ZONE.html),
[`SHAPE`](https://docs.kicad.org/doxygen-python-10.0/classpcbnew_1_1SHAPE.html),
and [`SHAPE_POLY_SET`](https://docs.kicad.org/doxygen/classSHAPE__POLY__SET.html).

The USB unmapped-topology route keeps the unsupported path and typed authored
map input on `UsbUnmappedMultiPinTopologyCandidate`. Its evidence mapping is a
theme-owned projection in `design_lint_usb_unmapped_topology_candidate_evidence.py`;
the scanner still owns applicability and the finding's wording. Evaluation
applies the configured review/block/off mode after candidate construction. The
prompt asks for project-authored coverage and does not establish pass-through
behavior, a confirmed path, or an electrical defect.

## Named-variant PCB position-export route

`pcb_variant_position_export.py` owns `PcbVariantPositionExport`. It parses a
stable regular-file read, hashes those exact bytes, and exposes references plus
an immutable reference-to-value map and explicit `PRESENT`/`ABSENT` value-column
state. `capture_variant_population` now parses each schematic variant netlist
from a `NativeNetlistObservation`, then carries its digest in
`PcbVariantNetlistReceipt`. `PcbVariantPopulationCapture` validates both the
netlist receipt and all-position receipt against the matching variant evidence;
it also rechecks netlist and all/fitted position-export identities before
returning complete coverage.
`cross_probe_variant` uses the same owner and rejects position exports whose
parsed bytes do not match that receipt. A missing value column blocks capture
when the configured KiCad version supports value export; older unsupported
versions retain an explicit internal status. Serialized coverage JSON remains
unchanged.

For named-variant review, `cross_probe_variant.py` captures all nine declared
artifacts as `VariantArtifactCapture` records before parsing. Command evidence,
the netlist, and position exports are interpreted from each record's retained
bytes; the observation then rechecks every record's repository path and digest
before returning. This keeps each parsed result attached to the source identity
used by its receipt.

Named-variant presence is a preceding native boundary. The PCB inventory
model owner defines `PcbVariantProbeRequest` and `PcbVariantProbeSnapshot`;
`pcb_variant_probe.py.in` independently validates the same exact request
schema in the isolated KiCad runtime. Its duplicate-key JSON hook returns a
local recursive `JsonValue` type because the generated script runs without
package imports, then validation narrows the request into an immutable typed
record. The host admits the response through the strict model parser and
checks its board/project digests and requested-name order before exporting any
variant. A `PcbVariantProbeReceipt` retains the
script, request, and command identities as soon as each artifact exists, so a
failed probe can still report completed evidence. The host also blocks a
request-file mutation across native execution. `PcbVariantPopulationCoverage`
keeps its existing serialized fields.

## Release board-variant selection

`release_board_variant_selection.py` resolves selected product variants into
an immutable per-project `ASSIGNED` or `DEFAULT` choice. Every selected product
source remains attached by repository path and SHA-256, including sources that
produce no board override. Readiness and release preparation recheck those
bytes before using the choices and before publishing a candidate. The
`selected_board_variants` mapping in `release.py` is a compatibility
projection; internal consumers use the typed resolution. Manifest JSON and
native export policy remain unchanged.

## RS-485 same-net candidate evidence

`design_lint_rs485_same_net_candidate_evidence.py` owns source records and
report projections for both RS-485 same-net rules. The existing predicate
modules retain applicability and finding-message ownership. Candidate records
keep the exact native netlist and validate fitted transceiver identity, pin
roles, inventory, net assignments, and (for the data-pin rule) electrical
types before projecting the existing report fields. Catalog metadata names
the evidence owner alongside each predicate reference. This keeps source
validation and report projection cohesive without expanding the predicates
into separate dispatch or compatibility facades.

## RS-485 one-sided-open pair evidence

`rs485_unconnected_pin_inventory.py` builds one typed source record for an
explicit, fitted transceiver only when its authored pin functions cover the
complete unique native pin inventory. The record retains the exact
`NetlistContract` and canonical pin-to-net index; its one-sided-pair operation
accepts only two distinct native pins with one open assignment and one unique
assigned net.

`rs485_unconnected_data_pins.py` and `rs485_unconnected_line_pin.py` keep their
separate D/R and A/B predicates, finding wording, and catalog implementation
owners. `design_lint_rs485_unconnected_candidate_evidence.py` validates the
selected role pair and owns `project_rs485_unconnected_data_pin_evidence` and
`project_rs485_unconnected_line_pin_evidence`. The source-record projection
methods remain adapters over those functions. This keeps the shared source
route explicit without combining the predicates or changing their report
schemas.

## Electrical MCP registration route

`mcp_electrical_tools.py` owns the setup, input-capture, chart-export, analysis,
and selected-scope MCP adapters. Those handlers delegate to the existing
`mcp_electrical.py` and `mcp_new_workflows.py` services and use the checkout's
shared operation lock. `mcp_server.py` keeps registration order and places
each adapter at its existing edit, export, or execution gate. Public tool
contracts and the CLI/MCP surface registry remain unchanged.

## Project lifecycle MCP route

`mcp_project_lifecycle_tools.py` owns project scaffold and local recovery
handlers. It delegates to `scaffold.new_project` and the existing
`mcp_workflow.rescue_project` operation. The recovery tool remains available
when writes are disabled and stays explicitly unverified; project scaffolding
registers only when the host enables writes. The composition root retains the
shared checkout lock, create-only annotations, and registration order.

## Workflow guide MCP route

`mcp_workflow_documents.py` owns the fixed guide-name/path catalog and the
shared MCP tool/resource registration for named guide reads. The adapter maps
the configured workflow-documents directory, reads only the selected guide
inside the bound checkout, and uses the same reader for tool and resource
requests. `mcp_server.py` keeps startup composition and the read-only
permission while delegating document routing to that owner.

Environment readiness and CLI/MCP coverage inspection register through
`mcp_doctor_tools.py` and `mcp_surface_tools.py`. Each adapter keeps its
read-only annotation and shared operation lock, then calls its existing typed
service. The composition root now owns server setup, scoped authority, and
capability ordering rather than defining these request handlers inline.

## Release MCP registration route

`mcp_release.py` owns project export and single or selected-scope review
preparation registration. `mcp_release_workflow.py` owns those operations and
the readiness and archive workflows, delegating to typed release services
under the shared operation lock. The composition root retains the export and
check permission gates and the existing order around 3D export; public MCP
contracts are unchanged. `mcp_workflow.py` re-exports the former function names
for compatibility; internal release registration imports the release owner.

## Generation, saved-evidence overview and foreign-board import routes

`mcp_generation_tools.py` registers catalog-derived product views through the
typed generation workflow. `mcp_verification_tools.py` registers the offline
review overview over explicitly selected evidence. `mcp_import_tools.py`
registers foreign-board conversion and forwards the host-authorized source
roots. The composition root retains export authority for the two output routes
and nested check/export authority for conversion. All three routes use the
shared operation lock and preserve the existing public MCP contracts.

Review-overview capture and verification history share
`ProjectConfigurationSources` for the selected toolchain-catalog identity.
Overview receipts retain that identity; history compares its freshness
separately from project source-root hashes. Older receipts without the
toolchain-catalog identity remain distinguishable as `UNKNOWN`.

## Import-review repository source map

`importing.py` owns the canonical dry-run source inventory, `Sheetfile`
hierarchy, and apply-time staged copy checks. It parses schematic links from
stable file bytes, uses those captured digests in the preview, and rejects a
changed source tree or included file before returning a dry-run result. The
`ProjectImportReport` freezes copied-source digests and excluded-path reasons
while preserving their path-keyed JSON objects; import review, diagnosis, and
foreign-board conversion consume the same source-bound preview. Its `PASS` or
`FAIL` status must agree with whether the receipt retained issues; the report
remains review-required and does not grant engineering approval.

`import_review._repository_inputs` captures the current discovery policy,
toolchain catalog, and optional repository-layout document as a frozen
`SourceHashInventory`. `ImportReviewReport` owns serialized, read-only
path-to-digest inventories for those source inputs and its rendered HTML
artifact. The apply route compares the current repository inventory with the
retained review before copying; report JSON remains a path-to-hash object.
`ImportReviewFreshnessEvidence` rechecks the captured import preview and
repository inputs after rendering. HTML and `review.json` share the staged
receipt publisher, so a stale review leaves no partial final receipt. See the
[import-review data route](IMPORT_REVIEW_DATA_ROUTING.md).

`ProjectScaffoldReport`, `ProjectImportReport`, `TemplateInventoryReport`,
`GovernanceLintReport`, and `GenerationReport` close their `PASS`/`FAIL`
status over retained issues through the shared `report_status.py` invariant.
Each producer retains its own issue type and meaning; import remains
review-required, inventory success is not project validation, and governance
success is not engineering acceptance. Generation success records a clean
generation check only; it is not native validation or engineering approval.
See the [project report status route](REPORT_STATUS_DATA_ROUTING.md).

## Mapped connector signal evidence route

The mapped-signal sharing and split-net predicates keep rule applicability and
finding wording. They pass source-matched connector contacts, complete
coverage, and the observed netlist to one typed evidence owner, which validates
the retained records and projects the existing report fields. Catalog predicate
owners remain unchanged; the projector is listed as supporting evidence logic.
The route preserves finding identity and output shape while making source
ownership and projection checks explicit.

## Explicit thermal-pad scope evidence route

`design_lint_pcb_thermal_pad_scope.py` remains the predicate owner for the
explicit exposed-pad review prompt. It retains fitted-footprint and DNP
filtering, map coverage selection, and ordering, using the exact function
normalizer in the evidence owner. The typed record and report projector live in
`design_lint_pcb_thermal_pad_scope_evidence.py`; each candidate retains the
observed netlist and optional authored thermal-via map and validates its
existing report projection. The catalog lists the projector as supporting
evidence logic without replacing the predicate owner. Review wording, fields,
and disposition remain stable.

Thermal-via count semantics belong to `pcb_thermal_via_checks.py`. Its
`PcbThermalViaLayerSpanAssessment` binds the authored requirement ID, exact pad,
layer span, and the coverage entry's captured measurements; the evaluator, the
coverage-entry validator, and the text projection use the same derived counts
and unknown-measurement flags. `design_lint_pcb_thermal_via_report.py` owns that
report section, while `design_lint_pcb_report.py` only composes it with the
other PCB sections. The assessment stays transient, so the serialized report
continues to store the authored spans and source-bound measurements without a
schema change or duplicated derived counts.

## Mechanical-edge DRC coverage evidence route

`pcb_mechanical_edge_clearance.py` keeps the pure coverage predicate and the
source-bound scan coordinator. `pcb_mechanical_edge_candidate_evidence.py`
owns the immutable parsed-constraint record, candidate source, and stable
report projection. It retains the project map and requirement together with
the bound custom rules, board, native DRC, summary, and KiCad-version evidence.
Catalog ownership still points to the predicate; the projector is a supporting
reference. The route checks custom-rule coverage only and does not replace
KiCad's board-geometry DRC.

## Direct PCB DRC candidate admission

Project inspection builds `PcbDrcCandidateSourceIdentity` from the selected
project ID, project kind, exact KiCad version, and the captured contract-coach
source inventory. `DesignLintEvaluationRequest` carries that identity beside
its frozen authored-rule and native-DRC candidate tuples. Evaluation
preparation calls `design_lint_pcb_drc_candidate_binding.py` before creating
`PcbCandidateInputs`; the binder checks project and inventory agreement plus
each recognized DRC candidate's typed source paths, digests, kind, and version.
Missing or stale DRC context produces a blocked report before candidate
translation. Other legacy candidate routes retain their existing validation.
The direct evaluation API trusts the supplied identity; project inspection
owns current-file capture and freshness checks.

The schema-65 `pcb.drc_exclusion_present` route retains the complete
`board.design_settings.drc_exclusions` inventory in
`pcb_drc_exclusion_report_source_models.py`. The scan service captures the
selected `.kicad_pro` bytes once, and the existing predicate owner projects
candidate records from that retained input. Evaluation carries the scan into
the report; the exclusion report validator binds its project digest to
`source_hashes` and reconstructs the full candidate set on reload, including
an authored empty list. The rule remains a review prompt: comments are not
approval, and the route does not determine whether an excluded violation is
still present.

## Serial endpoint role-collision evidence route

`serial_endpoint_role_collision.py` remains the predicate owner. Its typed
source record and report projection live in
`design_lint_serial_endpoint_role_candidate_evidence.py`, which retains the
observed netlist and optional digest, selected connector/controller, serial
role, endpoint pins and functions, electrical types, and exact net. Candidate
construction rechecks fitted scope, role uniqueness, native pin inventories,
electrical types, and current pin-to-net assignments. The prepared digest flows
through the typed serial bus inputs. Catalog ownership, finding fields and
ordering, fingerprint behavior, policy, and CLI/MCP results remain unchanged.

## USB-C SBU1/SBU2 source evidence route

`usb_c_sbu_same_net.py` owns the same-net predicate. Its typed source record
and report projection live in
`design_lint_usb_c_sbu_same_net_candidate_evidence.py`. The record retains and
revalidates the observed netlist, optional digest, fitted controller, unique
SBU roles, native pin inventory, electrical types, and exact assignments
before producing the established report fields. The bus candidate path passes
the prepared digest to this owner.

`usb_c_sbu_pair_analysis.py` is shared by both SBU rules. It owns fitted IC
reference recognition, unique SBU1/SBU2 roles, native pin inventory, current
assignments, electrical types, and digest retention. The one-sided-open rule
keeps its separate predicate in `usb_c_sbu_unconnected_pin.py`; its typed
source record and stable report projection live in
`design_lint_usb_c_sbu_unconnected_pin_candidate_evidence.py`. The candidate
revalidates the exact pair and open/assigned relationship before exposing the
existing six fields. The prepared bus path passes its netlist digest through
to the shared pair owner.

## USB 2.0 data-path endpoint assignment route

For a map with interfaces, `usb_data_paths.usb_data_path_mismatches` builds one
typed, read-only `NetlistPinNetIndex` from the observed native netlist and
reuses it across connector and PHY endpoint checks. Pin lookup remains
case-insensitive; exact native net names remain set-valued and sorted before
the existing comparison. A case-variant alias assigned to another net remains
visible as a multi-net mismatch. USB topology, source-bound map coverage,
resistor checks, and report meaning remain with their current owners.

## USB peer reference evidence route

The USB peer scan owns one typed `UsbPeerPinNetIndex` per scan and passes it to
endpoint reference-pin checks and component-reference observations. The
endpoint helper keeps its optional standalone fallback for callers outside the
scan. Reference observations retain the unique exact-net requirement, so a
case-folded pin assigned to multiple native nets remains ambiguous.
SuperSpeed-only authored maps dispatch through the existing SuperSpeed
mismatch owner even when there are no USB 2.0 interface records.

## Signal-label role evidence pin assignments

`design_lint_signal_label_role_candidate_evidence.py` validates exact-spelling
pin assignments through `netlist_exact_pin_net_index`. Its RS-485 source
records use `netlist_pin_net_index` where the existing role contract folds pin
keys by case. Both indexes retain exact native net names and set-valued
assignments, so missing and multiply assigned pins remain distinguishable.
Protocol role parsing, paired-pin checks, and report projection stay in the
signal-label evidence owner.

## Component and contact pin membership indexes

`netlist_pin_assignments.py` owns the exact-spelling and case-folded indexes
over the admitted `NetlistContract`. Component open-pin checks use the folded
index where their current contract is case-insensitive and the exact index
where authored/native pin spelling is significant. Repeated component-supply
grouping reuses the exact index. `NetlistPinEvidenceIndex` keeps its common
inventory/function/assignment keys separate from the case-folded
`electrical_types_by_pin_key` map, then offers `all_reported_pin_keys` for
checks that accept any reported source. It also offers
`observed_pin_evidence_keys`, which includes pin functions, electrical types,
and assignments but excludes component pin-number inventory. LED-current,
signal-divider, and regulator-feedback checks use that narrower view when
they separately require complete inventory. Connector contact ratings,
control-input checks, and test-access checks use the typed record rather than
rebuilding pin membership or electrical-type maps from raw data. These are
derived assignment views; the admitted netlist remains the source of
observation. The CAN midpoint-capacitor contract selects
`function_or_net_assignment_pin_keys`, deliberately excluding pins known only
from electrical-type metadata; its pin-number inventory remains an independent
contract check. This source-specific view and its assignment index travel in
the same immutable record.

Connector no-return coverage also reads assigned pins from
`netlist_exact_pin_net_index`. Exact pin spelling remains available for
connector evidence, while return-role, shield, connector-scope, and connected
signal decisions stay in `connector_return_pins.py`.

`named_rail_pin_evidence.py` uses the same case-folded index both when it
collects candidate assignments and when it revalidates a candidate against
its native source. The index preserves exact net names and multi-net
ambiguity; the named-rail service retains ownership of fitted-component,
function, inventory, and rail-role validation.

`two_pin_components.py` uses `netlist_pin_net_index` both to find same-net
component candidates and to revalidate their retained source records. The
two-terminal uniqueness and same-exact-net predicate stays with the component
service; its authored-role and complete-pin checks remain separate.

`test_access.py` uses the same case-folded assignment index for endpoint
net lookup. Its broader `known_pins` inventory remains local because
test-access admissibility also recognizes pins listed only by electrical-type
metadata. This keeps assignment projection reuse separate from the additional
inventory contract.

Mapped power paths, crystal networks, oscillator output paths, and RC filters
build one `NetlistPinNetIndex` per non-empty authored map and pass it through
their pin-assignment checks. The map owners keep their existing exact-net
comparison and result ordering; power, crystal, and RC paths sort native net
names lexically, while oscillator paths retain their case-folded sort. Empty
maps still avoid scanning the netlist. Pin-key case folding, same-net
duplicate collapse, and multi-net ambiguity come from the shared projection;
the circuit-specific path and coverage decisions remain with each owner.

Power-sequence checks build one case-folded pin-to-exact-net index per
evaluation and use it for mapped endpoint validation and observed-cycle
detection. The power-sequence owner still decides whether each endpoint has
exactly its authored net; the index preserves exact native net names and
collapses repeated pin occurrences on one net, matching the previous check.

Serial participant discovery uses `netlist_pin_net_index` for native TX/RX
assignment lookup. Direct peer-link recognition accepts the coordinator's
existing typed index, so native-link and channel-label discovery share one
projection per serial-reference scan; direct callers retain the index-building
default. Unmapped-peer discovery still walks the admitted net map to recognize
UART/USART labels and connector membership, while using the shared index to
reject missing or ambiguous pin assignments. Serial roles, channel matching,
DNP handling, and candidate reporting remain in the serial owner.

BJT base-drive, base-bias, and same-net terminal checks use the tuple-valued
occurrence view when native traversal order and repeated assignments matter.
Base-bias retains its reverse net-membership and duplicate case-folded net-name
checks in the topology owner because those answer different questions from the
pin-assignment projection.

The MOSFET drain/source, gate/source, and gate/drain same-net checks use the
same typed occurrence view. Their predicates still require exactly one
assignment for each role pin, so duplicate occurrences and multi-net
assignments remain ambiguous. Device roles, fitted/DNP eligibility, candidate
evidence, and report wording remain in the MOSFET rule owner.

Direct gate-drive, gate-without-peer, and missing-source-bias checks use the
same occurrence view for gate and source assignments. The gate-without-peer
scan continues reading the selected exact net's members from the admitted
netlist for peer classification; that is a separate topology observation from
pin-to-net assignment lookup.

Transformer winding checks use `netlist_pin_net_index` because their existing
contract treats a pin assigned more than once to the same exact net as one
assignment, while assignments to multiple exact nets remain ambiguous. The
transformer owner projects the four unique assignments into typed pin records;
winding membership and source-bound evidence remain transformer-owned.

LED topology checks read pin-to-net assignments from
`netlist_pin_net_index`. For reverse membership, rail-role recognition reads
the selected exact net directly from the admitted `NetlistContract`; it does
not build a second LED-owned net-to-pin copy. LED symbol, DNP, output-type,
rail, and visible-resistor decisions remain in the LED topology owner.

The same-voltage IC supply-domain review uses
`NetlistPinNetAssignmentsByPin` because it requires a unique native
occurrence, including treating a repeated pin occurrence on one net as
ambiguous. Its function, electrical-type, voltage-label, and domain grouping
checks remain in the component owner.

The shared CAN and serial TX-output review predicate uses
`netlist_pin_net_index` for case-folded pin identity and exact native net
names. Same-role grouping, DNP filtering, pin inventory, output-type handling,
and report evidence stay in the CAN and serial rule owners.

STM32 CubeMX pin-map scanning builds one `NetlistPinNetIndex` for the observed
netlist and passes it through all authored package maps. Direct calls to
`stm32_pin_map_mismatches` build the same index when a caller does not provide
one. The STM32 owner retains its component, pin-inventory, and CubeMX checks;
native pin-key folding, exact net names, lexical result ordering, duplicate
same-net collapse, and multi-net ambiguity come from the shared projection.
Prepared STM32 coverage is admitted only when its native-netlist and authored
map digests match the current evaluation. A missing configured scan or stale
identity becomes `BLOCKED`; the current `off` override becomes `DISABLED`.
Candidate admission repeats the netlist identity check, and the candidate
translator ignores blocked rows.

`netlist_pin_assignments.py` also owns `NetlistPinAdjacencyIndex`, a single
read-only projection with case-folded pin-to-exact-net and net-to-case-folded-
pin views. USB peer analysis keeps its `UsbPeerPinNetIndex` wrapper while
delegating the assignment projection to this owner. Ethernet MDC/MDIO label
review uses the same combined view instead of building the forward and reverse
indexes in separate passes. The admitted `NetlistContract` remains the source
observation; this adjacency is derived lookup data, not independent evidence.

I²C address-map coverage uses `netlist_pin_net_index` for both the configured
responder scan and unmapped-responder candidates. The scan derives its existing
known-pin set from that index plus native function and electrical-type records,
so absent-pin diagnostics retain their prior meaning without a second netlist
walk. The coverage evaluator still owns symbol, inventory, address-bit, DNP,
and status decisions; the index supplies assignments only.

Power-input source-path review also consumes `NetlistPinNetIndex` for fitted
capacitor endpoints, supported path components, and input pins. It still reads
native net membership directly for source-anchor and return-role classification;
those are net-topology observations, not pin-to-net assignment projections.
The power-path owner retains capacitor, DNP, connector, device-role, direction,
and bounded-path decisions. The assignment index remains derived lookup data,
not independent evidence.

Connector footprint-peer inventory uses the connector-owned
`ConnectorObservedPinNumbersByReference` projection. It case-folds references
and pin numbers from native pin functions, electrical-type metadata, connected
nets, and unconnected nets, then freezes both mapping levels. It deliberately
excludes `component_pin_numbers`, the inventory whose completeness is being
checked, so that inventory cannot confirm itself. This source set differs from
`NetlistObservedPinNumbersByReference`, which remains the narrower
function-and-net-state view used by peer assignment checks. Both are derived
indexes; the admitted `NetlistContract` remains the observation.

## JSON-object contract boundaries

The architecture suite inventories every production callable signature that
accepts or returns a mapping of `JsonValue`. The current owners are:

| Owner                                                                               | Boundary responsibility                                                                                                                   |
| ----------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------- |
| `hardware.py`, `hwrepo/cli_output.py`                                               | Adapt typed product and snapshot results for CLI text or JSON; preserve capture-time source scope and artifact-only verification meaning. |
| `hwrepo/contracts.py`                                                               | Strict duplicate-key-safe JSON decoding and narrow KiCad project-field extraction.                                                        |
| `hwrepo/native_report_parsing.py`, `native_drc_findings.py`, `native_erc_report.py` | Convert external native report JSON into typed review records.                                                                            |
| `hwrepo/three_d_glb.py`                                                             | Parse bounded glTF JSON and embedded geometry inside the GLB adapter.                                                                     |
| `playtest_mcp.py`                                                                   | Pass JSON-shaped arguments to the external MCP client in the conformance harness.                                                         |

These maps describe serialized input/output at those adapters. Application
operations and domain evaluators should receive named request, report, or
evidence records. A new callable JSON map requires an explicit owner and an
architecture review; the source-derived inventory test fails when a new or
changed mapping signature appears.

## Connector numeric-peer metadata route

`complete_connector_numeric_peer_pin_metadata` receives the admitted
`NetlistContract`, a complete connector pin inventory, and the selected peer
references. It returns unavailable when any peer lacks complete metadata or
when peer metadata signatures differ. A complete result is a read-only map
from exact native pin keys to `ConnectorNumericPeerPinMetadata`, whose named
fields preserve the native function and electrical type.

`ConnectorNumericPeerOpenEvidence` retains that map with the observed
netlist, exact assignments, peer identity and scope, and shared anchors. Its
source validator checks the metadata and assignments against the same
netlist. `connector_numeric_peer_open_outliers.py` uses the named fields for
numeric-contact qualification; `connector_numeric_peer_open_evidence.py`
projects the existing candidate evidence fields. The finding remains a review
heuristic and does not establish that an open contact must connect.

## Connector peer-role metadata source route

Peer metadata scans use the canonical native pin-function lookup and select
their electrical-type representation explicitly.
`netlist_pin_electrical_type_index` provides the established normalized
values used by same-net role checks;
`netlist_pin_native_electrical_type_index` preserves the native electrical-type
text already admitted by `NetlistContract`. Both indexes case-fold pin keys,
are read-only, and retain the established last-value-wins behavior when native
pin keys collide after case-folding. They remain separate from pin functions,
pin-to-net assignments, and pin-number inventory.

The connector peer metadata candidate and evidence routes choose the native
electrical-type view where their contract retains source metadata. Their
`ConnectorFootprintPeerPinRoleMetadata` record names the pin, function, and
electrical type instead of relying on tuple positions. Candidate selection,
electrical predicates, source validation, and report serialization remain in
their existing connector and design-lint owners; these indexes are derived
lookups, not independent source evidence.

## Netlist observation map boundary

`NetlistContract` owns the admitted native component, net, unconnected-net,
symbol, pin-function, electrical-type, and pin-number maps. Pydantic validates
and copies each map, then the model freezes the stored mapping before it can be
retained as source evidence. Its serializer emits ordinary JSON-compatible
dictionaries, so existing reports and wire fields keep their shape. Derived
pin indexes remain read-only projections of this source record; they do not
replace or mutate it.

`read_netlist` groups library-part source identity and each numbered pin's
function and electrical type in `NativeLibraryPartIdentity` and
`NativeLibraryPartPinIndex`. This replaces three parallel maps keyed by an
anonymous `(library, part)` tuple. The parser still projects those observations
into the established `NetlistContract` fields; XML precedence for duplicate
pin numbers, source hashes, and serialized reports remain unchanged.

The generic CAN, debug, Ethernet, I2C/I3C, RS-485, serial, and SPI connector
scanners derive `ConnectorPinMetadataIndexes` in
`connector_pin_metadata.py` from that same admitted netlist. The immutable
record retains the source contract and exposes read-only, case-folded pin
function and electrical-type lookups. Its shared inventory check preserves
the canonical ambiguous-key behavior; these lookups remain derived metadata,
not independent source evidence.

## Design-lint connectivity baseline route

`capture_connectivity_snapshot` turns one admitted `NetlistContract` into a
`DesignLintConnectivitySnapshot`, bound to the project source hashes, netlist
digest, exact KiCad version, and toolchain image. The snapshot keeps native
per-pin net/peer assignments and function/electrical-type metadata as named
records. Its source-hash, pin-state, and pin-metadata maps are copied and
frozen after validation; the nested records are frozen too. Serializers retain
ordinary dictionary output when the snapshot is embedded in a
`DesignLintReport`, so the baseline JSON shape is unchanged. The reconciliation
service compares these retained observations and reports changes for review;
it does not reinterpret them as electrical fault verdicts.

Contract-derived peer contexts follow the same source boundary. Full design-lint
evaluation passes SPI, USB-C, serial, digital-peer-voltage, and RS-485 authored
contexts through `electrical_contract_peer_context_binding` before peer scans.
Only contexts whose contract path and digest match the current request can
provide their analyses; stale or unbound maps stay pending and block the report
with both observed and current identities retained for repair.

## Prepared design-lint candidate source route

`design_lint_evaluation_preparation.prepare_evaluation` builds one
`DesignLintCandidateInputs` from the admitted `NetlistContract` and its
optional `netlist_sha256`. The candidate bundle passes theme-owned input
records to their scanners; its boundary requires the bus and control groups to
retain the same observed netlist and digest as the bundle. Connector inputs
belong to `design_lint_connector_inputs.py`; the shared candidate-input module
keeps a compatibility import. `ConnectorCandidateScanInputs` binds connector
coverage, return-distribution evidence, reviewed connector scope, the observed
netlist, and its digest. Actionable return-distribution evidence must match
that digest before the connector scan can emit a finding. A blocked report may
retain its old digest because it does not produce candidates. A test that
attaches source-bound connector coverage must update the connector group while
keeping that shared identity intact. `tests.design_lint_candidate_inputs_support`
accepts the digest when constructing a complete bundle and initializes the
bundle, bus, and control routes together, so a fixture cannot silently update
only one sibling route.

The prepared evaluation boundary now checks the complete candidate bundle
against the request before candidate translation: the observed native netlist,
netlist digest, and electrical-contract source identity must match, and the
power candidate's component-role map must equal the current policy map. This
keeps the source-validated `ComponentRoleResolution` and the candidates it
supports on one admitted route. The source-binding regression exercises stale
netlist, digest, and role-map inputs; it does not change findings or report
serialization.

Peer projections now receive the same admission check. The prepared peer
contexts and evidence scans must match the admitted request and current peer
evidence, including component peer scans, reviewed connector scope, and bus
peer scans and rosters. A matching netlist digest alone cannot authorize a
detached peer projection. The regression swaps a peer roster while retaining
the digest and confirms preparation rejects it. PCB candidate preparation is
also checked as a separate projection route. Its normalized coverage,
request-owned DRC candidates, thermal-via map, and PCB project scope must
remain aligned before translation.

## Public typed design-lint evaluation route

`design_lint.evaluate_request` is the public entry for callers that need the
full `DesignLintEvaluationRequest`. Catalog-backed connector coverage carries
its claimed catalog path and digest in that report; the request separately
retains the identity of the current catalog. Evaluation compares both source
identities before using coverage rows. Missing or stale identity blocks the
coverage and removes its entries before candidate generation.

The legacy `design_lint.evaluate` remains a compatibility adapter. It cannot
receive current interface-catalog identity, so catalog-backed coverage passed
through that entry stays blocked. Typed callers use `evaluate_request` and
provide `current_interface_catalog_source_identity`; project inspection
already follows that route. This keeps source authority explicit without
expanding the compatibility signature or changing report serialization.

## Connector policy and coverage map boundary

`ConnectorReviewsDocument` admits project-authored `ConnectorInterfaceReview`
records. The interface pin map, unlisted-pin reasons, and intentional-open
reasons are copied and frozen inside the connector model owner before a review
can be retained. `connector_coverage.evaluate` projects them into
`ConnectorCoverageEntry`; the interface map and unlisted reasons remain
read-only there as well. Model serializers preserve ordinary dictionary
fields, so authored document and report JSON remain compatible. These maps
carry policy and coverage detail; they are not native observations, and a
heuristic lint finding does not turn them into engineering approval.

The unanchored-coverage evidence route indexes these entries with
`ConnectorCoverageReferenceKey`. Its owner applies case-folding once through
`connector_coverage_reference_key`, so callers cannot accidentally mix the
authored display spelling with a normalized lookup key.

`_UnanchoredAliasCohortBuilder` owns mutable grouping state for one scan. Its
typed methods add divergence and partial-open evidence to their shared cohort,
and its ordered view keeps candidate generation deterministic. This makes the
cohort builder the owner of scan-local accumulation rather than a helper that
mutates a mapping passed in by its caller.

Component peer-pin applicability scans are produced from the same admitted
`NetlistContract` used by design-lint evaluation. Their scan collection retains
the optional native-netlist digest; prepared candidate admission requires it to
match the candidate bundle's digest before those precomputed results can feed
findings. The digest binds the derived scan to its source and does not change
the peer predicates or candidate meaning.

The legacy candidate adapter retains a `TypedDict` keyword contract while
compatibility callers migrate. Every keyword consumed by the adapter must be
declared with its owning domain type; for example, `pcb_thermal_via_map` is a
`PcbThermalViaMap | None` input that is transferred into the typed PCB group.
This is a boundary contract, not an untyped payload bag.

## Peer candidate scan source identity

`PeerCandidateInputs` groups the cached digital-voltage, USB-reference, and
serial-reference scan results with the optional digest of their source
netlist. `PeerCandidateScanInputs` and `DesignLintCandidateInputs` each check
that digest against the active candidate digest before those results can
contribute to findings. The prepared evaluation path, compatibility adapter,
and direct peer scanner pass the same digest. The digest remains optional for
direct callers with no source fingerprint; this records provenance for derived
scans without changing the peer predicates or candidate/report meaning.

## Electrical PCB evaluation state route

`electrical_pcb_evaluation.py` accepts explicit discriminated requirement
aliases. Request validation checks their `mode` against native evidence
`state`; return-path and test-access evaluation preserve pending,
not-applicable, unavailable, not-requested, and observed branches through
typed pattern matching. The coordinator remains the owner of report ordering
and delegates return checks and test-access checks to their existing services.

## Named-variant native-summary catalog binding

`findings_view.py`, `board_variant_compare.py`, and `variant_parts_review.py`
capture one `ProjectConfigurationSources` value by project ID. Each validates
the saved native summary against the captured configuration, project-source
hashes, and exact toolchain-catalog identity. Their operation barriers
revalidate that same registry, manifest, checks contract, and catalog capture
before publication. Findings-view uses the captured manifest to select its
project policy. Variant-parts review uses the captured registry snapshot to
select its parts catalog, then checks the catalog bytes at the same operation
barrier.

## Contract-coach native-summary binding

`contract_coach.inspect_summary` accepts one `ProjectConfigurationSources`
capture or captures it by project ID for standalone CLI and MCP callers. The
same config document resolves authored electrical context; its catalog identity
is required when validating the saved native summary. Contract Coach rechecks
the captured registry, manifest, checks contract, and toolchain catalog before
returning observations. Design-lint inspection passes its existing capture
through instead of rereading project configuration.

## Shared native-netlist admission

`native_netlist_evidence.read_bound_native_netlist` accepts the same typed
configuration capture, derives the declared project-source hashes from its
config, and requires the captured catalog identity when admitting the saved
summary. It rechecks configuration and project sources after parsing the
netlist. Connectivity Atlas captures configuration once and passes it through
this admission boundary, then rechecks it again after rendering and before
publishing its report.

## Native netlist consumers and exact artifact identity

`native_netlist_evidence` owns the summary, command, and netlist identity for
retained exports; `native_report_parsing` owns the parsed `NetlistContract`;
product policy owns comparison of KiCad component fields with authored part
identity. `native_netlist_evidence.capture_native_netlist_observation` creates
the typed `NativeNetlistObservation`, which pairs one `NativeNetlistCapture`
with the `NetlistContract` parsed from its exact bytes. Live validation, saved
verification, and saved admission share this capture-and-parse owner; each
operation retains its own structural/electrical/product policy order and
compares the capture digest with its recorded artifact digest. The synthetic
mutation fault and valid/not-applicable controls are recorded in
[`NATIVE_NETLIST_IDENTITY_ROUTING.md`](NATIVE_NETLIST_IDENTITY_ROUTING.md).

`native_evidence.verify_native` replays grounding because grounding is part of
the native summary produced by `native_project_validation`. The full authored
electrical contract belongs to `electrical_evidence.verify_electrical` and
`electrical_evidence_contract_checks`; release preparation and release
verification require that replay for every selected project with a declared
electrical contract. Native verification does not maintain a second partial
list of protocol, test-access, and power checks.

## Electrical chart source requirements

`electrical_artifact_access.py` owns typed access to retained electrical
inputs. It captures the selected bytes, checks their expected digest, and
parses from those same bytes. The chart, AC comparison, electrical view, and
review overview use this boundary for requirements and waveform artifacts.
Analysis reports use `report_receipt_access`; chart-suite validation passes the
same loaded report receipt into rendering, then checks that its path remains
current before publishing.

`electrical_charts.build_charts` emits grounding and power CSVs only when their
authored mode is `required`. The chart report retains the exact requirements
digest and both modes in `ElectricalChartSourceRequirements`; pending and
not-applicable states remain visible after the chart is saved. The review
overview checks this context against the source analysis receipt and retained
contract modes. Legacy chart reports may omit the context and remain readable.
Chart output hashes and the AC comparison's per-run input and output hashes use
the shared `SerializedPathDigestInventory`, freeze on model construction, and
keep their existing JSON object shapes. The AC comparison service also freezes
the artifact map it installs with `model_copy(update=...)`.

## Saved electrical grounding view

`grounding_view.build_grounding_view` consumes `ElectricalViewEvidence` from the
shared saved-analysis loader, requires one exact authored ground net, and keeps
source freshness separate from retained netlist observation. Its report model
owns the generated page digest; model construction freezes the shared
`SerializedPathDigestInventory`, and the publisher freezes its model_copy
replacement before serialization. Source, requirements, native evidence, and
current project inputs are rechecked before staged publication. The report is a
schematic membership view and does not establish PCB or physical continuity.
See [Grounding View data routing](GROUNDING_VIEW_DATA_ROUTING.md).

## PCB return-path view

`pcb_return_path_view.build_pcb_return_path_view` joins one authored return
domain with `ElectricalViewEvidence` and admitted `PcbConnectivityEvidence`. The
report owner preserves `source_status`, `native_status`, `connectivity_status`,
endpoint/bond outcomes, and generated-page identity independently.
`PcbReturnPathViewReport` freezes `artifacts_sha256` through the shared
`SerializedPathDigestInventory` and the service freezes its `model_copy`
replacement. Staged publication rechecks the electrical source evidence and
the retained snapshot, probe, and command. This view does not establish
manufactured continuity, capacity, thermal performance, or approval. See
[PCB Return Path View data routing](PCB_RETURN_PATH_VIEW_DATA_ROUTING.md).

The power-tree PCB panel follows a typed route from admitted
`PcbConnectivityEvidence` through `PowerTreePcbOverlay` to report assembly.
`power_tree_pcb_overlay.py` owns the comparison of one authored rail with exact
snapshot pads; native relationship validation and copper-component extraction
remain with their existing owners. See [the route decision](POWER_TREE_PCB_ROUTING.md).

`pcb_connectivity_status.py` owns `PcbConnectivityEvidenceStatus`, the closed
freshness contract shared by retained PCB evidence, product harness capture,
the power-tree overlay and its report, and return-path reports. Harness receipt
contexts store that native status only when snapshot freshness is checked;
project mismatch and non-current electrical-source states remain separate.
Each report keeps its own user-facing disposition contract. See [product
visualization routing](PRODUCT_VISUAL_DATA_ROUTING.md) and [power-tree PCB
routing](POWER_TREE_PCB_ROUTING.md).

Hosted electrical setup uses `simulator_setup.probe_exact_executable` to
distinguish a missing ngspice executable, version mismatch, command failure,
timeout, and startup failure. The typed result and `CommandEvidence` are written
to the hosted event log before `ensure` selects the verified source-build
fallback. The nullable `exact_executable` function remains a compatibility
adapter; see [simulator setup data routing](SIMULATOR_SETUP_DATA_ROUTING.md).

## Typed PCB candidate preparation route

`design_lint_evaluation_preparation.prepare_evaluation` coordinates
cross-theme admission and report ordering. PCB-only normalization and evidence
binding live in `design_lint_pcb_evaluation_preparation.prepare_pcb_evaluation`,
which accepts a typed request and returns normalized PCB coverage,
source-bound component inventory, resolved switching-loop and differential
pair coverage, and `PcbCandidateInputs`. The owner preserves each coverage
state, including blocked and disabled cases.

`design_lint_candidate_input_preparation.prepare_candidate_inputs` assembles
the resolved theme records into `DesignLintCandidateInputs`. It owns the typed
handoff, not the individual electrical predicates; catalog rule owners and
theme candidate scanners remain responsible for those checks. The evaluator
continues to own cross-theme sequencing and report assembly.

## Source-bound receipt publication and freshness

`hwrepo/source_bound_receipt_publication.py` owns staging and atomic publication
for source-bound receipts. The typed `SourceBoundReceiptEvidence` protocol
requires a read-only repository root and an owner-specific `verify()` method.
The four electrical views supply `ElectricalViewEvidence`; review overview
supplies `ReviewOverviewFreshnessEvidence`, which retains one captured project
configuration, current source inventory, and a tuple of selected receipt
assessments. Findings view supplies `FindingsViewFreshnessEvidence`, which
retains its project configuration, consumed native artifact set, summary and
project-source identities, manifest and policy digests, and optional lint
snapshot identity. Connectivity Atlas supplies
`ConnectivityAtlasFreshnessEvidence` for its captured configuration, source
inventory, and selected native netlist. Each producer writes beneath
`StagedReceiptDirectory.staging_directory` while serialized reports retain the
final output path. The shared context rechecks evidence after writes,
atomically renames the staged directory on success, and removes both stage and
reserved final path on failure. Domain owners retain their own freshness
checks and typed reports. See the [electrical analysis route](ELECTRICAL_ANALYSIS_DATA_ROUTING.md),
[review-overview route](ELECTRICAL_ANALYSIS_DATA_ROUTING.md), and
[findings-view route](FINDINGS_VIEW_DATA_ROUTING.md),
[cross-capability finding-evidence route](FINDING_EVIDENCE_DATA_ROUTING.md),
[Connectivity Atlas route](CONNECTIVITY_ATLAS_DATA_ROUTING.md),
[import-review route](IMPORT_REVIEW_DATA_ROUTING.md),
[physical-voltage route](PHYSICAL_VOLTAGE_DATA_ROUTING.md), and
[thermal-review route](THERMAL_REVIEW_DATA_ROUTING.md). Both measured-review models
freeze their `SerializedPathDigestInventory` at construction. Their copy-based
publication and freshness replacements freeze the replacement maps too, while
voltage and temperature policies retain distinct statuses and authored limits.
Thermal review also reconstructs and byte-checks the complete report and
rendered page before publication.

## Saved release approval and verification history

`release_readiness_view.py` captures the selected manifest status and typed
`ReleaseApproval` in its schema 3 report, while preserving the computed
readiness result as a separate value. `ReleaseReadinessFreshnessEvidence`
rechecks the manifest, checkout sources, dependency inventory, and commit
after the saved view is serialized. Stable results publish through the shared
staging service; a mismatch leaves no receipt. A readiness evaluation that
already observed unstable inputs remains reportable with
`source_stable: false`. `release_approval_presentation.py` owns
the escaped summary used by both readiness and verification-history views.
That renderer accepts `ReleaseStatus` from readiness or `HistoryReleaseStatus`
from history, preserving each producer's closed status contract to the shared
presentation boundary.
History schema 4 compares authored status and approval changes separately
from computed readiness and receipt integrity. It marks artifact deltas
available only when both release manifests were read, so an unselected or
missing side cannot masquerade as an empty inventory. Manifest-to-snapshot
commit relation and per-artifact byte integrity remain independent states.
Both views label identity
authentication `NOT_PROVIDED`; reviewer names and evidence IDs are manifest
declarations, not authenticated identities. Older readiness and history
schemas remain readable without inventing omitted approval data. See
[release approval data routing](RELEASE_APPROVAL_DATA_ROUTING.md) and
[verification-history data routing](VERIFICATION_HISTORY_DATA_ROUTING.md).
The history artifact list retains each producer kind as an exact non-empty
label. It stays open to future manifest values while preserving current
release-kind strings through JSON round trips.

Measured-series import keeps its report artifact hashes in a frozen
`SerializedPathDigestInventory`. The report model owns that boundary, so
downstream measured comparison and physical-voltage or thermal review consume
the same path-keyed JSON inventory without receiving a caller-owned mutable
mapping. The source capture digest and freshness state remain separate facts.
See the [measured-series route](MEASURED_SERIES_DATA_ROUTING.md).

## Review handoff packet publication

`review_handoff.py` coordinates comparison of two selected overview snapshots,
finding fingerprints, and project-owned reviewer notes. Its frozen
`ReviewHandoffFreshnessEvidence` retains the inputs and the exact evidence
bytes selected for both snapshots. The service writes copied evidence, notes,
HTML, and the typed packet report beneath the shared publisher's staging
directory; report data refer to the final receipt path. The shared source-bound
publisher rechecks inputs after serialization and atomically publishes the
packet. A mismatch removes the staged files and reserved output. Missing
evidence remains an issue without a packet link. See
[review handoff data routing](REVIEW_HANDOFF_DATA_ROUTING.md).

The handoff packet keeps findings-receipt integrity as the shared closed
`EvidenceState` and keeps it separate from the snapshot's current-checkout
source relation. Only `CURRENT` receipt integrity can support a current reviewer
note. `review_handoff_models.py` owns the cross-field packet contract:
`HandoffFinding` checks its fingerprint against the embedded finding, and
`ReviewHandoffReport` recomputes note state and conflict from retained receipt
evidence. The service and report validator share `classify_handoff_notes`, so
construction and deserialization apply the same classification policy. See
[review handoff data routing](REVIEW_HANDOFF_DATA_ROUTING.md).

Current source hashes and the selected project-manifest digest travel as
`CurrentProjectSourceIdentity`, defined in `source_state_models.py`, is captured
by `project_source_identity.current_project_source_identity`. That owner combines
the selected configuration capture with the canonical declared-source hashing
service. Verification history and timeline freshness compare the value intact;
review handoff retains its comparison basis in the packet, while supplier
analysis and timeline reports retain the current manifest digest and declared
source inventory beside their per-path freshness comparison. History evidence
no longer owns a capture used by unrelated capabilities. Review handoff retains
the current comparison basis as an optional `HandoffCurrentSourceIdentity` in
its packet, and the report validator recomputes each saved source relation from
that basis. Earlier schema-1 packets without it remain readable. This keeps
source provenance paired with its comparison without changing existing
fingerprint semantics.

Overview outcome text has its own nonempty `OverviewOutcomeText` contract.
Verification history retains that source-provided string separately from the
overview's captured freshness and the receipt's current integrity; it does not
rewrite an outcome to imply current evidence. See the
[verification history data route](VERIFICATION_HISTORY_DATA_ROUTING.md).

History retains `ValidationSummary.checked_commit` as an open non-empty
observation because the producer can report a capture sentinel as well as a
Git hash. `HistorySnapshot.git_commit_value` exposes only canonical `GitCommit`
values to release and readiness comparisons. A sentinel stays unchanged in the
history JSON and yields `UNKNOWN` release binding or `UNAVAILABLE` readiness
integrity; an independent receipt fault remains `STALE`.

`SavedSnapshot` is an in-memory record assembled by history receipt loading and
consumed by history comparison, timeline, readiness, freshness, and review
handoff. Its data owner is `verification_history_snapshot_models.py`; the
loader module keeps a compatibility re-export while internal consumers import
the model from its owner.

Readiness history keeps receipt integrity separate from the availability of
captured evaluation checks. Issue-code deltas require both receipts to be
current and all four source-stability, artifact-enumeration, evidence-reference,
and report-digest outcomes to be recorded as successful. Older receipts retain
missing check outcomes as `None`; current receipt binding alone cannot make
their issue-code comparison available. See the
[verification history data route](VERIFICATION_HISTORY_DATA_ROUTING.md).

## Assembly review and clearance receipt publication

`assembly_review.build_assembly_review` owns standalone overlay review and
publishes through `AssemblyReviewFreshnessEvidence`. Its captured project
configuration, source inventory, board receipt and model, placement contract,
enclosure state, and viewer bytes are rechecked against a complete staged
inventory and exact HTML/JSON bytes. `AssemblyGlbCapture` binds each GLB's
stable bytes, digest, and inspection result; the shared byte/path inspector
parses the retained value used to compute that digest. The nested clearance
flow invokes the same service inside its private preparation directory.

`assembly_clearance.build_assembly_clearance` owns the outer clearance report
and coordinates that nested review using the same captured
`ProjectConfigurationSources`. Before outer publication, the child report is
rewritten to name its final path and its exact JSON digest is bound by the outer
report. `AssemblyClearanceFreshnessEvidence` rechecks the project, selected
board receipt, placement and clearance contracts, and enclosure source while
it verifies both staged artifact inventories and exact report/page bytes. The
shared source-bound publisher atomically publishes both levels. Existing
report schemas and the CLI/MCP service route are unchanged. Neither report
certifies physical fit or manufacturing approval. See [assembly review
data routing](ASSEMBLY_REVIEW_DATA_ROUTING.md) and [assembly clearance data
routing](ASSEMBLY_CLEARANCE_DATA_ROUTING.md).

The assembly receipt's `model_status` is a closed projection of the selected
3D inventory status, with `NOT_RECORDED` reserved for a receipt without model
inventory. `assembly_review_models.AssemblyModelCoverageStatus` owns this
handoff type and reuses `three_d_models.InventoryStatus`; serialized unknown
values fail validation. The HTML renderer consumes the typed report directly.

## Prepared authored-policy projection parity

Prepared evaluation requires its authored power, I2C address, PCB differential-
pair, connector stateful-contact, and USB data-path maps to equal the request's
current policy snapshot. Component and connector power-output review switches
must match the active rule modes. These comparisons live on their theme-owned
input groups; the preparation record coordinates them before scanning. The
regressions detach power, both bus maps, connector contacts, the USB map, and
both mode switches. No public report or CLI/MCP contract changed.

## Prepared resolved coverage projection parity

The prepared candidate bundle and the final report must use the same normalized
coverage records. `DesignLintCandidateInputs.require_resolved_coverage`
coordinates capability-owned checks for control-bias, mapped reports, I2C
address and pull-up coverage, connector coverage and return distribution, and
STM32 pin-map coverage. `DesignLintEvaluationPreparation` runs this check before
candidate translation. Replacing a candidate-side report while retaining the
current netlist digest can no longer make candidate findings diverge from the
coverage serialized in the report.

## Prepared schematic geometry projection parity

`DesignLintCandidateInputs` requires its geometry scan to equal the scan
admitted by `DesignLintEvaluationRequest`. It derives the expected connector
no-connect markers through the canonical source-bound projection using that
request scan and `DesignLintResolvedCoverage.geometry`, then compares the
connector candidate group with the projection. `DesignLintEvaluationPreparation`
coordinates this check before scanning. The geometry scan and marker evidence
can no longer be replaced independently after request admission.

## Prepared peer evidence source parity

`PeerDesignLintEvidence` carries the netlist digest selected by the contract
coach. `DesignLintEvaluationPreparation` asks its owner to re-scan the admitted
netlist with the current peer contexts, connector scope, USB map, and resolved
rule modes. The owner compares the digital, USB, serial, I2C, and CAN coverage
projections and the full scan bundle with those canonical results. This keeps
the source and policy basis paired before peer candidates are constructed; a
matching digest alone cannot admit replaced scans or coverage. No report field
or CLI/MCP contract changed.

## Component peer assignment source route

The component peer scan returns immutable assignment observations and keeps
exact component identities and shared anchors in
`component_peer_pin_source_types.py`. The component candidate evidence owner
renders the stable reviewer prompt from those records. Candidate-count
assembly converts generic strict-majority outliers to typed source rows in
`component_peer_pin_models.py`; `component_peer_pin_report_candidates.py`
rebuilds the same candidates when a report is loaded. The report validator
checks the source rows against the full finding projection and report netlist
digest. This keeps source facts, rule rendering, and report restoration under
separate theme owners.

The generic power-input divergence rule uses the same candidate renderer for live scans and report
restoration. Its coverage row retains exact peer assignments and pin functions, while report
validation reconciles the full finding projection. Schema 32 requires those sources; the prior
schema remains readable for count-only reports. See the
[design-lint data route](DESIGN_LINT_DATA_ROUTING.md#generic-component-power-input-divergence-report-route).

## Generic component-peer open report route

The all-open and mixed-open component-peer checks retain typed live scan
evidence, but a finding-count-only report previously lost the exact peer
identity, member component metadata, each target pin's original function and
zero-or-one net assignment, and the shared anchor pins and net. Schema 51 now
captures these facts in `component_peer_pin_open_report_models.py`; capture and
candidate restoration live in `component_peer_pin_open_report_candidates.py`.
The report validator uses the same canonical prompt and evidence projection as
the live candidate and compares the complete saved findings. Current schema
reports require an empty source collection when a rule has no findings, and
schema 50 remains readable. Rule predicates, default-off policy, and approval
meaning are unchanged.

## Mapped oscillator output-path report route

Live oscillator candidates already retain the authored path map, exact mismatch
observation, and netlist identity. Earlier saved reports kept only the mapped
run's map hash and finding count, so they could not reconstruct the finding
projection. Schema 52 adds `oscillator_output_path_candidate_source_scan` with
the authored map, its verified digest, the report netlist digest, requirement
scope, and typed mismatch rows. Capture and restore are owned by
`design_lint_oscillator_output_path_report_sources.py`; row shape and map
consistency are owned by `oscillator_output_path_report_source_models.py`;
`design_lint_report_oscillator_output_path_validation.py` checks the full saved
finding projection through the live candidate owner. Schema 51 remains readable
with its previous count-based compatibility behavior. Empty configured scans
retain their map and an empty candidate tuple; unconfigured checks carry no
scan. Rule detection, report wording, policy disposition, and electrical
approval meaning are unchanged.

## Connector passive-return report source route

The connector scan's passive-return assignment divergence is projected into
typed peer rows by `connector_peer_pin_candidate_results.py`. Each report row
retains the relevant connector identity and inventory, passive return role,
net assignments, common anchors, and any reviewed peer-assignment basis.
`connector_peer_pin_report_candidates.py` is the single source/candidate
conversion owner for both live scans and report restoration. The report
validator rebuilds those candidates and reconciles their complete evidence
with the persisted findings. Schema 28 requires the route; schema 27 retains
the count-only compatibility behavior. This is an evidence-route improvement,
not a change to electrical policy or a reason to split modules by line count.

## Named connector footprint-divergence report route

The footprint-alias scan feeds the named signal, power-input, power-output,
passive, and passive-supply rules. Their typed native evidence is captured as
one report row per finding by
`connector_footprint_named_divergence_report_candidates.py`. The source model
in `connector_footprint_named_divergence_report_models.py` retains the exact
peer assignments, native pin inventories and metadata, common anchors, and
reviewed peer scope. The shared evidence owner supplies stable subjects and
rule-specific messages to both scan and restore paths. The connector report
validator rebuilds candidates and checks complete finding parity; schema 29
requires the rows while schema 28 remains count-compatible.

The route makes reviewer context explicit without changing rule ownership,
predicate behavior, or policy. Named passive and passive-supply findings
remain separate by rule ID while sharing the existing passive-divergence
coverage count.

## Named connector footprint all-open report source route

The named power-input, power-output, signal, and passive-supply all-open
findings retain typed peer and shared-anchor source rows in report schema 30.
The report source converter shares candidate subjects, messages, and evidence
projection with the live scan path; the report validator compares the complete
restored finding. Schema 29 remains readable with count-only all-open data.
Rule predicates and their review policy stay with their existing evaluator
modules. The route adds report context without splitting files to satisfy line
thresholds.

## Generic connector peer-assignment divergence report route

The generic connector peer-assignment divergence scan emits a typed candidate
from `connector_peer_pin_findings.py`. The shared subject, prompt, and evidence
projection are owned by `connector_peer_candidate_evidence.py`. The report
source model and bidirectional converter live in
`connector_peer_pin_divergence_report_models.py` and
`connector_peer_pin_divergence_report_candidates.py`; candidate collection
passes those source rows through connector coverage. The focused report
validator reconstructs candidates and checks the complete finding projection,
including the PART_ID source-row/count relationship.

Schema 31 requires the source rows; schema 30 retains the count-compatible
reader. The route preserves assigned nets, missing/generic functions, exact
peer identity, reviewed scope, and common numeric anchors. It does not change
the predicate, REVIEW disposition, CLI/MCP surface, or electrical meaning.

## Open-output bias candidate and report route

The open-collector/open-emitter heuristic remains owned by
`open_drain_heuristics.py`. Typed live candidate assembly now sits in
`design_lint_open_output_bias_candidates.py`, separate from the control-input
scanner. Saved-report validation reruns the same capability from the
normalized netlist retained in the schema-58 candidate source scan and
reconciles the complete signal-rule finding projection. The existing control
source scan remains readable for older schema-36 through schema-57 reports.
No new report field or schema version is needed, and the route preserves the
existing review prompt and disposition.
