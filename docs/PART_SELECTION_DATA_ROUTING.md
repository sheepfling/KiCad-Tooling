# Reviewed-parts route and acceptance boundary

This map follows a project-authored part choice from its catalog record through
source edits and later release checks. It names the evidence and decision each
stage owns. A selection plan is a source-edit workflow; purchase, build, and
release approval remain separate decisions.

## End-to-end route

```mermaid
flowchart TD
    A["Project-authored part catalog, CAD bindings, project contracts"] --> B["Capture part-source preconditions"]
    B --> C["Inspect fresh native netlist and component inventory"]
    C --> D{"Eligible catalog choices?"}
    D -->|none| E["NEEDS_CATALOG"]
    D -->|stale or invalid| F["BLOCKED"]
    D -->|yes| G["Draft PartSelectionMap"]
    G --> H["Preview edits and validate current sources"]
    H --> I["Locked map, exact edit diff, after-hashes"]
    I --> J{"Apply locked map?"}
    J -->|preview only| K["PLAN"]
    J -->|apply| L["Apply guarded schematic, manifest, and preference edits"]
    L --> M{"PCB footprint update pending?"}
    M -->|yes| N["Update PCB, save, then preview model sync"]
    M -->|no| O["Current project source state"]
    N --> O
    O --> P["Release capture from clean source commit, product variant, and exact native BOM"]
    P --> Q["Compare product population and KiCad PART_ID identity"]
    Q --> R["Apply separate release policy and reviewer approval"]
```

Release preparation reads the current project and product records plus the
retained native BOM. It does not consume the picker or selection report as
approval evidence. The applied source edits become inputs to a later release
review only after the project has a clean source revision and fresh native
evidence.

## Captured project configuration handoff

The picker and selection preview capture one typed `ProjectConfigurationSources`
value for their selected project and pass that same value through the related
work: native contract inspection, schematic component inventory, catalog and
model resolution, footprint validation, CAD preview, and source freshness
checks. `PartCadSourceSnapshot` retains this capture internally so
`resume_selection` can reuse it. Standalone CAD operations still capture their
own configuration when no caller supplies one.

The captured source object is an in-memory route contract. It is not added to
the persisted `PartSelectionMap`: its `preconditions` member keeps the existing
mapping from repository paths to SHA-256 digests or `null` for absent inputs.
Apply rechecks that persisted map around each replacement and observes the
expected post-write hashes at the transaction boundary.

## Owners, data, and decision boundaries

| Stage                         | Owner and input                                                                                                                | Output                                                                                                  | Decision boundary                                                                                                                                                                                                                                                                                     |
| ----------------------------- | ------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Authored intent               | Project discovery and manifest; `PartsCatalog` / `PartRecord`; product assemblies and variants                                 | Part status, purchase identity, optional CAD binding, project requirements, expected product population | These are project-authored records. `PartRecord` has no per-part reviewer identity or review-evidence field.                                                                                                                                                                                          |
| Source admission              | `part_selection_sources.capture_part_cad_source_snapshot`                                                                      | `PartCadSourceSnapshot` keyed to the selected project and source preconditions                          | Binds declared source roots, catalog and policy inputs, registered project manifests, candidate CAD assets, and the preferences path even when absent. Added, changed, removed, or newly present inputs make the snapshot stale.                                                                      |
| Candidate and native evidence | `part_picker.create_picker`; `part_selection_sources.part_candidate_problem` and `resolve_part_cad_model`                      | `PartPickerReport` with `READY`, `NEEDS_CATALOG`, or `BLOCKED` status and a `PartSelectionMap` template | Requires ready, source-matched native evidence; the native netlist inventory must match the editable schematic. A choice needs `APPROVED` catalog status, a CAD binding, non-placeholder identity, matching symbol/value, a declared resolvable model, and a successful CAD preview.                  |
| Preview and lock              | `part_picker.selection` and `_planned_edits`                                                                                   | `selection.diff`, `selection-locked.json`, exact planned source edits, output hashes, and `PLAN` status | Revalidates source preconditions, checks each reference against an eligible catalog part, and records expected post-edit hashes. Preview does not write the project sources.                                                                                                                          |
| Apply and PCB follow-up       | CLI `parts.py`; MCP `mcp_parts_extensions.py`; shared `part_picker.selection` / `resume_selection`                             | `APPLIED`, `APPLIED_NEEDS_PCB_UPDATE`, or `BLOCKED`                                                     | Apply requires a locked map whose edits and hashes still match. Changes are staged and source preconditions are checked around each replacement. Pending footprint references require a KiCad PCB update followed by a sync preview.                                                                  |
| Release population            | `release_population.capture_release_bom_population` and `verify_board_population_from_source`; `product.check_project_netlist` | Source-bound native BOM population and product / project identity comparison                            | Uses the exact retained BOM bytes, report digest, clean source commit, project, and variant. It checks population and `PART_ID` identity; it does not derive release approval from the picker report.                                                                                                 |
| Release approval              | `release_approval.review_release_approval`                                                                                     | Approval-policy issues and captured governance records                                                  | Applies requirements by release class. Where approval is required, it checks approved status, retained evidence references, named actors, governance rosters, and required reviewer roles, including mechanical review for PCB release. This policy is separate from the catalog's `APPROVED` status. |

