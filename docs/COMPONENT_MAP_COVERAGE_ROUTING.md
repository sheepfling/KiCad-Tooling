# Component-map coverage routing decision

This route covers I2C address, crystal-network, regulator-feedback,
signal-divider, RC-filter, and connector return-distribution maps. It fixes how
authored maps, optional precomputed coverage, and one native netlist enter
coverage resolution. Each comparison now carries both the native-netlist
digest and the digest of the exact typed map it evaluated. The serialized
`DesignLintReport` contract advances to schema 10; report schemas 1–9 remain
readable without a map digest.

## Route

1. `DesignLintPolicy` supplies authored maps. The public evaluator remains a
   compatibility adapter and packs its legacy coverage parameters into one
   `ComponentMapCoverageInputs` record.
2. Evaluation preparation binds that record to the policy, observed
   `NetlistContract`, and coach's netlist digest in a
   `ComponentMapCoverageRequest`. The resolver is the owner. A missing supplied
   report means “resolve from the configured project map”; with no configured
   map, the output is `NOT_REQUESTED`. It returns one `ComponentMapCoverage`
   record. Normal evaluation supplies source-bound netlist evidence before any
   scanner runs. When that evidence is unavailable, the early blocked-report
   path calls the same resolver with `observed=None` and no netlist digest; it
   creates `BLOCKED` reports for configured maps without invoking scanners.
3. Each scanner emits `map_sha256` from the same validated map object it
   evaluates. The canonical helper is owned by
   `design_lint_component_map_identity.py`; it covers all six map types.
4. A supplied positive report (`COMPLETE` or `INCOMPLETE`) is usable only when
   both its retained netlist digest and map digest match the current inputs.
   An active report without a currently configured map is orphaned and
   blocked. Return distribution also requires the same interface-catalog
   digest as the connector coverage used for resolution.
5. Stale, unbound, or orphaned positive coverage becomes `BLOCKED`. The
   resolver drops rows that could create candidates, retains the original
   map, netlist, and catalog identities, and explains the mismatch. Candidate
   scanning and report assembly receive those same normalized records.
6. Schema 10 report validation requires `map_sha256` on every active component
   coverage report. Schemas 1–9 remain accepted as historical records. The
   report validator independently enforces current netlist identity and
   reconciles complete finding lists with applicable coverage rows.

| Input                   | Owner                        | Meaning of absence or mismatch                                                                                                     |
| ----------------------- | ---------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| Authored map            | `DesignLintPolicy`           | No map and no supplied report yields `NOT_REQUESTED`; active coverage without a map is blocked.                                    |
| Map identity            | `component_map_sha256`       | Hashes the typed map evaluated by its scanner; missing or changed identity blocks old rows.                                        |
| Observed native netlist | `ContractCoachReport`        | Scanning requires a ready contract and digest; without them, configured maps are `BLOCKED` with their map digest and no scan runs. |
| Supplied coverage       | `ComponentMapCoverageInputs` | `None` asks the resolver to scan the configured map; stale positive reports are blocked.                                           |
| Connector coverage      | Connector coverage producer  | Must match the netlist; return distribution also needs the same interface catalog.                                                 |
| Resolved coverage       | `ComponentMapCoverage`       | Typed reports flow to theme candidates and the public schema-10 report.                                                            |

`COMPLETE` means the configured scope was compared; it does not mean every row
passed. An `OUT_OF_RANGE` comparison remains covered and must keep its review
finding. `INCOMPLETE` retains the rows from a current scan and identifies the
unresolved comparison. `BLOCKED` preserves the stale source identity while
withholding rows from candidate generation. `NOT_REQUESTED` means no map or
coverage was requested; it is not evidence of a successful scan.

## Connector peer comparison partitions

`partition_peer_assignments` receives observed pin-to-net assignments together
with the optional source-reviewed connector peer-group map. It returns named
`PeerAssignmentPartition` records containing the group ID, its scoped pin
assignments, and the review basis. Missing or incomplete group coverage yields
one unscoped record with the complete assignment map; it does not emit partial
reviewed groups. Returned assignment views are read-only. These partitions
scope comparisons and do not establish a required electrical relationship.

## Acceptance

The owner accepts one frozen request instead of a wide keyword list. Tests
cover absent maps, current map identities, changed and missing map identities,
removed maps, stale netlist coverage, stale interface-catalog coverage,
blocked row suppression, and report-level source and finding reconciliation.
The early missing-netlist report route also checks all six map families:
configured maps are `BLOCKED` with their authored map digests, absent maps stay
`NOT_REQUESTED`, and no native map scanner is called.
Unbound legacy connector reports remain usable only when evaluation has no
current netlist identity; a prepared evaluation with a current digest blocks
them before candidates. Schema 10 carries map identity; older report schemas
remain accepted through the explicit versioned compatibility path.
