# Command evidence data routing

## User decision

Command receipts support decisions about whether a requested tool operation
completed, failed in the tool, timed out, or could not start. The command record
is evidence for its owning capability; it does not decide whether a skipped or
failed operation blocks that capability's report.

## Capture route

| Stage                 | Owner                                                                                                                                                 | Contract                                                                                                                                                           |
| --------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Process result        | The capability runner (`native_command`, `project_verification_native`, `contract_coach`, `three_d`, `project_tests`, or release container execution) | Preserve the actual subprocess return code and complete streams when the process exits.                                                                            |
| Timeout normalization | `command_evidence_models.command_evidence_for_timeout`                                                                                                | Record conventional timeout code 124, decode captured byte streams as UTF-8 with replacement, retain text streams as-is, and keep the caller's diagnostic wording. |
| Startup failure       | The capability runner                                                                                                                                 | Preserve the existing code 127 and startup detail for `OSError`; do not turn it into a timeout.                                                                    |
| Capability policy     | The operation that requested the process                                                                                                              | Decide whether the command was required, whether an absent receipt is allowed, and how an unsuccessful result affects its report.                                  |
| Retained receipt      | The capability's report or receipt owner                                                                                                              | Keep the command record beside the operation's selected source and artifacts; verify receipt completeness and freshness under that capability's existing contract. |

The helper owns only the repeated timeout representation. It does not launch
processes, infer whether an operation was requested, define pass/fail policy,
or change the `CommandEvidence` JSON shape. The 124 and 127 conventions remain
integer return codes for wire compatibility; the timeout's diagnostic field
and captured streams retain the additional explanation.

## Consumer policy boundary

Native exports persist a command receipt even on timeout. Project verification
and Contract Coach retain the timed-out command in their verification evidence.
Three-dimensional export and project test execution keep their existing
operation-specific report handling. Release container execution writes its
failed command receipt before returning the existing release failure. These
operations continue to own whether a missing, not-requested, failed, or timed
out command blocks their result.

No CLI/MCP operation, saved report schema, or release policy changed. Focused
regressions cover shared stream decoding, native export receipt persistence,
release container failure receipts, and timeout behavior across the existing
timeout-aware runners. The project test map connects each touched producer to
the focused command-evidence suite.
