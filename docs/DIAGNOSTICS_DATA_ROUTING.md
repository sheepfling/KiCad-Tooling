# Project diagnostics and rescue data routing

This route describes how project diagnosis and local rescue turn user intent,
project configuration, and optional saved evidence into repair guidance. It
keeps coaching reports separate from verification, engineering approval, and
release authority.

## Operation boundaries

| Operation         | Request and owner                                                         | Result                                                              | Authority                                                                     |
| ----------------- | ------------------------------------------------------------------------- | ------------------------------------------------------------------- | ----------------------------------------------------------------------------- |
| Project diagnosis | `ProjectDiagnosticRequest` through `diagnostics.diagnose_project_request` | `DiagnosticReport` with portable, native, and optional BOM findings | Coaching only; `build_authorized` is false                                    |
| Import diagnosis  | `ImportDiagnosticRequest` through `diagnostics.diagnose_import_request`   | Findings from a dry-run import preview                              | No source is copied and no project is created                                 |
| Local rescue      | `ProjectRescueRequest` through `rescue.rescue_project_request`            | `LocalRescueReport` for one selected project island                 | Partial and read-only; never satisfies CI, release, or engineering acceptance |

The template CLI and MCP workflow call these shared services. Positional
Python functions remain compatibility adapters. The `DiagnosticJournal`
requires the same repository root and project ID as the request; receipts live
under ignored `build/diagnostics/` unless the caller selects a permitted
external output directory.

Project and import diagnosis share `DiagnosticReport`. Its status is validated
against blocking findings: `NEEDS_WORK` requires one or more `BLOCKING`
findings, and `PASS` permits review-only findings but no blocking findings.
The report remains coaching output and never authorizes a build.

## Import preview and application route

`importing.import_project(..., dry_run=True)` owns the selected source file
inventory and preview hashes used by import diagnosis, import review, and bulk
intake. It parses schematic `Sheetfile` relationships from stable captured
bytes and uses those same digests in the preview. Before returning a dry-run
preview, it checks that source-tree membership and every included file digest
still match the captured view. A change produces a failed `ProjectImportReport`
so diagnosis can report a blocking import finding instead of using a mixed
preview.

`ProjectImportReport.status` is validated against its retained `issues`:
`PASS` requires an empty issue tuple, while `FAIL` requires at least one issue.
This keeps a saved preview's result reproducible from its own facts. It does
not make a passing import an engineering approval; the receipt remains marked
for review and copied-source digests retain their separate provenance role.

`ImportReviewFreshnessEvidence` rechecks the full review around rendering and
staged publication. Applying a saved review checks the report and HTML digests,
repository configuration, and current preview, then verifies each copied file
against its reviewed hash. Bulk `scan_imports` returns per-project previews as
an intake aid; every candidate still needs an individual review before import.
The import-review ownership and publication contract is in
[`IMPORT_REVIEW_DATA_ROUTING.md`](IMPORT_REVIEW_DATA_ROUTING.md).

Project scaffolding, import preview, and repository inventory reports validate
`PASS` or `FAIL` against their own retained issue collections. The shared
status predicate preserves each report's issue type and authority boundary:
import still requires review, and inventory input success does not validate a
design. See the [project report status route](REPORT_STATUS_DATA_ROUTING.md).

The saved `ImportReviewReport.status` is validated against the retained source
suffix and its preview and diagnosis reports. `PREVIEW_CLEAR` requires a
`.kicad_pro` source and both child reports to pass; `NEEDS_WORK` requires a
supported source with at least one non-passing child; other source suffixes
require `UNSUPPORTED_FORMAT`. The apply route still checks the current preview
and exact copied-source identities before copying.

## Direct import diagnosis route

`diagnostics.diagnose_import_request` adds its own identity receipt around the
dry-run preview and CAD dependency evaluation. Before preview, the
`diagnostic_import_input_identity` owner captures the project discovery and
repository-layout sources, toolchain catalog and selected KiCad version,
project template, source project/root, and unused destination. CAD parser files
are then captured only when their bytes match the hashes in the passing import
preview; `repository.cad_dependencies` parses those exact bytes.

