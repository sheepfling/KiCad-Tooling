# Verification history data routing

## Purpose and boundary

Verification history compares two explicitly selected saved review snapshots.
It reports changes in captured sources, evidence, checks, findings, release
artifacts, and readiness. It does not rerun the engineering checks represented
by those snapshots.

## Route

| Stage                    | Owner and input                                                                                                                                                                                                           | Contract and boundary                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Request                  | CLI/MCP `export_verification_history`; project ID, baseline/candidate overview paths, optional release/readiness paths, optional output                                                                                   | Both adapters call `compare_verification_history` and return the same typed report.                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| Current project source   | `project_source_identity.current_project_source_identity` → `CurrentProjectSourceIdentity`                                                                                                                                | Combines the captured project configuration, canonical declared-source hashes, and selected manifest digest in one immutable named value. History and timeline freshness compare it intact; snapshot loading reads its named hash and manifest fields. Review handoff and supplier analysis share this owner.                                                                                                                                                                                                          |
| Selected snapshots       | `report_receipt_access.selected_report_receipt_path`, then `verification_history_evidence.load_snapshot` and `read_report_receipt`; `verification_history_snapshot_models.SavedSnapshot` owns the shared in-memory record | Selects overview and receipt paths inside generated build scopes, then binds each parsed model to the exact regular-file bytes in `SavedSnapshot`. History, timeline, readiness, freshness, and review handoff consume the typed record; the evidence module retains a compatibility re-export. Retained evidence is compared without rerunning checks. Verification-manifest read states and each consumer's missing/unavailable policy are specified in the [manifest route](VERIFICATION_MANIFEST_DATA_ROUTING.md). |
| Optional release inputs  | `load_release`, then `load_readiness`                                                                                                                                                                                     | Produces typed `HistoryRelease` and `HistoryReadiness` records. `HistoryRelease` retains manifest-authored status and `ReleaseApproval`; readiness retains separate computed `PASS`/`FAIL` and receipt freshness. Missing, stale, mismatched, and unavailable states remain explicit.                                                                                                                                                                                                                                  |
| Freshness                | `VerificationHistoryFreshnessEvidence`                                                                                                                                                                                    | A frozen owner retains the project source identity and every selected snapshot, release, and readiness result. `verify()` reloads those inputs and rejects changes.                                                                                                                                                                                                                                                                                                                                                    |
| Comparison and rendering | `verification_history_changes`, `verification_history.py`, and `render_verification_history`                                                                                                                              | Schemas 5 and 6 report manifest-status and named-approval deltas separately from computed readiness. Schemas 4 through 6 record artifact-comparison availability; schemas 5 and 6 also record approval-comparison availability and validate both against the selected manifests. Source-commit relation and artifact byte integrity remain separate. The shared escaped summary labels identity authentication `NOT_PROVIDED`; the JSON report retains its output path and rendered-page digest.                       |
| Publication              | `staged_source_bound_receipt`                                                                                                                                                                                             | Writes `index.html` and `history.json` to a private same-filesystem stage, rechecks evidence after serialization, then atomically publishes. A failed recheck removes the stage and reserved final directory.                                                                                                                                                                                                                                                                                                          |

## Result semantics

The overview outcome text uses `OverviewOutcomeText` in both
`review_overview_models.OverviewItem` and `verification_history_models.HistoryEvidence`.
History preserves the status text from the selected overview, including
composite findings labels, while `captured_freshness` and `integrity` remain
separate typed fields. Status is not rewritten to imply that the receipt is
current; existing string serialization is unchanged.

The CLI and MCP operation both use `compare_verification_history`. Schema 4
compares manifest-authored release status and approval separately from computed
readiness; schemas 1, 2, and 3 remain readable. The final freshness check covers
project source, both selected overviews and their receipts, optional release
manifests and artifacts, and optional readiness receipts and declared inputs. A
mutation during rendering rejects publication without leaving a partial report.

`project_source_identity.current_project_source_identity` is shared with review
handoff, supplier analysis, and timeline. It keeps the source inventory and
selected manifest digest paired through capture and recheck; consumers that
need only project file hashes read `source_hashes` explicitly. History-specific
receipt parsing remains in `verification_history_evidence.py`.

Verification-history schema 4 compares selected manifest status and named
approval fields separately from the selected readiness receipt's computed
status and integrity. It also records whether both selected release manifests
were read before deriving artifact deltas. The renderer labels reviewer and integrator names,
approval date, and evidence IDs as manifest-authored declarations.
`identity_authentication` is `NOT_PROVIDED`; these names are not verified
identities. Reports from schemas 1, 2, and 3 remain readable and show the
approval comparison as unavailable when the older report did not retain it.
The shared approval renderer accepts `HistoryReleaseStatus` directly, while
the readiness view passes its `ReleaseStatus` enum. Neither route widens its
source status to plain `str` at the rendering boundary.

Release artifact kinds enter history from the selected manifest. The producer
currently declares a closed enum, while the saved-history projection retains a
non-empty, open kind label. This preserves an exact recorded label when history
is read by tooling that may not yet recognize a later producer value. The JSON
field and current values are unchanged; empty labels are rejected.

Artifact deltas are available only when both selected release manifests were
read and parsed. A missing or unselected manifest is not an empty artifact
inventory. Schema 4 carries `artifact_comparison_available` and validates the
delta records against the retained manifest inventories. Manifest-to-snapshot
commit relation and per-artifact byte integrity remain separate evidence.
Older schemas omit this field; the renderer infers availability from the two
retained manifest identities without rewriting their saved JSON.

