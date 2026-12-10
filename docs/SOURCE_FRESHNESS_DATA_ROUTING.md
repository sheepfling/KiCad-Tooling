# Source freshness data routing

## Decision and captured inputs

Review operations compare a receipt's recorded source evidence with a current
project source inventory. The route has two explicit comparison modes:

- `EXACT_INVENTORY` requires the recorded path-to-digest map to have the same
  membership and values as the selected current source inventory.
- `EXPECTED_PATHS` checks each recorded path and digest. If a path is outside
  the declared source inventory, the service safely resolves and hashes that
  repository path so catalog and other project inputs can still be checked.

The current map is captured by the caller's project configuration/source route.
The comparison service does not choose project roots, select policy, or capture
the overall project identity.

## Owners and result meanings

`source_state_models.py` owns `SourceHashComparisonMode` and the immutable
`SourceInventoryFreshnessResult`. `project_source_hashes.py` owns
`compare_source_inventory_freshness`, the shared comparison behavior.

Every comparison returns a typed state:

| State         | Meaning                                                                                       | Reason                                                   |
| ------------- | --------------------------------------------------------------------------------------------- | -------------------------------------------------------- |
| `CURRENT`     | The selected comparison policy passed for every expected path.                                | None                                                     |
| `STALE`       | The exact inventory differs in membership or digest, or a named source is changed or missing. | `EXACT_INVENTORY_DIFFERS` or `SOURCE_CHANGED_OR_MISSING` |
| `UNAVAILABLE` | A named source cannot be safely resolved or read.                                             | `SOURCE_UNAVAILABLE`                                     |

Overview receipts turn non-current messages into stale explanations. Cross-probe
and named-variant parts routes reject stale input before export. Supplier analysis
and supplier timeline retain the typed result through their analysis stage and
persist its status, reason, and path in the report. Their version 2 reports
also retain `parts_source_current` as a validated compatibility projection;
version 1 receipts remain readable without reconstructing a missing reason.
Each consumer keeps its own disposition; the comparison service only reports
evidence state.

An empty input inventory is not evidence that a required receipt field existed.
Receipt consumers decide whether a missing inventory is unknown before calling
the comparison service. A current source comparison does not approve a design,
parts choice, release, or manufacturing state.

## Compatibility and regression coverage

`review_overview_evidence.source_mismatch` remains as a compatibility adapter
for older callers and maps its former boolean to the explicit mode. Internal
consumers import `compare_source_inventory_freshness` from its shared owner.
The behavior and architecture regressions are
`tests/test_project_source_freshness.py` and
`tests/test_project_source_freshness_architecture.py`.
