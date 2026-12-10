# Native netlist identity routing

**Status: implemented and validated on the synthetic route.** The live and
saved native netlist consumers now share one captured XML byte sequence and
digest.

## Operation and evidence route

The native validation operation produces `netlist.xml` from the selected KiCad
project and toolchain. `native_project_validation.validate_project` captures
and parses the result once through
`native_netlist_evidence.capture_native_netlist_observation`. Its typed result
retains both the `NativeNetlistCapture` and parsed `NetlistContract`. Structural
and product identity checks consume those records, while optional electrical
checks consume the same parsed contract. The operation records the final
artifact digest in `ValidationSummary.artifacts_sha256` and fails the netlist
check if that digest does not match the captured bytes.

Saved native evidence follows the same typed capture-and-parse route in
`native_evidence`; it supplies the digest recorded by the saved summary before
the observation is returned. Structural and product identity checks retain
their policy owners, and electrical checks use the same parsed contract.
`native_netlist_evidence.read_bound_native_netlist` uses the same observation
service while continuing to own saved admission against the summary, command
receipt, project configuration, project-source hashes, and exact netlist
digest.

The route consumes two separate kinds of input that must remain distinct:

| Input                                                 | Owner and meaning                                                                                                                                                 |
| ----------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Project configuration and authored component identity | `ProjectConfigurationSources` and product policy; carries the selected project, catalog/toolchain identity, and expected `PART_ID`, Manufacturer, and MPN values. |
| Native netlist artifact                               | `netlist.xml` plus its command receipt and summary artifact digest; reports what the selected KiCad tool produced.                                                |
| Parsed netlist observations                           | `native_report_parsing` for the `NetlistContract`; `product_netlist_identity.py` indexes component fields needed for Manufacturer and MPN checks.                 |

## Routing decision

`NativeNetlistCapture` in `native_netlist_evidence_models` binds one
`netlist.xml` byte sequence to its resolved path and SHA-256.
`capture_native_netlist_observation` returns that capture and parses the exact
bytes into a `NetlistContract`; saved consumers can provide an expected digest.
`product_netlist_identity.py` owns the product-field index and comparison from
the same capture. It consumes the exact `ProjectConfigurationSelection` and
captured product/catalog records; it does not reopen project configuration.
Both live validation and saved verification compare the consumed digest with
the summary's artifact digest.

The live and saved operations intentionally retain their own evaluation order:
live validation checks structure, then electrical grounding, then product
identity; saved verification checks retained electrical requirements before
structural and product checks. Share capture and parsing, not a coordinator
that would reorder those project policies.

Keep project policy identity separate from native artifact identity. Preserve
the existing `NetlistIdentityReport` and `ValidationSummary` wire shapes unless
the regression evidence proves a new serialized field is required. Existing
path-based parsing and product APIs remain compatibility adapters while
internal operation routes adopt the captured input.

`product.py` continues to expose the existing `check_project_netlist` and
`check_project_netlist_capture` names for Python callers. Native validation and
saved-evidence verification import the comparison from its owning
`product_netlist_identity.py` module directly.

## State and regression contract

Missing, empty, unsupported, or changed netlist evidence must fail the native
check or remain unavailable; it cannot leave `identity_status=PASS` for an
artifact whose digest differs from the bytes that were checked. Preserve the
existing `NOT_APPLICABLE` product-identity result when the selected project
requires no product or component identity. This route does not grant
engineering, electrical, or manufacturing approval.

The synthetic mutation regression changes `netlist.xml` after product
identity consumes the capture and proves the final summary fails, clears
`identity_status`, and hashes the changed artifact. Existing valid,
source-bound, and `NOT_APPLICABLE` controls, report JSON, CLI/MCP behavior, and
saved artifact freshness checks remain covered. The focused selection passed
114 tests and 79 subtests; Ruff and production Pyright passed. Mocked native
orchestration does not claim exact KiCad validation. No module-size exception
or size-driven split was introduced.

## Current audit evidence

The original audit found a possible source-consistency window, not a confirmed
production defect. The added mutation regression now exercises that window
and demonstrates fail-closed behavior. The follow-up audit found the
operations have different policy order, so a shared capture-and-parse owner is
the stable boundary; evaluation remains with the structural, electrical, and
product owners. The follow-up replay-scope audit keeps grounding in native
verification because it is the electrical check recorded in the native
summary. Full authored electrical policy remains with retained electrical
replay, which release preparation and release verification require whenever
the selected project declares an electrical contract. The native verifier no
longer carries a second, partial list of those contract checks. See the dated
implementation record in
[`ARCHITECTURE_BACKLOG.md`](ARCHITECTURE_BACKLOG.md) and the next action in
[`ARCHITECTURE_EXECUTION_PLAN.md`](ARCHITECTURE_EXECUTION_PLAN.md).
