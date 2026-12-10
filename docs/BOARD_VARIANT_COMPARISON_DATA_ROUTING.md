# Board variant comparison data routing

This route documents how the named board-variant comparison selects current
project evidence, derives population changes, and publishes its review receipt.
It complements the user workflow in [Board variant comparison](BOARD_VARIANT_COMPARISON.md).

## Route

| Stage                | Owner                                                                                    | Contract and authority                                                                                                                                                                                                                                                |
| -------------------- | ---------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Project scope        | `capture_project_configuration_by_id` and `hash_project_sources`                         | One captured project registry, manifest, checks contract, and toolchain catalog; the current project-source inventory is compared separately with configuration identity.                                                                                             |
| Findings admission   | `selected_receipt` and `read_report_receipt`                                             | The selected findings report must belong to this project, match current source hashes, and point to its recorded receipt directory.                                                                                                                                   |
| Native summary       | `artifact_file`, `read_regular_bytes`, and `validate_native_summary_binding`             | The exact summary bytes must match the findings digest, source inventory, project configuration, and captured toolchain catalog. The netlist identity comes from that parsed summary.                                                                                 |
| Variant observations | `read_variant_observation`                                                               | Each named variant must exist in the source-bound variant population. Retained commands, netlists, full PCB positions, and fitted PCB positions are checked against their recorded digests and requested variant.                                                     |
| Comparison           | `_states`, `_quantities`, and `_comparison_report` in `board_variant_compare.py`         | Schematic and PCB presence remain separate. Reference changes remain available for unresolved fitted references. Schema 2 labels grouped quantities `ALL_FITTED_REFERENCES` or `IDENTIFIED_REFERENCES_ONLY`; each quantity row names the references counted.          |
| Publication          | `BoardVariantComparisonFreshnessEvidence` and `staged_source_bound_receipt_from_factory` | The report and page are written to a private same-filesystem stage. Before atomic publication, configuration, project sources, selected findings, summary, both native observations, report projection, page bytes, and the exact two-file inventory are revalidated. |

## Failure and authority semantics

Missing or ambiguous variants, stale findings, incomplete native population,
changed project/configuration sources, mismatched native summary identity, or
changed retained artifacts reject the comparison without a report. A late
change or unexpected staged file removes both the stage and reserved final
path. This makes native evidence completeness a prerequisite for all deltas.

A fitted reference without matching fitted schematic identity remains visible
in its per-reference state and in that side's `unresolved_fitted` list. It does
not contribute to a part group. Known group counts and changes remain valid for
the explicitly listed identified references, but they are not a complete BOM
quantity projection while either side has unresolved fitted references. The
schema-2 `quantity_scope` makes this distinction machine-readable and the HTML
labels the grouped-quantity section with the same scope.

Schema-1 comparison reports remain readable with quantity scope unrecorded.
New reports use schema 2. The `index.html` and `comparison.json` names, output
path, comparison ordering, and shared CLI/MCP operation remain unchanged. The
report continues to state that it does not authorize purchasing, assembly, or
release. The digest indexes are immutable in memory as well as serialized as
ordinary JSON objects.

The synthetic regression lane proves route freshness and publication cleanup;
it does not establish native KiCad execution or electrical/manufacturing
approval.
