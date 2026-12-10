# Native project-check summary identity route

This route binds each aggregate native-check result to the exact per-project
`summary.json` bytes it names. The receipt supports downstream verification and
playtest review without recapturing or trusting a path alone.

## Producer

`run_native_project_check` writes the final per-project summary, including any
design-lint update, before assembling the aggregate `CheckAllSummary`. Each
schema-v2 `ProjectCheckSummary` records the relative summary path and its
SHA-256 digest. The producer uses the shared stable file digest service.

The digest identifies the artifact bytes. Source ownership remains in the
summary's source inventory and its individual source hashes.

## Consumer

`assess_native_verification` admits only a safe project-relative summary path
under the selected run's native output directory. Resolved paths must remain
inside that directory. It reads the original path once through
`read_regular_bytes`, which rejects a final-component symlink, validates that
captured byte sequence as a typed native summary, and computes the digest from
those same bytes. A digest mismatch with
the native command receipt makes the assessment `INVALID`. The resulting
assessment carries the captured digest into the playtest stage record.

This is an artifact freshness boundary; it does not imply electrical approval,
build authorization, or manufacturing readiness.

## Compatibility and surfaces

`CheckAllSummary` continues to parse schema-v1 reports without summary
digests. Schema-v2 reports require a digest for every project. Native
playtest acceptance requires schema v2 because schema v1 cannot prove that
the summary consumed by the verifier is the artifact emitted by the command.

CLI and MCP both call the same native-check service. The parity regression
checks each returned digest against that surface's own summary file, then
compares the remaining typed report fields. Artifact identity is verified per
run rather than compared across separate output files.

## Regression and limits

The route is covered by
`tests/test_native_project_check_summary_identity.py`,
`tests/test_native_summary_model_architecture.py`,
`tests/test_playtest_verification.py`, and the native-scope case in
`tests/test_mcp_parity_projects.py`. Those tests validate the receipt contract,
schema-v1 compatibility, byte-mutation rejection, and CLI/MCP parity.

The native-scope parity case uses a fake `kicad-cli` version and does not run
native KiCad. No hardware or electrical approval follows from these tests.
