# Measured comparison data routing

The CLI `measured-comparison` command and MCP `compare_measured_runs` operation
use `compare_measured_series` in `hwrepo/measured_comparison.py`. The coordinator
owns time alignment and report assembly. `measured_comparison_evidence.py` owns
saved-run admission, current-versus-historical source state, optional voltage
acceptance, and freshness verification. The report model remains in
`measured_comparison_models.py`; interpolation and HTML rendering stay in their
existing owners.

## Captured inputs

The route admits two distinct successful measured-series receipts for one
project and channel. It verifies each saved report and its artifacts, reads the
retained original CSV bytes, parses the selected channel with exact decimal
values, and requires the units to match. The selected project-owned source is
classified as `CURRENT`, `CHANGED`, `MISSING`, or `UNAVAILABLE` in the shared
`MeasuredSourceFreshnessRecord`; it binds the state, reason, project path,
expected digest, and observed digest when bytes are readable. New schema-v2
comparison receipts retain that record in both run identities and acceptance
reviews, while schema-v1 receipts remain readable without inferred detail. A source that
was already stale when selected remains visible as historical evidence; a
change to a captured receipt or source during comparison prevents publication.
The canonical path owner returns `ProjectOwnedSourcePath`; this reviewer uses
its named `absolute_path` when checking the current CSV rather than unpacking a
tuple whose path roles are positional.

Optional voltage acceptance requires both run-specific capture records and one
shared project-owned requirement. Each capture must bind to its selected
receipt and channel. When selected, the route retains exact capture bytes and
the requirement bytes when available. `VoltageInputs` carries each required
capture as `ProjectModelCapture` and the shared optional requirement as
`OptionalProjectModelRead`, including path, bytes, digest, parsed model, and
requirement state. The coordinator publishes those retained bytes; it does not
reopen the source path to make a second copy. The optional linear difference layer
requires an explicit maximum sample gap and remains descriptive; it does not
change exact-sample voltage evaluation.

`MeasuredAcceptanceComparison` keeps requirement availability explicit:
`CURRENT` carries both the parsed requirement and its digest, `MISSING` carries
neither, and `INVALID` retains the source digest without a parsed model. An
unavailable requirement leaves scope and condition comparisons `UNASSESSED`;
run-level `PASS` or `FAIL` requires a current authored limit. The aggregate
`PASS`, `FAIL`, or `REVIEW` must agree with the two saved-run results. Each
acceptance review is bound back to its comparison side by project, channel,
source path and digest, sample count, and source-freshness record. Schema-v2
artifact digests must match both retained capture files and the requirement
file when present. Schema-v1 receipts remain readable without inferred
freshness detail. Linear interpolation remains a separate display layer and
cannot change the exact-sample acceptance result.

## Publication and freshness

The comparison reserves the established `build/measured-comparison/` output
path and writes into a private sibling staging directory. The route retains the
baseline and candidate source CSVs, optional aligned-difference CSV, captured
capture and requirement bytes, offline HTML, and typed `comparison.json`.
Before atomic publication, the freshness owner reloads both receipts and any
voltage inputs, reconstructs the expected report and rendered artifacts from
the captured evidence, and compares each staged artifact byte-for-byte. A late
input change, report mismatch, missing artifact, or staged-file mutation removes
the stage and reserved final directory.

## Artifact-map contract

`MeasuredComparisonReport.artifacts_sha256` uses the shared
`SerializedPathDigestInventory`. The model copies the caller's mapping and
exposes a read-only view; JSON remains an object keyed by the same relative
artifact paths. Source freshness remains attached to each run identity and is
not collapsed into the receipt artifact map.

The builder and freshness verifier both populate the map through
`model_copy(update=...)`, which skips model validators. Each explicitly freezes
the replacement map before it is returned or compared with the staged receipt.
The inventory covers retained source CSVs, optional voltage and interpolation
files, and `index.html`; it does not hash `comparison.json` itself. The report
schema and artifact names remain unchanged.

The publication architecture regression checks defensive copying, read-only
access, JSON object shape, and round-trip compatibility. It also guards both
replacement-map freeze points so the in-memory expected report and serialized
receipt share the same ownership contract.

Artifact names, final path shape, exact-decimal calculations, and CLI/MCP
service contract are preserved. The receipt records comparison and
source identity; it does not authenticate physical measurement origin or grant
electrical, manufacturing, or release approval.
