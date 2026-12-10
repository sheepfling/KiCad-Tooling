# PCB Return Path View data route

This route renders one authored PCB return domain against retained, source-bound
native copper evidence. It distinguishes authored project-source freshness,
native snapshot freshness, evaluated connectivity, and generated-page integrity.

## Route stages

### Selection

CLI `pcb-return-path-view` and MCP `export_pcb_return_path_view` select one saved
electrical analysis receipt and an exact authored return-domain ID. Both
surfaces call `pcb_return_path_view.build_pcb_return_path_view`; MCP also applies
export permission and selects a fresh `view_id`.

The service accepts only required authored PCB return-path requirements and
caps the selected domain at `200` endpoints. It does not discover return domains
from observed copper.

### Evidence

`electrical_view_evidence.load_electrical_view_evidence` admits the saved
analysis report, requirements, and declared project-source inventory.
`pcb_connectivity_evidence.load_pcb_connectivity_evidence` admits the snapshot,
native probe, command receipt, and board only when the selected electrical
receipt binds their digests and command identity.

`source_status` describes the recorded project sources against the selected
checkout. `native_status` is `PcbConnectivityEvidenceStatus`: CURRENT, STALE,
UNKNOWN, UNAVAILABLE, or UNREVIEWED. Native freshness includes the selected
board, retained probe, KiCad version, pinned image, native command, refill
state, and electrical source status.

### Evaluation and status meaning

`pcb_return_path_checks` evaluates the authored domain against the retained
snapshot. `connectivity_status` retains that predicate result as PASS, FAIL, or
UNREVIEWED. The report's overall status follows the native evidence policy:
when native evidence is CURRENT it carries the connectivity result; when
native evidence is STALE, UNKNOWN, or UNAVAILABLE that state is surfaced;
without a retained snapshot the result stays UNREVIEWED.

Endpoint and bond states retain their own membership and authored-check
outcomes. None of these statuses establish manufactured continuity, current
capacity, thermal performance, or engineering approval.

### Report and staged publication

`PcbReturnPathViewReport` keeps `source_report_sha256`,
`requirements_sha256`, `snapshot_sha256`, `native_command_sha256`, `board_sha256`, and
`probe_sha256` as distinct identities. The shared
`source_bound_receipt_publication` stages `pcb-return-path-view.json` and `index.html`,
then rechecks ElectricalViewEvidence before atomic publication. The service
also rechecks the retained snapshot, probe, and native command after writing
the staged report.

### Digest-map and JSON contract

`artifacts_sha256` uses `SerializedPathDigestInventory`. Model construction copies
and freezes the supplied mapping; the serialized receipt remains a
path-keyed JSON object with the existing schema. After rendering, the service
replaces the map through `model_copy(update=...)`; because Pydantic skips model
validators on that operation, the replacement is explicitly frozen before
serialization.

The generated `index.html` digest remains separate from the retained source and
native evidence digests.

## Verification

`tests/test_pcb_return_path_view_models_architecture.py` guards field typing,
defensive copying, read-only access, and JSON round trips.
`tests/test_pcb_return_path_view.py` exercises native status, connectivity status,
stale sources, authored pending/not-applicable states, copper evidence, and
CLI/MCP parity. `tests/test_pcb_connectivity_status_ownership.py` verifies that
the report uses the shared native-status owner. These focused selections passed
9 tests; Ruff passed, project-aware Pyright reported zero diagnostics, and
Rumdl passed on this route and the user guide. Full CI and exact native KiCad
were not run.
