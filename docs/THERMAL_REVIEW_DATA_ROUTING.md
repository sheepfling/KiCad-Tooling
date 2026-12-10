# Thermal review data route

## Operation and captured inputs

The CLI and MCP export operation both call
`hwrepo.thermal_review.build_thermal_review`. It loads a selected measured-series
receipt, project-owned capture record, and optional project-authored temperature
requirement. `ThermalInputs` retains the admitted receipt and channel evidence,
capture bytes and identity, optional requirement state and identity, parsed
samples, and issues. Missing, invalid, or unselected requirements remain
distinct. Required capture records use `ProjectModelCapture`; optional
requirements use `OptionalProjectModelRead`, keeping their path, exact captured
bytes, digest, state, parsed model, and issues in one checked value. Their
constructors verify that the digest matches the retained bytes. A source that was already stale
when selected remains a `STALE` review instead of being presented as current. The shared measured
source owner records `CURRENT`, `CHANGED`, `MISSING`, or `UNAVAILABLE` with its path, expected
digest, reason, and observed digest when readable.

## Publication and freshness

`ThermalReviewFreshnessEvidence` owns the selected request, the captured
inputs, and its `StagedReceiptDirectory`. The builder copies eligible retained
measurement artifacts and writes the exact capture/requirement bytes from
those captured records to the private stage, then writes `index.html` and
`thermal-review.json` with the eventual final receipt path in the report.

Before publication, the evidence owner reloads the measured receipt and
project-owned records and compares them with the captured values. It checks the
retained artifact digests, exact rendered page and serialized report bytes, and
the complete staged file inventory. A late input change, altered staged file,
or incomplete receipt removes both the stage and the reserved final path. A
pre-existing stale or unavailable measurement remains reportable according to
the captured status and retained artifact state. `ThermalReviewReport` owns a
frozen `SerializedPathDigestInventory`; construction copies caller maps, and
both publication and freshness-verification replacements freeze their maps
explicitly. The path-keyed JSON object remains unchanged.

New reports use schema version 2 and validate the existing `source_current` field against the typed
freshness record; schema version 1 receipts remain readable without reconstructed details. Artifact
names, output paths, and the shared CLI/MCP operation are unchanged. The review compares measured
temperature samples with explicit authored limits; it does not establish instrument calibration,
physical origin, component junction temperature, or approval. See the
[thermal review user guide](THERMAL_REVIEW.md).
