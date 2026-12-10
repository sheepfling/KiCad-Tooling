# 3D export data route

## Purpose and boundary

The 3D export operation records source bytes, native command results, and
retained generated artifacts for one selected project. The receipt supports
review of those exports; it does not establish mechanical fit, engineering
acceptance, build authorization, or manufacturing approval.

## Route

1. `three_d.generate` resolves the selected project's board and configuration,
   captures the model inventory from stable board bytes, and captures the
   configured project source hashes. It verifies that the board digest in the
   inventory matches the captured source inventory.
2. For native exports, the operation records runner readiness, exact KiCad
   version evidence, each export command, and validated output artifacts.
   Command and artifact failures remain visible in the journal and report.
3. Before finalization, the operation rechecks project source hashes. The
   gallery finalizer selects and hashes the retained outputs and returns the
   final status, next actions, and artifact inventory together.
4. `ThreeDReport` is persisted as `visualization.json` and returned by the CLI
   and MCP operations backed by the same service. `source_sha256`, `commands`,
   and `artifacts_sha256` are copied and frozen when the report is validated.
   Their JSON representation remains three ordinary objects.

## Contract ownership

`three_d_models.ThreeDReport` owns the receipt contract. Its source and
artifact indexes use the shared serialized path/digest inventory, and its
command index uses the shared `CommandEvidenceInventory`. Defensive copies
prevent later mutation from changing the evidence represented by a report
whose status was already calculated. The schema remains version `1`; the
report remains non-authorizing.

The model inventory's `READY`, `REVIEW`, or `FAIL` status remains separate from
native export status. A successful export can still require model review, and
the 3D views remain visual evidence rather than fit or manufacturing evidence.