### Surface contract

CLI and MCP use the same typed selection service. The CLI accepts a selection
JSON path and can optionally receive `--expected-sha256`; when supplied, it
stages and applies only bytes matching that digest. MCP apply requires the
reviewed artifact digest and stages the exact matching bytes. This adapter
constraint is recorded under `reviewed-part-selection` in
`kicad_tooling/tool-surfaces.json`; the parity regression is
`PartsExtensionsTests.test_picker_selection_and_sync_cli_protocol_parity`.
The local assistant also calls the same operation. All three surfaces receive
the report after the operation has published it; none writes report files
after source edits return.

## Receipt and source-edit commit

`part_selection_publication.py` owns the selection receipt stage. It writes
`selection.diff`, the locked map, and the JSON/text/HTML report beside the
reserved output directory, then verifies the exact filenames and bytes before
publication. For apply, `part_picker._apply_edits` performs its final
post-write source check and publishes the staged receipt inside the same
rollback boundary. If receipt publication fails, successfully replaced source
files are restored before a `BLOCKED` report is retained. Preview and
model-sync reports use the same staged writer without source mutation.

This coordinates ordinary write failures and source rollback. It does not
claim power-loss atomicity across project files and the ignored build receipt.

## Automatic CAD and sourced-library import commit

`cad_source_transaction.py` owns source replacement, rollback, byte-diff
rendering, and staged receipt publication for both `auto_cad.py` and
`cad_library.py`. Each operation stages the locked plan, diff, and final report
and verifies their exact bytes before the first project edit. The transaction
rechecks source preconditions before and after each replacement, then publishes
the staged directory from inside the same rollback boundary. If replacement or
receipt publication fails, the operation restores its changed sources and
retains a `BLOCKED` report with the reviewed plan and diff when those artifacts
were already prepared. The adapters no longer import private edit helpers from
one another.

The receipt rename and source edits handle ordinary process failures; they do
not claim power-loss atomicity across project files and ignored build output.

## Failure states to preserve

| Condition                                                                           | Observable result                                                                    | Required next decision                                                                   |
| ----------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------- |
| Catalog has no eligible part for a fitted reference                                 | `NEEDS_CATALOG`, with candidate reasons                                              | Supply project-owned part identity and CAD binding, then recapture.                      |
| Source snapshot or native netlist is stale, mismatched, or incomplete               | `BLOCKED`; picker does not write a selection draft                                   | Refresh the source or native capture and review again.                                   |
| Assignment names an unoffered part or changes symbol/value                          | `BLOCKED` during preview                                                             | Choose an eligible catalog candidate or correct the authored requirements.               |
| Locked map or calculated after-hashes no longer match                               | `BLOCKED`; no stale edits are applied                                                | Re-preview the current map and inspect the new diff.                                     |
| Applying leaves schematic references without matching PCB footprints                | `APPLIED_NEEDS_PCB_UPDATE`                                                           | Update PCB from schematic, save, and preview model synchronization.                      |
| Native BOM differs from the selected product variant                                | Population verification raises a mismatch with missing, extra, or changed references | Resolve product exclusions, variant overrides, or KiCad `PART_ID` values before release. |
| Release approval lacks required status, evidence, actors, or governance assignments | Release approval returns policy issues                                               | Obtain the required project-governed evidence and reviewer decisions.                    |

## Authorization and SA-09 acceptance

`PartPickerReport` and `PartSelectionReport` serialize
`purchase_authorized=false` and `build_authorized=false`. `PartStatus.APPROVED`
is an authored catalog status. The current `PartRecord` schema does not retain
who independently reviewed a part, what evidence they reviewed, or which
project/cohort that review covered. A matching native BOM establishes identity
and population against project/product records; it does not establish
electrical suitability, mechanical fit, supplier availability, or release
approval.

SA-09's reviewed-parts journey needs a separate public or reviewed project
checkout with real catalog identities, reviewed CAD bindings and declared
model sources, a source-matched native selection/apply route, and independent
part-review evidence tied to a named reviewer and project/cohort. Its release
portion must then exercise the clean-revision BOM population check and the
separate release-approval policy. Keep the approval record project-owned. Do
not add reviewer fields to the reusable catalog model until an actual project
record establishes the contract and evidence owner. The recorded
`KiCad-Test` `NEEDS_CATALOG` run remains the safe blocked-path control, not a
successful reviewed-parts journey.
