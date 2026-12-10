# 3D model population data route

## Purpose and boundary

Model population previews and applies explicit footprint-to-model assignments
against captured board, manifest, and model-source bytes. The operation retains
source identity and a proposed edit. It does not establish model package
identity, geometry fit, engineering acceptance, build authorization, or
manufacturing approval.

## Route

1. `ModelPopulationInputs.capture` captures the selected board, project
   manifest, registry, library catalog, and typed map. A file-backed map is
   paired with its digest; an MCP map can arrive as a typed value.
2. `prepare_model_population_plan` resolves each requested assignment, captures
   each distinct model file as stable bytes, and derives digests from those
   captured assets. Its locked map retains the per-footprint assignment and
   source digest; the report's `model_sha256` is the selected path-to-digest
   inventory for those model files.
3. `populate_models` rechecks captured project inputs before publishing the
   plan receipt. Apply also rechecks the board, manifest, and every model digest
   before writing the reviewed edits. A failed operation retains its existing
   `FAIL` or `ERROR` status and partial evidence.
4. `ModelPopulationReport` is persisted by the model-population receipt owner
   and returned through the CLI and MCP operations backed by the same service.
   Draft reports have no model-source inventory because they have not selected
   model files; a plan or apply report retains the hashes captured for its
   resolved assignments.

## Contract ownership

`three_d_models.ModelPopulationReport` owns the report contract.
`model_sha256` uses the shared serialized path/digest inventory: validation
copies and freezes the map, while JSON remains the same path-keyed object. The
schema hash and schema version `1` are unchanged. The map records bytes used by
the plan; the locked assignment map retains which footprint references those
paths. Neither map says that a model is the correct package or that it fits.

The report keeps `build_authorized=False` and `checks_required=True`. The
ownership architecture test guards its direct service imports, compatibility
export, immutable inventory, schema, and non-authorizing JSON round trip.
