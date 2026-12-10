# Repository source capture data routing

## Decision and evidence

Repository `SourceState` binds a report to an observed Git commit, the tracked
working-file digests, worktree status, and committed blob digests. It is
different from a project's declared source inventory and from comparisons of
saved project-source hashes.

The previous `evidence.source_state()` returned an empty `SourceState` when Git
or source reads failed. Downstream code could then confuse unavailable
identity with a captured dirty checkout, and before/after checks could report
source drift even though the second capture could not be made.

## Capture contract

`source_state_models.py` owns `SourceStateCaptureStatus`, the immutable
`SourceStateCaptureResult`, and `SourceStateCaptureComparison`.
`evidence.capture_source_state()` owns Git and file capture;
`evidence.require_source_state_capture()` lets each consumer keep its own
decision wording while refusing to treat a failed read as a source state.

| State         | Source payload | Meaning                                                                                                                           |
| ------------- | -------------- | --------------------------------------------------------------------------------------------------------------------------------- |
| `CAPTURED`    | Present        | Commit, tracked working-file hashes, worktree status, and committed hashes were observed. The `clean` field may be true or false. |
| `INVALID`     | Absent         | The Git source inventory or a tracked entry violates the source contract; diagnostic type and detail are retained.                |
| `UNAVAILABLE` | Absent         | Git, the filesystem, or a subprocess could not supply a reliable observation; captured stderr is retained when available.         |

The old `evidence.source_state()` remains a compatibility adapter that returns
the former empty state on capture failure. Critical source-sensitive consumers
must use the typed result. The `SourceState` wire model and existing report
fields remain unchanged.

For operations with start and end checks, `SourceStateCaptureComparison`
preserves both capture results and derives `STABLE`, `CHANGED`, `INVALID`, or
`UNAVAILABLE`. A stable comparison does not imply a clean worktree: captured
dirty source may remain eligible for local static analysis under that
capability's policy.

## Consumer policy now routed

- Release preparation and release-scope rechecks stop with the capture status
  when identity is unavailable or invalid. A successfully captured dirty state
  still follows the existing clean-checkout policy; a successful later capture
  that differs from the selected state is source drift.
- CLI and MCP release exports use the same captured identity. Failure before
  export is reported as an inability to establish source identity. Failure to
  recheck after export makes the report fail with a source-verification issue;
  it is not labeled as observed drift.
- Electrical analysis cannot pass without a captured source identity. A
  captured dirty checkout remains a real local observation and retains the
  existing electrical policy; it is not converted into a release approval.
- The repository-wide static pipeline records its before and after captures
  and the typed comparison in `StaticPipelineReport` and the pipeline journal.
  Its model now replays `PASS` and `FAIL` from the six child statuses, the
  `rumdl` and `mdrepo` return codes, and a `STABLE` comparison. A stable report
  must carry the exact source identity from the comparison's before capture.
  Source change and capture failure fail the pipeline. A dirty but stable
  checkout remains distinct and does not fail solely because it is dirty.
  Older reports without `source_capture` remain readable but cannot establish
  this status basis.
- Release readiness emits distinct repository findings when start or final
  source capture is invalid or unavailable. It compares start and final states
  only when both captures succeeded.
- Native project validation captures repository source before it starts and
  again when it finishes. The `ValidationSummary` retains an optional typed
  `source_capture` comparison and a `repository_source_capture` check; the
  validation status can be PASS only for `STABLE`. An initial capture failure
  prevents project preflight and native commands. `LOCAL_UNBOUND` now means a
  successful capture with no commit; failed initial captures use
  `SOURCE_CAPTURE_INVALID` or `SOURCE_CAPTURE_UNAVAILABLE` and leave `source`
  absent. The optional field preserves reads of older saved summaries.
- Retained native-evidence verification uses a typed final capture. An
  unavailable or invalid capture is reported as a failed source recheck, not
  as observed source change. Historical native summaries without the optional
  comparison retain their existing verification path.

Release preparation, readiness, export, electrical analysis, native
validation, and retained native-evidence verification keep their existing
CLI/MCP operation names. The repository-static report and native validation
summary add optional typed `source_capture` comparisons; the native summary
also adds `repository_source_capture` as an explicit check. These are additive
report fields, with older saved reports still readable.

## Hosted candidate policy

Hosted candidate CI captures source before preparation and after packaging,
verification, and the tracked-source check. The typed capture status and phase
are retained in the hosted event log. An unavailable or invalid capture fails
with its capture status and detail. If `GITHUB_SHA` is set, a mismatch is
reported separately as `CHECKOUT_COMMIT_MISMATCH`; an unset variable remains a
local-run mode and is recorded as a skipped dispatch check. Successful
preparation requires equal before/after captures (`STABLE`), while a captured
source change is reported as `CHANGED`. The operation and source policy belong
to `ci_hosted_candidate.py`; `ci_hosted.candidate_lane` remains a direct public
re-export. The route does not change release-preparation policy.

## Remaining consumers and order

No production service still calls the legacy `source_state()` adapter. Its
test fixtures now use `tests.support.captured_source_state()`, which requires
the typed `CAPTURED` result. The only remaining call is the explicit
compatibility regression in `tests/test_source_state_capture.py`, which proves
that the adapter preserves its historical empty-state behavior on failure.

The function remains importable as `kicad_tooling.hwrepo.evidence.source_state`,
but neither the top-level package nor `hwrepo` re-exports it, and the supported
surface inventory does not list it. That establishes no declared package-level
export, but cannot prove that external consumers do not import the module path.
Keep the adapter until the project's Python compatibility policy explicitly
addresses direct module imports; production operations and test helpers use
`capture_source_state()` with consumer-owned failure policy.

`measured_comparison_evidence._source_state()` is a separate project-file
freshness check with `CURRENT`, `CHANGED`, `MISSING`, and `UNAVAILABLE` results;
it does not call the repository `SourceState` capture and is not included in
this migration.

Do not remove the compatibility adapter until direct module-import stability
has an explicit project policy. Keep source capture distinct from project-source
inventory comparisons and retain each capability's policy at the consuming
boundary. No modules were split to meet a line-count target.

## Regression boundary

`tests/test_source_state_capture.py` covers captured-but-dirty, invalid,
unavailable, the compatibility result, release/MCP/electrical consumers, and
repository-static before/after comparisons. Release readiness uses the same
typed result. `tests/test_native_project_validation_source_identity.py` covers
the local-uncommitted sentinel, initial capture failure, and the stable-source
PASS requirement; `tests/test_release_evidence.py` covers unavailable retained
native-evidence rechecks. `tests/test_ci_hosted_candidate_source.py` covers
dispatch mismatch, initial and final capture failures, source change, and the
stable hosted candidate path. Other test expectations use
`tests.support.captured_source_state()`; an architecture regression reserves
the legacy adapter for its explicit compatibility test.
