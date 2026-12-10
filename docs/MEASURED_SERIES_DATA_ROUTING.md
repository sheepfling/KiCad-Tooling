# Measured-series import data route

## Route and ownership

CLI `measured-series` and MCP `import_measured_time_series` call the shared
`hwrepo.measured_series.import_measured_series` operation. The operation
selects a project-owned CSV under the chosen checkout, captures its exact
bytes and SHA-256, and parses those bytes into typed channel and report
records. The report retains the source identity, selected columns and units,
sample count, output path, status, errors, and hashes of every retained
artifact. Decimal sample values remain full precision in `data.csv`; floating
point plot coordinates are presentation output only.

Canonical project-source selection in `hwrepo/project_source_access.py`
returns the named `ProjectOwnedSourcePath` record. The importer uses its
`absolute_path` for filesystem reads and its portable `repository_path` for
the report identity; callers do not unpack a positional path pair.

The import owns `MeasuredSeriesFreshnessEvidence`. Before publication it
checks the project and source identity, verifies the staged `source.csv`
matches the captured bytes, reloads the serialized report, checks report
identity and artifact paths, hashes each staged artifact, and re-reads the live
source.

`MeasuredSeriesReport.artifacts_sha256` is the shared
`SerializedPathDigestInventory`: construction copies and freezes the supplied
path-to-digest map, while JSON keeps the existing object keyed by portable
artifact paths. The report's digest index covers `source.csv` and whichever
normalized data or plot files were successfully retained. This inventory is
distinct from the source's capture digest and freshness decision.

## Publication and failure states

All receipt files are written to the shared publisher's private staging
directory. The report records the eventual final receipt path, while the
publisher verifies the complete staged receipt before atomically making it
visible. A failure after a complete, explicit report has been written leaves
no partial final receipt.

Malformed CSV, plot errors, and source changes or unavailability observed by
the import are recorded in a complete `FAIL` report and can be published with
the exact captured `source.csv`. If the source changes after that check, or
staged report/artifact identity no longer verifies, publication aborts and
removes both the private stage and reserved output. This distinguishes an
observed import failure from a late freshness failure.

The report schema, artifact names and hashes, final output path, and shared
CLI/MCP service remain unchanged. The import does not authenticate physical
origin, identify instruments, or grant electrical or release approval. See
the [user guide](MEASURED_SERIES.md) for the command and report fields.
