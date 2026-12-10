# Verification timeline data routing

The CLI and MCP `export_verification_timeline` adapters call
`build_verification_timeline` in `hwrepo/verification_timeline.py`. The
service compares only the saved points the caller explicitly selects; it does
not rerun their engineering checks.

## Captured inputs

The request carries two to 32 uniquely labeled overview selections in the
order to display. Each point can also select a saved release manifest and
readiness receipt. The service captures the configured project source hashes
and manifest digest through
`project_source_identity.current_project_source_identity`, then loads each
overview, its closed evidence receipts, optional release artifact evidence, and
optional readiness data. Missing,
stale, unavailable, and `NOT_RUN` states remain distinct. Git ancestry is
reported only when Git proves it from the retained commit identities; the view
does not infer dates or chronology.

`VerificationTimelineFreshnessEvidence` retains the source identity and every
loaded point. Before publication it reloads the project sources, selected
overviews, release manifests and artifacts, and readiness receipts, rejecting
any change from the captured timeline inputs.

## Publication and semantics

The service writes `index.html` and `timeline.json` to a private sibling stage
under the established `build/verification-timeline/` output. The freshness
owner reconstructs the typed report and rendered page from the captured
points, then checks both staged files and the exact file inventory before the
shared publisher atomically makes the receipt visible. Late input changes or
staged-file tampering remove the stage and reserved final directory.

Schemas 2, 3, and 4 require between two and 32 uniquely labeled points and exactly
one transition for each adjacent pair in the caller's order. The model and
service share the MAX_TIMELINE_POINTS limit. Each readiness summary is also
validated against the two retained readiness records and uses the same
seven-field comparison key and issue-code availability gate as pairwise
history. Schema 4 binds issue-code comparison availability to the selected
receipt paths, their integrity, and all four recorded evidence checks. A
current report cannot suppress a comparison supported by its retained inputs.
For schemas 2 through 4, each transition's before/after readiness records must
match the adjacent timeline points. Point and transition summaries show the
retained issue-code lists and display each check as `passed`, `failed`, or
`not recorded`, preserving `false` separately from `None`. Older timeline
schemas remain readable; when their readiness data has no blockers but the
comparison flag was not recorded, the HTML shows both retained lists, says
availability was not recorded, and does not reconstruct issue-code deltas.
Schema 4 carries explicit
artifact-comparison availability and checks it against the selected
release-manifest identities. A false value means the artifact delta tuple is
unavailable, rather than an empty authored inventory.
Schema 4 also carries the explicit `UNAVAILABLE` release-manifest and artifact
states introduced by verification history schema 6. Schemas 1 through 3 remain
readable with their prior route validation. Artifact names, selected point
order, and CLI/MCP operation remain unchanged. The timeline is historical
evidence only; it does not rerun checks, infer reviewer identity, or grant
engineering, release, or manufacturing approval.