At closeout, the owner rechecks discovery and layout, the toolchain catalog,
template, complete source-tree membership and copied-file hashes, and continued
absence of the destination. Drift produces blocking import-diagnosis findings.
The journal retains `import-input-identity.json` beside the preview and stage
receipts. This versioned
`ImportDiagnosticInputIdentityManifest` is intentionally separate from the
project diagnosis `input-identity.json`: each route owns the identities and
freshness checks for the inputs it consumed. Both are provenance records for
coaching and do not expand the report's authority.

## Project diagnosis route

1. **Select one project.** Capture the registry, selected project manifest,
   checks contract, and toolchain catalog into one
   `ProjectConfigurationSources`. The typed request's project ID must match
   that capture. The same capture is passed to portable checks, native report
   admission, and BOM binding.
2. **Evaluate portable policy.** Run the selected-project pipeline inside a
   `ProjectStaticPipelineCapture`. It binds the report to the selected
   `ProjectConfigurationSelection` and a checkout-wide source-hash inventory
   taken before and after the pipeline. Verification may pass this capture
   directly to diagnosis; ordinary diagnosis captures and runs its own. The
   selected configuration and source inventory are checked before findings
   use the report and again at diagnosis closeout. A changed or unavailable
   inventory blocks the report with `STALE_PORTABLE_REPORT`.
3. **Admit optional native evidence.** Read the typed native summary, require
   its project ID to match, require declared source hashes, and compare those
   hashes with the current selected source inventory. BOM binding also checks
   the native netlist digest against the summary's artifact inventory.
4. **Evaluate optional BOM identity.** Capture the parts catalog as a
   `CatalogSourceDocument[PartsCatalog]`, then compare BOM part IDs and
   training status with that parsed capture. When a native report is supplied,
   the BOM's fitted references, values, footprints, and part IDs must also
   match the source-bound netlist. Recheck the parts catalog after BOM
   evaluation and again at diagnosis closeout. A changed or unavailable
   captured catalog adds the blocking `STALE_BOM_CATALOG` finding.
5. **Close the report.** Recheck the selected project configuration, portable
   checkout inventory, native summary, consumed native artifacts, BOM, netlist,
   and parts catalog. The journal writes a typed `input-identity.json` manifest
   with each input's captured path/hash, optional-input state, and closeout
   state. A changed source adds blocking guidance. Then select a next command
   and return the typed report. The report remains guidance: it does not
   approve an electrical decision, authorize a build, or make a release
   decision.

`STALE_BOM_CATALOG` prevents catalog guidance calculated from an older catalog
revision from appearing as a current diagnostic result. Catalog parse or read
errors remain `BOM_INPUT` findings. The catalog bytes are read once for the
evaluation and identified by repository path and SHA-256; the source file is
never copied or modified. The diagnosis receipt persists this identity in a
separate, versioned `input-identity.json` file; `DiagnosticReport` remains the
coaching result and its public schema and authority are unchanged.

## Rescue route

Rescue deliberately avoids full repository discovery when peer projects may
be malformed. It selects exactly one manifest from configured project roots,
validates that island's identity, config, source inventory, and CAD references,
then returns `UNVERIFIED_GLOBAL` with a list of omitted checks. It does not
run the full portable suite, native KiCad, CI, or release checks. A `CLEAR`
local inspection therefore means only that this limited inspection found no
blocking issue; it does not mean the repository is healthy.

`LocalRescueReport` validates that `local_inspection` matches its retained
findings: `NEEDS_REPAIR` requires at least one `BLOCKING` finding, while `CLEAR`
allows review-only findings but no blocking finding. This local state remains
separate from the fixed `UNVERIFIED_GLOBAL` status and the explicit omitted
checks.

The journal records stage events, captured typed models, the final report, and
errors. It does not copy project source files. A failed stage keeps its error
receipt for diagnosis; it does not convert the partial route into a passing
result.

## Source owners and extension points

- `diagnostic_operation_models.py` owns typed project, import, and rescue
  requests.
- `importing.py` owns the ordinary import preview and staged copy; `import_review.py`
  owns review assembly, rendered receipt publication, and reviewed apply.
- `project_configuration_sources.py` owns registry, manifest, contract, and
  toolchain capture and freshness checks.
