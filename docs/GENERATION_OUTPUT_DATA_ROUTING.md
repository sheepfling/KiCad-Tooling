# Product generation output data route

This route produces deterministic product and BOM review files from one
captured project scope. The CLI and MCP call the same generation service.
Generation is a review projection and never authorizes a build or purchase.

## Route and owners

| Stage                       | Owner                                                                                                            | Data and contract                                                                                                                                                                                                            |
| --------------------------- | ---------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Scope                       | `selection.resolve_project_ids` and `GenerationOutputInputs`                                                     | `None` selects all projects and captures the full libraries catalog; an explicit empty selection produces an empty projection; selected scopes do not capture the global libraries catalog.                                  |
| Source capture              | `generation_output_inputs.capture_generation_output_inputs`                                                      | One registry snapshot, project configuration selection, product repository, parts/interface catalog captures, and optional full-scope libraries catalog.                                                                     |
| Projection                  | `generation_outputs.expected_outputs_from_repository`                                                            | Read-only `Mapping[RepositoryPath, bytes]` derived only from the captured typed repository and catalogs.                                                                                                                     |
| Freshness                   | `generation_output_inputs.require_generation_output_inputs_current`; `ProductRepository.require_sources_current` | Rechecks discovery, project configuration, product index/records, each referenced product evidence/drawing capture, catalogs, and the optional libraries catalog before publication and after all output files are replaced. |
| Publication                 | `generation._publish_generation_outputs`                                                                         | Captures prior bytes, atomically replaces each selected output file, verifies written bytes, and rolls back published files if source freshness or a write fails. Existing permission bits are preserved.                    |
| CLI and MCP                 | `hardware.generate` and `mcp_generation_workflow.generate_views`                                                 | Both call `generation.generate`; MCP export permission and fresh `view_id` selection remain adapter policy.                                                                                                                  |
| Drift and retained evidence | `generation.drift`, `generation.snapshot`, and `generation.verify_snapshot`                                      | Drift reports changed or stale outputs; a retained snapshot records source and artifact identities but establishes integrity only, not authenticity, release readiness, or source reconstruction.                            |

## State and publication behavior

`selected_project_ids=None` means full generation. A provided tuple scopes
generation to those project IDs; an empty tuple can intentionally yield no
files. Source capture or freshness failure raises from the shared service and
becomes a failed CLI/MCP result. A generated-file write failure restores the
previous bytes for outputs already replaced. Rollback does not overwrite an
output that another writer changed after this operation replaced it; it raises
a recovery error instead.

`ProductRepository` retains a typed `ProductSupportingFileCapture` for every
selected product. Validation uses the captured state and digest; final
generation freshness rechecks the same path set. Missing or unavailable
references remain product-policy issues, and a file mutation during generation
rejects publication and restores the prior generated inventory.

When `ProductRepository` retains a `ProductIndexDocument`, its derived
`product_project_ids` index must exactly match the product-to-project
relationships in that captured document. Construction rejects a divergent map
before generation or release consumers can use it to route project scope. The
scope index is typed with `Identifier` keys and values and is frozen after the
consistency check.

The other repository lookups have named index contracts for parts, interfaces,
projects, product sources, and supporting-file captures. Each key must match
the identity of its record or capture before the map is frozen. When captured
catalog or product-record inputs are present, the parts, interfaces, and
product-source indexes must reproduce those exact captured records. This keeps
repository composition from routing a valid record under a different ID while
preserving the existing JSON and generation output shapes.

Generation leaves stale files outside the selected output inventory in place.
`drift` names those files as `STALE_OUTPUT`; the generator does not guess that
they are disposable. The reported `generated` path list describes the current
projection only.

Each file replacement is atomic and the operation rolls back caught in-process
write and source-freshness failures. The set of repository outputs spans
multiple directories, so readers may observe intermediate files during a run;
the route does not claim crash-atomic multi-file visibility. The next complete
generation or drift check re-establishes the resulting output state.

## Authority and verification

Generated BOM, harness, electrical, system, and schema files are review
projections from authored product/catalog data. They are not native KiCad
observations, physical-population evidence, procurement authorization, build
authorization, or release evidence. The separate retained snapshot records a
source/artifact inventory but does not promote those artifacts into approval.

The focused generation-publication regression covers source mutation after
the last output is written and a mid-publication write failure, including
restoration of pre-existing bytes and removal of newly created outputs. The
existing generation parity, output-input, and ownership suites cover unchanged
output shape, CLI/MCP routing, and the typed capture boundary.
