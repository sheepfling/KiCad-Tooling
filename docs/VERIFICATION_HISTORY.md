# Verification history

Compare two explicitly saved [project overviews](REVIEW_OVERVIEW.md) for the
same project. Run this from the project checkout or pass `--root`:

```sh
kicad-team verification-history --project <id> \
  --baseline build/review-overview/<older>/overview.json \
  --candidate build/review-overview/<newer>/overview.json \
  --baseline-release releases/<older>.json \
  --candidate-release releases/<newer>.json \
  --baseline-readiness build/release-readiness-view/<older>/readiness.json \
  --candidate-readiness build/release-readiness-view/<newer>/readiness.json
```

Release manifests are optional and must be chosen explicitly. The command
writes a fresh ignored `build/verification-history/<project>-<run>/` with an
offline `index.html` and typed `history.json`. Saved
[release readiness views](RELEASE_READINESS_VIEW.md) are optional, must be
selected explicitly, and should be paired with the manifests they checked. The command
supports `--output` for a fresh
`build/` directory and `--format json` for the structured result. MCP
`export_verification_history` uses the same service when exports are enabled;
it takes the selected paths plus a fresh `view_id`.

The two overview files anchor recorded source hashes, project manifest hashes,
selected receipt hashes, and capture-time freshness. The comparison rechecks
each selected receipt hash and reads the saved native check and findings
details only when the receipt still matches. It shows source-file hash changes,
individual `PASS`, `FAIL`, and `NOT_RUN` native checks, added or removed
findings, and possible fingerprint changes. A changed fingerprint is paired
only when a rule and title uniquely match on both sides; changed evidence
fields, severity, description, and markers are explained. Duplicate matches
remain separate rather than being treated as one finding.

When both overviews select saved verification summaries, the page also compares
their retained overall, portable, doctor, native, design-lint, electrical, and
diagnosis stage statuses. A stage absent from an intact summary is `NOT_RUN`;
a missing, changed, or unavailable summary instead makes every stage
`MISSING`, `STALE`, or `UNAVAILABLE`. These are historical reported outcomes,
not freshly executed checks. New verification runs save a separate checkout
input and stage-output manifest, which the overview uses for freshness. History
rechecks a manifest captured by the overview and every output hash it records
before showing that summary's stage results. A changed or missing manifest or
stage file makes those stages `STALE`. Older summaries without a captured
manifest remain readable with summary-hash integrity only; their overview
freshness remains `UNKNOWN`.

`CURRENT` on a snapshot means its saved source inventory and manifest bytes
matched the live project when the history page was created. `HISTORICAL` means
they differed. This is separate from the freshness stamped on the original
overview. A selected receipt that is now missing, changed, or malformed gets
its own state. Missing findings evidence produces **no finding delta**; it
cannot be read as resolution. The page must be regenerated after inputs change.
Historical source differences do not, by themselves, corrupt intact saved
verification files.

When both baseline and candidate select readable release manifests, the view
compares their declared artifact IDs, paths, hashes, and present byte state.
Schema 4 records `artifact_comparison_available`; if either manifest was not
selected or could not be read, artifact deltas are unavailable rather than
treating that side as an empty inventory. Schema 5 applies the same availability
contract to manifest-status and named-approval deltas. It retains the raw
before/after values when either selected manifest is unavailable, sets both
typed deltas to `None`, and records `comparison_available: false`; the saved
JSON omits the null delta members. Older reports remain readable; the renderer
infers comparison availability from their retained manifest identities without
rewriting their JSON. Manifest-to-snapshot commit relation and each artifact's
byte integrity remain separate from whether the inventories can be compared.
The authored release status is displayed as source data, separate from actual
packaging, approval, electrical judgment, or manufacturing authorization. This
command performs none of those actions.

When readiness receipts are selected, the view compares the computed policy
statuses and issue codes from each saved check. It rechecks the receipt page,
selected release manifest hash, native snapshot commit and source inventory,
and directly declared evidence/artifact files. A missing, changed, or malformed
input makes the receipt `MISSING`, `STALE`, or `UNAVAILABLE`; its saved policy
status stays labeled as a historical outcome. Issue-code deltas are available
only when both receipts are `CURRENT` and all four recorded readiness checks
passed. Older schemas keep unrecorded checks unknown, so a current receipt can
still have unavailable issue-code comparison. No check is rerun during history
export.