- `diagnostics.py` coordinates portable/native/BOM coaching and preserves the
  compatibility functions.
- `catalog_source_documents.py` owns stable catalog reads and freshness
  checks; BOM coaching uses it for the parts catalog.
- `diagnostics_models.py` owns public finding and report contracts.
- `rescue.py` owns the bounded one-island rescue route.
- `diagnostic_journal.py` owns ignored local stage receipts.
- `diagnostic_input_identity_models.py` owns the versioned source-identity receipt
  contract; `diagnostic_input_identity.py` owns stable file capture and manifest
  assembly for project diagnosis.
- `diagnostic_import_input_identity_models.py` owns direct-import provenance;
  `diagnostic_import_input_identity.py` captures the preview, configuration,
  template, CAD parser bytes, and closeout identities for that route.
- `template.py`, `mcp_workflow.py`, and their surface adapters present the
  shared operations without reinterpreting findings.

Add new diagnosis evidence to its domain owner, bind it to the selected
project and exact source identity, distinguish missing, malformed, stale, and
observed states, and keep the report's authority explicit. Add a serialized
field only with a deliberate schema-version and compatibility decision.

## Ownership behind the `diagnostic_*` source family

| Current owner                                                                          | Actual capability                                                                                                      | Current consumers                                                                                              |
| -------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| `diagnostic_input_identity_models.py` and `diagnostic_input_identity.py`               | Project-diagnosis provenance: exact file bytes, selected configuration, optional native/BOM inputs, and closeout state | `diagnostics.py`                                                                                               |
| `diagnostic_import_input_identity_models.py` and `diagnostic_import_input_identity.py` | Direct-import provenance: discovery, toolchain, template, previewed source/CAD bytes, destination, and closeout state  | `diagnostics.py`                                                                                               |
| `diagnostic_reporting.py`                                                              | Human-readable rendering of `DiagnosticReport`                                                                         | `template.py`, `mcp_workflow.py`, `project_verification.py`                                                    |
| `diagnostic_operation_models.py`                                                       | Typed requests for project diagnosis, import diagnosis, and rescue                                                     | `diagnostics.py`, `import_review.py`, `rescue.py`, `template.py`, `mcp_workflow.py`, `project_verification.py` |
| `diagnostic_journal_models.py` and `diagnostic_journal.py`                             | Shared run metadata, stage events, typed report writes, text output, and error receipts                                | Diagnosis, rescue, verification, foreign-PCB conversion, 3D, model population, and MCP workflow journaling     |

The prefix groups diagnosis-specific identity and presentation with shared
operation requests and a shared run journal. It does not describe one cohesive
capability owner. The journal records project scope and run progress; it does
not own source identity. Keep the current imports and receipt paths while
making the routes explicit. Do not move or split these modules from the
filename-family advisory alone. Any later namespace cleanup should follow the
shared-operation versus project-diagnosis ownership shown here.

## Verification receipt route and owner boundaries

| Stage                    | Input and freshness owner                                                                                                                                                                 | Typed result or retained output                                                                                            |
| ------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------- |
| Project selection        | `ProjectConfigurationSources` captures the registry, selected project manifest, checks contract, and toolchain catalog; `require_current` rechecks them                                   | `ProjectConfigurationSelection` passed to the later stages                                                                 |
| Portable checks          | `ProjectStaticPipelineCapture` binds the report to the selection and a checkout-wide `checkout_input_hashes` inventory taken before and after the pipeline; `require_current` checks both | `ProjectStaticPipelineReport` and `portable.json`                                                                          |
| Runner readiness         | The doctor checks tool and runner readiness against the selected configuration                                                                                                            | `TemplateDoctorReport` and `doctor.json`; it does not replace source capture                                               |
| Native validation        | The native validator records per-check source hashes and artifact hashes; `validate_native_summary_binding` checks project, kind, toolchain, catalog, and declared-source receipts        | `ValidationSummary` under `native/<project>/summary.json` and `native.json`                                                |
| Design lint              | `inspect_design_lint_request` owns project policy/source hashes and native-summary/netlist evidence, then rechecks those inputs at closeout                                               | `DesignLintReport`, including source, netlist, project-manifest, policy, and native-summary identities; `design-lint.json` |
| Electrical analysis      | `analyze_request` owns its configuration capture, electrical-input hashes, repository source state, and output artifact hashes; it rechecks configuration and repository state            | `ElectricalAnalysisReport` under `electrical/`, plus `electrical.json`                                                     |
| Verification aggregation | `ProjectVerificationReport` composes the typed stage reports and rejects a `PASS` aggregate with any non-passing stage                                                                    | `verification.json` and `verification.txt`                                                                                 |

