# Connectivity view data route

The connectivity view renders one exact net from a saved electrical-analysis
receipt. It combines authored electrical intent with retained netlist
observation when that observation is available. Similar net labels are not
merged, and the view does not establish electrical or release approval.

## Route stages

### Selection

CLI `kicad-team connectivity-view` and MCP `export_connectivity_view` construct
the same immutable `ConnectivityViewRequest` with project root, saved receipt
path, exact net, and optional output directory. Both pass that request to
`connectivity_view.build_connectivity_view`. MCP also selects a fresh `view_id`
and applies its export permission.

### Evidence

`electrical_view_evidence.load_electrical_view_evidence` reads the saved
electrical report, requirements, optional observed-netlist report, retained
native netlist, and current declared project-source inventory. Each retained
artifact is checked against the saved report. Source status remains `CURRENT`,
`STALE`, `UNKNOWN`, or `UNAVAILABLE`; only a hash-matched retained observation
contributes observed pins.

### Authored meaning

`connectivity_view._authored` reads exact ground and power requirements for
the selected net. Only required authored states create roles. Pending and
not-applicable states remain unresolved and do not become authored ground or
power claims. An observed-only net has no authored role.

### Report and publication

`connectivity_view_models.ConnectivityViewReport` holds authored roles, pin
membership, a one-component neighborhood, source identities, statuses, and
issues. `source_hashes` identifies project inputs; `artifacts_sha256`
identifies generated files. These inventories have separate meanings. Bounds
cap selected pins, components, and neighborhood rows.

The request carries the selected receipt path. The service reads and hashes
that receipt, then carries its exact relative path and digest into the report.
The parity regression reloads both saved reports and checks that their source
identity matches the selected receipt bytes.

`source_bound_receipt_publication.staged_source_bound_receipt` writes
`index.html` and `connectivity-view.json` to a same-filesystem stage, then
verifies captured evidence before publishing. The report records the final
output path and the HTML digest. A change to the selected evidence or project
source rejects publication.

## Digest-map and wire contract

`source_hashes` and `artifacts_sha256` use the shared
`SerializedPathDigestInventory` type. The model copies both mappings and
exposes read-only views; their serialized form remains a JSON object keyed by
the same repository-relative paths. The report schema and receipt filenames do
not change.

The builder replaces `artifacts_sha256` with `model_copy(update=...)` after
rendering. Pydantic does not run model validators for that operation, so the
replacement is explicitly frozen with
`source_state_models.freeze_path_digest_inventory` before serialization.
This keeps the saved receipt and the in-memory report under the same ownership
contract.

## Verification

`tests/test_connectivity_view_models_architecture.py` covers defensive copies,
read-only access, and JSON object round-tripping. `tests/test_connectivity_view.py`
covers saved-view readback, unresolved authored states, and CLI/MCP parity. The
focused selection passed 8 tests; Ruff and project-aware Pyright passed, with
zero Pyright diagnostics. The Alphus source/test route remains provisional
until revision-matched CI observes the new relationships.