Schema 5 also adds `release_approval_change.comparison_available`. Status and
named-approval deltas are present only when both selected manifests were read
and parsed. When either manifest is unselected, missing, or unreadable, history
keeps the selected before/after status and approval values but leaves both
typed deltas `None`; the saved JSON omits those null delta members and records
`comparison_available: false`. The renderer labels the comparison unavailable
rather than turning a missing or unselected manifest into an approval addition
or status change. For schemas 3 and 4, the renderer infers whether it can show
the saved deltas from the retained manifest identities; it does not rewrite
those older reports. Schemas 1 through 4 remain readable.

Schema 6 represents an unreadable or invalid selected release manifest as
`HistoryRelease.status: UNAVAILABLE`, with no manifest digest and
`source_relation: UNKNOWN`. A missing manifest remains `MISSING`. Unsafe or
unreadable declared artifacts retain per-artifact `integrity: UNAVAILABLE`;
missing files remain `MISSING` and digest mismatches remain `STALE`. Manifest
comparison is unavailable until both manifest byte identities were read.
Schemas 1 through 5 retain their prior read behavior.

## Source commit binding

`ValidationSummary.checked_commit` is a non-empty producer observation. It can
contain a canonical Git hash or a capture-state sentinel such as
`LOCAL_UNBOUND`. `HistorySnapshot.source_commit` keeps that raw value in its
existing JSON field as an open non-empty string. Its `git_commit_value`
property parses only canonical `GitCommit` values for comparisons.

Release manifests retain a typed `GitCommit | None`. When the selected snapshot
does not contain a parseable commit, release source relation is `UNKNOWN`; the
sentinel is not reported as a hash mismatch. Readiness integrity is
`UNAVAILABLE` when the only unresolved binding is the missing snapshot commit.
An independently detected readiness receipt fault still makes integrity
`STALE`. JSON keys, current raw observations, and report schema are unchanged.

## Readiness issue-code comparison

`HistoryReadinessChange.comparison_available` is true only when both selected
readiness receipts are selected, have `CURRENT` integrity, and all four
captured checks are true: source stability, complete artifact enumeration,
matching evidence references, and matching report-declared artifact digests.
The shared blocker projection distinguishes an unselected receipt, a selected
receipt that is not current, checks that were not recorded, and checks that
failed. `None` therefore remains distinct from `false` in both the typed route
and rendered report. When available, the model checks that added and removed
issue codes exactly match the retained before/after receipts. A false
availability flag cannot carry issue-code deltas.

History schemas 1 through 4 predate the readiness-comparison flag. Their HTML
states that issue-code comparison was not recorded and does not derive deltas,
even when retained before/after receipts contain different issue-code lists.

Readiness integrity stays `UNAVAILABLE` when no release manifest was selected
or when the selected manifest is missing or unreadable; the retained
`HistoryRelease.status` preserves whether the manifest is `MISSING` or
`UNAVAILABLE`. A readable manifest with a path or digest mismatch is `STALE`.
If both kinds of evidence occur, a confirmed stale condition takes precedence
over an unverifiable binding. This prevents absent manifest metadata from
being treated as proof that the readiness receipt is stale.

Readiness receipts capture `source_hashes` across the checkout, while a
`HistorySnapshot` retains hashes only for the selected project's declared
source roots. Binding compares every project-source path and digest against
the checkout inventory; additional checkout paths are expected. A missing or
mismatched project-source entry is `STALE`. Exact map equality would confuse
these two intentionally different scopes.

Older readiness schemas remain readable. Check fields they did not record stay
`None`; history does not turn an unknown check into either `false` or a pass.
`integrity: CURRENT` describes whether the selected receipt's current page,
source, manifest, and declared-input bindings are intact. It does not imply
that every readiness check was recorded. Because omitted outcomes stay
incomplete, issue-code deltas are unavailable even when receipt integrity is
current. The saved report schema and CLI/MCP surface remain unchanged.

The selected readiness page must also be bound by a recorded `index.html`
digest. If the page exists but the digest is absent, integrity is
`UNAVAILABLE`; if the page is missing or differs from a recorded digest,
integrity is `STALE`. Two absent values do not establish a current page.

Older history reports that omit the comparison flag remain readable with its
conservative false default. Schemas 5 and 6 require the flag to match the
retained receipt and check evidence; a report cannot suppress an available
comparison or claim one without its source evidence. Schemas 1 through 4 did
not record comparison availability, so the HTML says so and does not
reconstruct historical deltas. For current reports, unavailable summaries
name the blocker instead of attributing every case to a receipt mismatch.

`HistoryReadiness.comparison_key` is the shared typed projection for the
summary `change`: readiness status, issue codes, receipt integrity, source
stability, artifact-enumeration completeness, evidence-reference matching, and
report-artifact digest matching. Pairwise history and ordered timeline use the
same key. Timeline issue-code deltas use the same availability predicate as
history; current receipt integrity alone is insufficient without all four
captured checks. Schema-v5 history validation checks the summary label against
the retained before/after states. Schemas 1 through 4 remain readable without
that newer validation.

Schema-v5 history validation also binds `source_changes` to the retained
baseline and candidate source-hash inventories. Every path must appear exactly
once, its before/after hashes must match the selected snapshots, and its change
label must match those hashes. Schemas 1 through 4 remain readable without
this added cross-field check.

Schema-v5 history validation also checks that each evidence-change kind agrees
with both retained evidence records and that its `change` label matches those
records. Stage-change labels must match their retained before/after states.
Schema-2 timeline transitions use the same validation owner. Schemas 1 through
4 of history and schema 1 of timeline retain their prior read behavior.