`verify_request` passes the captured project configuration to native checks,
design lint, and electrical analysis. The coordinator takes a checkout-wide
source inventory at operation start and `save_verification_output_manifest`
compares it with a final inventory. Each stage remains the owner of its own
selected inputs, evidence semantics, and closeout checks; the parent report
does not reinterpret those inputs as one generic evidence record.

Before the v2 change, `VerificationOutputManifest` was a flat v1 receipt. It
bound `verification.json`, the operation-start checkout hashes, a
`source_stable` result, and regular files directly inside the journal
directory. It did not walk nested `native/` or `electrical/` outputs. The
typed stage reports carry their own source and artifact identities, while the
parent receipt is used by overview and history to classify saved reports as
current, stale, or unknown.

A read-only audit of ignored build receipts found 54 verification manifests.
The largest receipt tree contains 1,598 regular files, but 1,569 are under
`policy-deps/`, the generated Python environment for container execution. Four
receipts contain the environment's `policy-deps/lib64 -> lib` compatibility
symlink. The largest current manifest has 13 file hashes. Outside
`policy-deps/`, the largest sampled tree has 28 retained artifact files plus
the separately bound `verification.json`. A blanket recursive inventory would
therefore mix review evidence with a large runtime environment and would need
special handling for its symlink.

### Receipt design decision

Keep stage input identities in the reports owned by their stage. Do not add a
second aggregate map that copies native, lint, and electrical source hashes.
Evolve the existing manifest to v2 as a **stage-owned artifact index**, not a
walk of every file below the run directory. Use explicit typed artifact rows
with `stage`, journal-relative `path`, and `sha256`; keep the aggregate
`report_sha256` and run-start checkout inventory. Register the journal files
and the retained outputs of portable, runner-readiness, dependency-command,
native-runtime, native, design-lint, electrical, and diagnosis stages. Include
files below `native/` and `electrical/`; reject symlinks within those evidence
roots and require any future stage output directory to declare its owner.

Exclude the installed `policy-deps/` environment from the user-facing artifact
index. It is a generated execution environment, not a project verification
report. The one scoped exception is `policy-deps/wheelhouse/`: it holds the
small, hash-locked package inputs used to construct that environment and is
registered under the `native-runtime` stage. The thousands of installed files
remain excluded. The typed root `runtime-environment.json` records the
digest-pinned image and platform, exact CPython version and ABI, virtual
environment configuration hash, normalized installed distribution versions,
the site-packages tree hash, and a separate hash for the copied tooling tree.
Verification recomputes that identity immediately before and after the native
container command.

Runtime receipt schema 2 adds a `dependency_replay` inventory with each wheel's
distribution, version, filename, target tags, size, and SHA-256, plus the
hash-pinned `requirements.txt` identity and the host pip version used to prepare
the lock. The preparation command installs only from that wheelhouse with
`--no-index --require-hashes`. The verification manifest indexes each wheel
and the lock file, while continuing to exclude the installed environment.
Verification checks both the overlay identity and the wheelhouse before and
after native execution. This makes third-party Python dependencies
reconstructible offline when the digest-pinned image and source checkout are
available; the report does not retain project source bytes or the image layers.

Keep v1 read behavior for old receipts. The overview and history readers
resolve v2 paths relative to the journal and recheck every indexed artifact;
history also compares displayed artifact links to that index. The measured
artifact set is far below the history limit once the generated environment is
excluded; retain the 2,000-entry safety cap. A missing or unstable manifest
remains a receipt freshness/availability result and does not change the
underlying stage status or grant approval authority. Keep
`project_verification.py` as coordinator; capture and schema compatibility
belong to `verification_receipts.py`.

