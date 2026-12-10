# Verification manifest data routing

## User decisions

The review overview answers whether a saved verification receipt can be
inspected as current, stale, unavailable, or unknown evidence. Verification
history answers whether the manifest that was captured by an earlier overview
still binds the same report, source inventory, and retained outputs. Both read
the same manifest bytes, but absence has different meaning at the two decision
boundaries: no manifest at overview time is unknown; a manifest recorded by an
overview and later missing is stale.

## Capture route

| Stage              | Owner and contract                                                                                                                                                                                                                    | Boundary                                                                                                                                                     |
| ------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Selected report    | `report_receipt_access` selects a generated report and binds it to stable parsed bytes.                                                                                                                                               | The report SHA-256 is the manifest's expected report identity.                                                                                               |
| Manifest admission | `verification_receipts.inspect_verification_output_manifest` returns `VerificationOutputManifestRead` with `VerificationOutputManifestReadState`. A loaded result carries path, parsed v1/v2 model, exact bytes, and digest together. | The owner classifies missing, invalid, and unavailable reads. It does not decide whether a result is stale for a particular workflow.                        |
| Overview policy    | `review_overview_verification.inspect_verification` applies the current-review meaning.                                                                                                                                               | Missing is `UNKNOWN`; malformed, unsafe, or report-mismatched is `STALE`; read failure is `UNAVAILABLE`.                                                     |
| History policy     | `verification_history_verification.recheck_verification` compares a previously recorded overview against current files.                                                                                                               | Missing or invalid captured evidence is `STALE`; read failure is `UNAVAILABLE`; a loaded manifest proceeds through digest, source, and artifact comparisons. |

The typed read uses a named status and validates the payload for that state:

| State         | Meaning                                                                                                    |
| ------------- | ---------------------------------------------------------------------------------------------------------- |
| `LOADED`      | `capture` is present; stable regular-file bytes parsed as schema 1 or 2 and bound to the report.           |
| `MISSING`     | No file was present at the selected path; there is no capture or diagnostic detail.                        |
| `INVALID`     | A present path is unsafe, malformed, oversized, or bound to another report; detail is present.             |
| `UNAVAILABLE` | The path or bytes could not be read reliably; detail is present. A read failure is not evidence of change. |

Freshness and integrity remain separate from the report's original `PASS` or
`FAIL` outcome. The existing overview and history JSON shapes already admit
`UNKNOWN`, `STALE`, and `UNAVAILABLE`; this route changes no serialized schema
or CLI/MCP surface. The older nullable capture function remains as a
compatibility adapter: it returns `None` for missing, raises `ValueError` for
invalid input, and raises `OSError` for unavailable input. Internal consumers
use the typed status result and keep the policy mapping at their own boundary.

## Dependency-ranked evidence handoffs

The next route was selected by decision impact, consumer count, how absence
and staleness are represented, and whether the boundary can be repaired
without broad report migration.

| Rank | Shared handoff                   | Consumers and decision                                                                                                                                                           | Current state gap                                                                                                                                                                                                                                     | Disposition                                                                                                                                                                                                                                 |
| ---- | -------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1    | Verification output manifest     | Two capability consumers: review overview and verification history. Determines whether saved verification outputs can support current review or historical comparison.           | The old nullable result plus exceptions collapsed unreadable evidence into `STALE`; history also has a distinct meaning for a manifest missing after capture.                                                                                         | Implemented here with a typed status result and separate consumer policy.                                                                                                                                                                   |
| 2    | Repository `SourceState` capture | Release, export/MCP, electrical, native validation/evidence, readiness, repository static, and hosted candidate decisions depend on repository identity.                         | Production consumers use `SourceStateCaptureResult` and consumer-owned policy; no production service calls the failure-collapsing `source_state()` adapter. Its only remaining call is the explicit compatibility regression.                         | The migration is implemented. Test helpers require typed `CAPTURED` results; retain the direct module import path until Python compatibility policy addresses it. See [source-state capture routing](SOURCE_STATE_CAPTURE_DATA_ROUTING.md). |
| 3    | Command evidence inventory       | Forty-six production modules reference `CommandEvidence` or `CommandEvidenceInventory`. Each capability uses command receipts to support its own completion or release decision. | The base command record is typed; requested, not-requested, and incomplete meanings are owned by capability-specific receipt validators. `project_tests._run_suite` had collapsed timeout into startup-failure code 127 and discarded partial output. | Fixed in the project-test owner: timeout is code 124 with decoded partial streams; `OSError` remains code 127. `tests/test_islands.py` now maps to this owner. No global status fields were added.                                          |

Command-result capture is now shared without centralizing capability policy.
See [command evidence data routing](COMMAND_EVIDENCE_DATA_ROUTING.md) for the
timeout normalization contract and native export, release container, test,
verification, Contract Coach, and 3D runner consumers.

## Validation boundary

Focused regressions cover all four manifest read outcomes, compatibility
behavior, and the overview/history interpretation of `UNAVAILABLE`. History
still treats disappearance after capture as `STALE`. The report adapters keep
their own policy while sharing exact-byte admission.
