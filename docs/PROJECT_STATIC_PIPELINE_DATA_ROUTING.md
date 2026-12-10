# Project static pipeline data routing

## User decision

The selected-project portable check reports whether the chosen projects passed
their governance, repository, product, generation, and project-test stages. A
`PASS` must describe one stable view of the checkout, including untracked source
inputs that those stages may read. Stable source does not mean a clean Git
worktree, and a focused shard is not full acceptance or release evidence.

## Capture route

| Stage                    | Owner                                                        | Evidence and meaning                                                                                                                                                                                                            |
| ------------------------ | ------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Project selection        | `ProjectConfigurationSelection`                              | One registry, toolchain catalog, selected manifest, and checks-contract capture is shared by the stages and rechecked after them.                                                                                               |
| Checkout input inventory | `repository.checkout_input_hashes`                           | Captures repository-relative path and SHA-256 pairs for all non-ephemeral checkout files, including untracked inputs. Symlinks and inventories over the existing 20,000-entry bound are rejected.                               |
| Compact identity         | `repository.checkout_input_inventory_sha256`                 | SHA-256 of compact ASCII JSON containing the sorted path/digest pairs; `file_count` accompanies the fingerprint.                                                                                                                |
| Before/after decision    | `CheckoutInputCaptureComparison` in `source_state_models.py` | `STABLE` means both complete inventories match; `CHANGED` retains the differing paths; `INVALID` and `UNAVAILABLE` retain the failed observation and its detail.                                                                |
| Report policy            | `ProjectStaticPipelineReport`                                | A source-bound report is `PASS` exactly when every child stage passes and `source_capture` is `STABLE`; otherwise it is `FAIL`. Older reports without the optional field remain readable but cannot establish source stability. |

`run_project_static_pipeline` captures the inventory before and after all
stages. It still runs the checks when an inventory observation fails so the
report can retain useful findings, but the aggregate status is `FAIL` unless
the captured inventories are stable and every child stage passes. The converse
is enforced too: a stable capture with passing stages cannot be reported as
`FAIL`. A typed stage result carries child reports until the comparison is
available, so the producer does not use a partially assembled public report as
an intermediate. The pipeline journal retains both observations.
`run_project_static_pipeline_capture` uses the same capture and comparison
while retaining the starting path/digest map for callers that need to verify
the report again later.

`INVALID` represents a source inventory that violates the capture contract,
such as a symlink or the entry limit. `UNAVAILABLE` represents an operating
system read failure. Neither state is reported as observed source change.
`CHANGED` reports the sorted set of paths whose membership or digest differs.

## Project-test command route

`project_tests.run_tests` reads the selected project registry and product
index, then discovers existing project/product `tests/` directories containing
`test_*.py`. Each discovered suite runs in its own `unittest` subprocess.
`CommandEvidence` records the exact argv, start time, return code, captured
stdout/stderr, and timeout or launch error through the shared
`command_evidence_models.py` owner.

`ProjectTestsReport.commands` is a frozen `CommandEvidenceInventory`. Model
validation detaches it from the producer's dictionary and makes the retained
index read-only; its serialized form remains a JSON object keyed by suite ID.
The typed `execution_state` is `EXECUTED` when commands were recorded and
`NOT_RUN` when none were discovered. Its validator requires the state to match
the retained command inventory. The stage reports `PASS` when every recorded
command returns zero; a report can therefore say `status=PASS` and
`execution_state=NOT_RUN` without implying that tests ran. This retains the
existing policy that projects do not need a minimum number of Python suites.
Older serialized reports without `execution_state` remain readable; the model
derives it from their command inventory. The CLI summary prints “no suites
ran” for this case, and JSON/MCP retain the typed state.

The outer portable report requires every stage to pass and the checkout
capture to be stable for `PASS`, and that same evidence requires `PASS` rather
than `FAIL`. An aggregate PASS with `execution_state=NOT_RUN` is permitted by
the current project-test policy and must not be presented as evidence that
tests executed. The optional `source_capture` remains for compatibility with
older saved reports; such an unbound report remains readable but does not prove
checkout stability. New pipeline results always retain the comparison.

`checked_project_tests` preserves discovery errors as a typed failing command
record. The report records command results, not proof that a project declares
tests or that tests outside the discovered directories ran. Whether selected
project scope should require one or more suites remains a policy question;
`execution_state=NOT_RUN` reports the absence without changing that policy.

## Product-stage map contracts

`product.check` returns `ProductPolicyReport` from the captured product
repository. Its `open_items` JSON object maps each product ID to the tuple of
product-level and mechanical-handoff review items. `status` reflects product
repository and policy issues; open review items can coexist with `PASS`, as
the training-product contract tests demonstrate. The report does not authorize
a build.

`ProductPolicyReport.open_items` and the authored
`Variant.board_variants` index now use product-owned typed mapping contracts.
Validation copies each input index and stores it read-only; serialization keeps
the existing object shape and `ProductPolicyReport` schema version `1`. The
variant board index retains its authored board-to-variant meaning. This closes
the nested container mutation route without changing product policy or
disposition rules. `quality-gates.toml` maps the service and model owners to
their product-policy and model-contract regressions.

## Direct `hardware check` boundary

`kicad_tooling.hardware check` calls `product.check` and serializes the
`ProductPolicyReport` directly. When that report passes, the CLI also checks
generated-view drift and may change the displayed status to `FAIL`. The report
retains its `PRODUCT_POLICY` lane and `build_authorized: false` contract.

This command is a read-only, ephemeral policy diagnostic. `product.check`
validates the captured product repository inputs it consumes, including its
source-current checks, but the CLI does not capture a before-and-after
inventory of the whole checkout or retain a receipt. Do not read its `PASS` as
a stable repository-wide or project-static result. For that decision use the
selected-project portable pipeline, whose report requires a stable full
checkout comparison.

Keep the direct report scoped to policy and generated-view drift; adding a
whole-checkout identity to `ProductPolicyReport` would mix operation-level
input freshness with the stronger pipeline stability claim. Revisit this
boundary if the command starts retaining evidence or authorizing downstream
work.

## Consumers and boundaries

CLI `ci.static_pipeline` and MCP `check_scope` both call the same portable
pipeline service. The selected-project response now carries the same typed
source comparison on both surfaces. The human CLI summary shows changed paths
or the capture failure detail; JSON retains the complete comparison.
Release preparation, diagnosis, and project verification continue to use
`run_project_static_pipeline_capture` when they need the retained starting
inventory after the report is assembled. The
repository-wide static lane keeps its separate Git `SourceStateCapture` policy;
the two inventory contracts are not interchangeable.

The report field is additive. No project test is turned into a required test
suite by this change, and a stable dirty checkout remains eligible under each
stage's existing policy. The source comparison establishes that this operation
observed stable checkout inputs; it does not establish electrical approval,
manufacturing readiness, or full acceptance.

## Regression boundary

`tests/test_project_static_pipeline_model_architecture.py` checks status
replay from all child stages and a stable capture, while preserving legacy
unbound report readability. `tests/test_project_static_pipeline_source_routing.py`
checks shared project configuration routing, stable and changed inventories,
unavailable final capture, and the no-pass-with-nonstable invariant. The
scope-check parity test continues to compare CLI and MCP responses.
`quality-gates.toml` maps the inventory, capture, report, product-policy, and
product-model owners to their focused suites. The product tests preserve
open-item status semantics and verify defensive read-only copies for both JSON
object indexes.