### Implemented receipt route (2026-11-17)

Schema 2 serializes sorted typed `{stage, path, sha256}` rows. The capture
registry assigns root reports to stages, recursively includes regular files
under `native/` and `electrical/`, selectively includes the validated
`policy-deps/wheelhouse/`, and excludes the installed environment. It rejects
unknown output names, unregistered directories, and symlinks in evidence
roots. Both review consumers use typed rows. Schema 1 still parses and
round-trips its original flat artifact map through a compatibility view. The
history limit remains 2,000 rows.

`verification_receipts.capture_verification_output_manifest` returns a frozen
`VerificationOutputManifestCapture` that keeps the selected manifest path,
parsed v1/v2 value, exact captured bytes, and digest together. Review overview
uses this capture when deriving source hashes and linking the manifest; if the
manifest changes before the link is checked, the overview marks the evidence
stale. Verification history compares the captured path and digest with the
overview's recorded link before reconciling stage outputs. The older
`read_verification_output_manifest_with_digest` tuple reader remains as a
compatibility adapter.

The diagnosis manifest remains a separate project-coaching provenance record.
The verification manifest binds the composed report and registered stage
outputs; neither receipt establishes electrical or release approval. Runtime
identity is recorded separately from report outputs. Only its validated wheel
inputs appear in the output inventory; the generated installation tree remains
excluded.

### Implemented native runtime identity route (2026-11-17)

`native_dependency_models.py` owns the typed Python ABI, installed-package,
and runtime-environment receipt. `native_dependencies.py` captures stable
regular-file hashes for the prepared site-packages overlay and copied
`kicad_tooling` tree, and refuses symlinks or special files in that overlay.
The receipt binds the digest-pinned image, Linux platform, exact interpreter
identity, inherited system packages, and virtual-environment configuration.
`project_verification.py` checks the prepared environment against the receipt
before and after the container command; the command also disables bytecode
writes. The root receipt is registered in the verification manifest and linked
from the review overview.

### Implemented native dependency replay route (2026-12-10)

`native_dependency_wheelhouse.py` owns wheel metadata capture, deterministic
hash-lock generation, and revalidation. `native_dependencies.py` resolves the
container-compatible wheel set once, writes a `requirements.txt` lock with a
SHA-256 for every wheel, and installs from that local directory with network
access disabled. Runtime receipt schema 2 retains the exact target ABI tags,
package inventory, wheel hashes, lock digest, and preparation pip version. Its
validator requires the wheels to match every installed third-party overlay
distribution.

`verification_receipts.py` selectively inventories the validated wheelhouse
as `native-runtime` artifacts under `policy-deps/wheelhouse/`. It continues to
exclude the installed overlay and compatibility symlinks. Receipt schema 1
and verification-manifest schemas 1 and 2 remain readable; the manifest wire
schema did not change. The preparation route rejects missing, extra, changed,
symlinked, or oversized wheelhouse files, with a 64 MiB bundle cap. Native
execution, stage status, and approval authority are unchanged. Offline replay
requires the same digest-pinned image and a source checkout matching the
verification manifest; no source tree or container image is copied into the
receipt.

### Replaying the retained dependency wheels

Inside that image, install the locked wheel set into the `site_packages_path`
recorded in `runtime-environment.json`. Substitute the `python.version` major
and minor components and `python.wheel_abi` from that receipt:

~~~sh
python -I -m pip install \
  --no-index \
  --find-links <policy-deps>/wheelhouse \
  --require-hashes \
  --target <policy-deps>/<site_packages_path-from-runtime-environment.json> \
  --platform manylinux2014_x86_64 \
  --implementation cp \
  --python-version <major.minor-from-runtime-environment.json> \
  --abi <wheel_abi-from-runtime-environment.json> \
  --only-binary=:all: \
  -r <policy-deps>/wheelhouse/requirements.txt
~~~

Use the recorded `dependency_replay.pip_version` when matching the preparation
tool is required. This recreates the third-party dependency overlay; the exact
source checkout and image supply the tooling package, virtual-environment
configuration, and native bindings. The receipt format supports this replay,
but there is no separate `replay` CLI command yet.
