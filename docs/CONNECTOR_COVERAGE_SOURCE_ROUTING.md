# Connector coverage source routing

This route binds project-authored connector reviews to the native and catalog
evidence used to evaluate them. `ProjectManifest` owns connector interface
reviews, the complete-inventory review basis, and selected interface IDs.
`ConnectorCoverageReport` owns the resulting pin-level coverage and its source
identities.

## Route

1. Project inspection captures the manifest's exact byte digest before loading
   its connector reviews and inventory basis.
2. `connector_coverage_from_project` passes that digest, the admitted native
   netlist digest, and—when needed—the interface-catalog path and digest to
   `connector_coverage.evaluate`.
3. The returned `ConnectorCoverageReport` carries those independent source
   identities beside its derived rows. A manifest digest identifies the
   authored reviews; the netlist digest identifies observed pins and nets; the
   catalog digest identifies interface pin definitions.
4. Candidate preparation consumes the same coverage record. Project
   inspection rechecks the manifest and catalog bytes before returning its
   final report.
5. `DesignLintReport` schema 12 requires nested connector coverage to retain
   the same project-manifest digest as the report envelope. A report cannot
   attach connector pin coverage produced from a different review manifest.

## Evidence semantics

| Identity                 | Owner                       | Use                                                                 |
| ------------------------ | --------------------------- | ------------------------------------------------------------------- |
| Project manifest digest  | Project inspection          | Binds connector reviews, interface IDs, and inventory-review basis. |
| Netlist digest           | Native contract coach       | Binds observed component inventory, pin assignments, and nets.      |
| Interface catalog digest | Connector coverage producer | Binds the selected interface pin and signal definitions.            |

These identities are independent. A matching netlist does not make old
project reviews current, and a matching project manifest does not make a
changed interface catalog current. A stale netlist continues to block
coverage through the existing resolver. A manifest/catalog edit during
inspection fails the final source-freshness check and returns a blocked report.

`COMPLETE`, `INCOMPLETE`, `UNDECLARED`, and `UNASSESSED` retain their existing
review meanings. `BLOCKED` still withholds source-derived rows. Manifest
identity records which authored review was used; it does not imply that a
connector was electrically approved.

## Compatibility

Schemas 1–11 remain readable. Schema 12 enforces equality between nested
connector coverage and the project-manifest digest when the report has a
project source identity. Lower-level direct evaluation without a project
manifest remains available and leaves that identity absent. Such an output
does not claim that its connector reviews match a current project manifest.

The public positional evaluator remains an adapter. Project inspection is the
owner of the source-bound route and supplies its captured manifest digest.

## Acceptance

- Project inspection puts the same manifest digest on the report and nested
  connector coverage.
- Schema 12 rejects missing or mismatched nested manifest identity when the
  report envelope is source-bound.
- Schema 11 accepts historical connector coverage without the new identity.
- Existing netlist and interface-catalog mismatch behavior remains intact.
- CLI/MCP reports retain the same connector coverage and source identity.
