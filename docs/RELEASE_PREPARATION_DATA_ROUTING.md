# Release preparation data routing

Release preparation turns one typed project selection into either a complete
candidate manifest or a source-bound failure receipt. It does not grant
approval or claim manufacturing readiness.

```mermaid
flowchart TD
    CLI[CLI release prepare] --> Request[ReleasePreparationRequest]
    MCP[MCP prepare_review_scope] --> Request
    Request --> Scope[Capture source, project scope, catalogs, policy, variants, and toolchain]
    Scope --> Pipeline[Portable checks, native checks, electrical review, exports, BOM, projections]
    Pipeline --> Fresh{Source and captured configuration still current?}
    Fresh -->|yes| Manifest[Write candidate manifest.json]
    Fresh -->|no or execution failure| Partial[Retain generated files without a candidate manifest]
    Partial --> Inventory[Hash regular files between two no-follow tree observations]
    Inventory --> Failure[Write ReleasePreparationFailureReceipt v3]
    Failure --> Error[CLI and MCP report the operation error and receipt path]
```

## Owners and contracts

| Route step                    | Owner                                                                                | Data contract                                                                                                                                                   |
| ----------------------------- | ------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| CLI and MCP input             | `kicad_tooling/release.py`, `kicad_tooling/hwrepo/mcp_release_workflow.py`           | Both construct `ReleasePreparationRequest`.                                                                                                                     |
| Selection and orchestration   | `kicad_tooling/hwrepo/releasing.py`                                                  | `SelectedReleaseScope` binds the request to the captured repository, selected projects/products, project configuration sources, board variants, and toolchains. |
| Repository and policy capture | `release.py`, `release_catalog_inputs.py`, `release_policy_inputs.py`                | Authored catalogs, release class, and source identities stay typed and repository-owned.                                                                        |
| Approval boundary             | `release_approval.py` and readiness services                                         | Preparation creates a candidate only. Named approval remains a separate review action.                                                                          |
| Candidate execution           | `releasing.py` and its portable, native, electrical, export, and population services | Each retained report is checked against the captured source and selected project configuration before it is referenced by the candidate.                        |
| Failure inventory and receipt | `kicad_tooling/hwrepo/release_preparation_failure.py`                                | `RetainedOutputInventory` carries hashed files plus explicit `complete` and `stable` states. `ReleasePreparationFailureReceipt` schema 3 carries both states.   |
| Shared file boundary          | `contracts.py`, `evidence.py`                                                        | Per-file hashes use stable regular-file reads; repository paths are checked before capture or serialization.                                                    |

`ReleaseRepositoryCapture` closes the project-record route before preparation:
the repository's complete project index must equal the records in its captured
registry, and the selected configuration selection must reuse the exact source
objects from the related-project selection. Both checks fail at construction,
before release checks or candidate preparation consume those project facts.

## Failure inventory semantics

The service writes `manifest.json` only after final repository, board-variant,
and project-configuration checks pass. If execution fails after the reserved
output directory exists, preparation writes `preparation-failure.json` and
returns an operation error. CLI and MCP use the same typed operation and point
to that receipt; neither returns a candidate manifest.

The v3 receipt records two independent properties:

- `retained_output_inventory_complete` is true only when the traversal found
  no unreadable, symlink, or special-file entries, every retained regular file
  was hashed, and the before/after observations agree.
- `retained_output_inventory_stable` is true when the no-follow tree names and
  filesystem identities match around the per-file stable reads. If it is false,
  `complete` must also be false.

The two observations provide a bounded consistency check, not an atomic
filesystem snapshot. The failure receipt itself is excluded from the inventory
because it is written after capture. A stable but incomplete inventory can
occur when an unchanged symlink or special file is present; it is never
reported as a complete list of retained regular files.

Schemas 1 and 2 remain readable. Schema 1 has no request scope; schema 2 adds
the request and resolved projects; schema 3 adds the inventory-stability field.
Historical receipts have no inferred stability value.

## Review boundary

`SourceState.clean` identifies the committed source used for the candidate; it
does not turn partial generated outputs into a release. A `CANDIDATE` manifest
is not an approval. Release-class policy, named approvals, readiness, and
package restore remain separate checks. Native KiCad evidence establishes only
the result of the declared native checks, not electrical approval or
manufacturing readiness.

The receipt inventory owns one responsibility because it has different
failure and consistency semantics from successful release artifact capture.
No module was split to satisfy a line-count threshold.
