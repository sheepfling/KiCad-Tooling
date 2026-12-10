# Report receipt data routing

Report-consuming capabilities need to select a generated report path and then
admit the exact bytes parsed as a typed report. Those are separate operations:
safe path selection may return a missing receipt so the caller can preserve its
own `MISSING` or unavailable state; it does not imply that a report was read.

## Route

| Stage              | Owner                                                                                                      | Contract                                                                                                                                                                                            |
| ------------------ | ---------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Path selection     | `report_receipt_access.selected_report_receipt_path`                                                       | Resolves an in-checkout path through `artifact_path`, restricts it to configured build scopes, and appends the requested filename for a selected directory. Safe missing paths remain observable.   |
| Byte admission     | `report_receipt_access.read_report_receipt`                                                                | Reads one stable regular file, parses the exact captured bytes as the requested model, and returns `LoadedReportReceipt(path, report, sha256)`.                                                     |
| Directory identity | `report_receipt_access.bind_report_receipt_directory`                                                      | Resolves the saved absolute or repository-relative directory under artifact policy and returns `ReportReceiptDirectoryBinding` with `MATCHED`, `DIFFERENT`, or `INVALID` plus both path identities. |
| Capability use     | History, overview, measurement, import, board, assembly, cross-probe, variant, and product-review services | Each consumer applies its own project, source, schema, and policy checks to the typed receipt. Path selection does not make those decisions.                                                        |
| Compatibility      | `review_overview_evidence.selected_receipt`, `read_receipt`, and `recorded_directory`                      | Existing Python callers retain the old path-function name, positional `(report, sha256)` reader, and boolean directory check; internal consumers import the canonical receipt owner directly.       |

`selected_report_receipt_path` rejects paths outside the checkout and paths
that are not under an allowed generated build tree. A selected directory gets
the caller's expected filename. If the selected receipt file is absent, the
returned path still identifies the requested artifact so its capability can
report absence without treating it as a read failure.

`bind_report_receipt_directory` separates an accepted path that names another
build directory from a path that fails artifact policy. `MATCHED` means the
saved value resolves to the selected receipt parent, `DIFFERENT` means it
resolves safely but names another directory, and `INVALID` means the path is
not accepted under this checkout's artifact scope. Consumers that need only a
boolean use the result's `matches` property; the compatibility helper keeps its
former `bool` return for external Python callers.

## Consumers and verification

Fourteen internal modules use the shared selector across verification history,
review overview, measured-series review, import review, board comparison,
assembly review, cross-probe, variant review, and product revision BOM. The
architecture regression requires those services to import
`selected_report_receipt_path` from its owner and preserves the old
`review_overview_evidence.selected_receipt` alias only for compatibility.
Thirteen of those consumers also bind saved directory identity through the
typed owner; only `review_overview_evidence.recorded_directory` remains as a
boolean compatibility adapter.

`test_report_receipt_access.py` checks safe missing-path behavior, rejects
source or external paths, and distinguishes matched, different, and invalid
directory identities. `test_report_receipt_access_architecture.py` checks
owner identity, typed states, compatibility, and direct consumer imports. The
source/test gate maps both suites to `report_receipt_access.py`.
