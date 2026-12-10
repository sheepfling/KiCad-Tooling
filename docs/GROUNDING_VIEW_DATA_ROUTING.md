# Grounding View data route

The Grounding View compares one exact authored ground domain with an explicitly
selected saved electrical-analysis receipt. It preserves source freshness
separately from retained netlist observation and does not assert physical
continuity or approval.

## Route stages

### Selection

CLI grounding-view and MCP export_grounding_view select the project root,
saved receipt, exact net name, and optional output path. Both surfaces call
`grounding_view.build_grounding_view`; MCP also applies export permission and
selects a fresh view_id.

### Evidence

`electrical_view_evidence.load_electrical_view_evidence` loads the saved analysis
report and exact requirements bytes, then verifies the requirements digest
against the report. Optional observed-netlist evidence and native netlist bytes
are admitted only when the report inventories and captured digests agree.
Recorded project sources are compared with the selected checkout. The route
retains source_status as CURRENT, STALE, UNKNOWN, or UNAVAILABLE separately
from observation_status, which is RETAINED or UNREVIEWED.

`ElectricalViewEvidence.verify` rechecks the selected report, requirements,
optional observations, native netlist, and current source inventory during
staged publication. A mismatch rejects publication instead of relabeling old
evidence as current.

### Authored meaning

Only a required authored grounding contract is eligible for a view. The caller
must select one exact, unique authored net. Pin membership comes from the
canonical netlist-membership owner. Missing observations produce UNREVIEWED
pins; ambiguous, disconnected, missing, different, and undeclared pins remain
separate states. Similar net names are not merged.

### Report and publication

`GroundingViewReport` owns the output contract. It retains the selected analysis
receipt path and digest, requirements digest, optional observation digest,
source and observation states, the exact pin rows, output directory, and
generated-artifact digests. `source_bound_receipt_publication` stages the HTML
and JSON receipt, then invokes evidence verification before publishing.

### Digest-map and wire contract

The report artifact map uses `SerializedPathDigestInventory`. Model
construction makes a defensive copy and exposes a read-only mapping. The
serialized report retains the existing path-keyed JSON object and schema.
After rendering, the service replaces the field with `model_copy(update=...)`;
because Pydantic does not run validators for model_copy, the service freezes
that replacement explicitly before writing `grounding-view.json`.

The artifact digest identifies the generated page. It remains separate from
the selected analysis-report digest, requirements digest, observed-netlist
digest, and source freshness state.

## Verification

`tests/test_grounding_view_models_architecture.py` guards field typing,
defensive copying, read-only access, and JSON round trips.
`tests/test_grounding_view.py` covers retained and absent evidence, stale-source
behavior, changes during rendering, and the shared CLI/MCP operation.

The focused Grounding View behavior and model-boundary selection passed eight
tests. Ruff check/format, project-aware Pyright (zero diagnostics), and Rumdl
for this route and the user guide passed. The Alphus source/test relationship
remains provisional until revision-matched CI observes the mapped owners.
