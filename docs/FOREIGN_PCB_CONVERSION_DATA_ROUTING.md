# Foreign PCB conversion data routing

This route converts one external PCB file into a native KiCad board and a
separate dry-run import preview. It preserves which exact source bytes and
toolchain produced the preview. A passing report requires engineering review;
conversion does not approve a design or authorize a build.

## Data route

1. Validate the project and toolchain identifiers, then read the selected
   regular source file once with `read_regular_bytes`. Hash those captured
   bytes as the source identity.
2. Capture the selected `ToolchainRecord` and require the native runner to
   report its exact KiCad version.
3. Write the captured source bytes to `stage/foreign-source<suffix>` in the
   diagnostic receipt. Both local and container runners read this snapshot;
   containers mount the receipt directory rather than the original source
   directory.
4. After conversion, verify that KiCad left the snapshot bytes unchanged and
   remove the snapshot even if snapshot creation or command execution fails.
   Read and hash the converted board through the stable regular-file reader.
5. Parse the retained KiCad import report and create a dry-run project import
   preview. The preview records the digest of every file it would copy.
6. Before returning `PASS`, recheck the original source digest and current
   selected toolchain record, reread the converted board, and require the
   preview's copied board digest to equal the captured converted-board digest.
7. Only after these checks return the separate review command. No project is
   registered during conversion or preview.

## Ownership and failure behavior

`foreign_pcb_models.py` owns the public `ForeignPcbReport` contract.
`foreign_pcb.py` owns `ForeignPcbFreshnessEvidence` and coordinates capture,
conversion, preview, and closeout. `mcp_conversion.py` adapts MCP requests to
the same operation used by the CLI.

The diagnostic receipt retains command evidence, the converted board, native
report, and any completed import preview. A failed snapshot, source, toolchain,
board, or preview check returns `FAIL` with no follow-up import command. Partial
snapshot writes are removed. The source snapshot is ephemeral and is not
retained in the receipt. A failure after preview keeps that preview visible for
diagnosis.

## Saved-status contract

`ForeignPcbReport` now validates a `PASS` against the evidence retained in the
same report: captured source and board digests, the selected `ToolchainRecord`,
a selected runner, successful version and conversion commands, a native summary
without errors, and a passing dry-run import preview whose copied artifacts
include the captured board digest. The observed version must match the retained
toolchain record. A passing report also needs valid project/toolchain/format
identifiers and the separate review command, with no retained conversion
error. New reports use schema 2. Schema 1 receipts remain readable; their
successful reports retain the preexisting evidence fields but have no embedded
toolchain-record snapshot. `FAIL` remains able to retain partial evidence.

The report model can verify retained fields but cannot reread the original
source, board, or toolchain configuration. `foreign_pcb.py` performs those
freshness comparisons before it emits `PASS`; the report remains review-only
and never authorizes importing or building.

`ForeignPcbReport.commands` is a frozen `CommandEvidenceInventory`: model
validation detaches it from the conversion coordinator's dictionary and stores
it read-only. Serialization remains a JSON object keyed by command name; schema
2 adds the typed toolchain snapshot while preserving that command-evidence
shape. This prevents later edits from changing the captured native version or
conversion result while leaving the review-required, non-authorizing outcome.

For schema 2, the receipt retains the captured file identity, declared
toolchain record, observed version command, and byte agreement between the
converted board and dry-run copy list. Schema 1 receipts do not carry the full
toolchain record. Neither version proves the external file's engineering
correctness, confirms layer or net mapping, establishes electrical approval,
or certifies manufacturing readiness. A reviewer must inspect the board and
native import report before choosing whether to run the separate import
command.

## Regression evidence

`tests/test_foreign_pcb_model_ownership_architecture.py` verifies the typed,
read-only command index, JSON object shape, schema hash, compatibility
exports, schema-1 compatibility, schema-2 toolchain retention, and saved-status
evidence controls. `tests/test_foreign_pcb_freshness.py` covers the ephemeral
snapshot and rejects source drift after preview, a changed toolchain record,
or a preview that reports different board bytes. `tests/test_mcp_conversion.py`
and the CLI conversion tests cover the shared CLI/MCP operation and failure
receipts.
