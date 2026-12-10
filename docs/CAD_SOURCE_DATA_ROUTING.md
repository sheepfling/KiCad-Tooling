# CAD source and STEP review data routing

## Capability ownership

`hwrepo/cad_source.py` owns frozen supplier-CAD retrieval, cache validation,
and the `CadSourceReport` receipt. The parts CLI, MCP workflow, and local parts
assistant call this service. `hwrepo/cad_source_models.py` owns serialized
bundle, check, and report contracts. `hwrepo/cad_step.py` owns the source-bound
STEP comparison and its review-only receipt.

The cache selection is now one immutable internal value:

```text
CadSourceCacheSelection
├── cache_directory: Path
└── bundle: CadSourceBundle
```

`_cached()` returns this pair after verifying the content-addressed directory,
provider response, declared inventory, every bundle file digest, and the
provider identity. `_build()` returns the same value after staging the bundle;
if its content key already exists, it routes through `_cached()` so the
existing snapshot is validated. `fetch()` uses the selected directory and
bundle together when writing the current-cache pointer and forming the report.
The report schema and public CLI/MCP payloads do not change.

## Source and evidence flow

```text
exact supplier ID / optional expected MPN
  → bounded provider response and asset capture
  → validated CadProviderIdentity
  → pinned offline converter
  → staged source files + CadSourceBundle
  → content-addressed cache directory
  → CadSourceCacheSelection(cache_directory, bundle)
  → CadSourceReport(bundle_directory, bundle, cache_hit)
  → optional cad_step.review
```

When a cache is selected, STEP review checks that the reported bundle path is
under the expected supplier and converter cache. It then calls `_cached()` and
compares both the returned cache directory and validated bundle with the
report's selection before inspection and source hashing. This keeps the path
identity and bundle evidence paired across the second consumer.

The pointer is atomically replaced only after a new build succeeds. Cache
validation or build failures produce a blocked report; they do not authorize
automatic overwrite, part placement, electrical approval, or release.

## Evidence limits

The provider is a community source. Bundle digests establish local byte
identity, not supplier authenticity, licensing, symbol correctness, physical
fit, or electrical suitability. STEP comparison records review evidence only;
the converter does not apply WRL offsets to STEP geometry. The report keeps
alignment and physical-fit approval false. Missing source data or an unavailable
native review remains blocked and requires a human source and alignment review.

## Sourced bundle manifest and import route

`hwrepo.cad_bundle_inspection` owns source capture and validation;
`hwrepo.cad_library` owns the local project import transaction. The manifest
is captured through the shared stable regular-file reader
and parsed from those retained bytes, so the model, manifest digest, and
`bundle.json` path identify one read:

```text
bundle.json path
  → CadBundleManifestCapture(path, bundle, content, sha256)
  → declared CadSourceFile records
  → CadBundleFileCapture(source, content) entries
  → CadBundleValidation(check, files)
  → CadLibraryImportBuild(check, edits, symbol_id, footprint_id)
  → staged receipt and source transaction
```

Each member capture verifies its own declared digest. `CadBundleFileSet` keeps
the validated members in a typed inventory and retrieves bytes by their
declared repository path; the inspection result no longer carries a generic
`dict[str, bytes]`. The build result also names the check, edits, symbol, and
footprint rather than returning positional values. These internal capture and
validation records live with `cad_bundle_inspection`; serialized receipt
contracts remain in `cad_source_models`.

Inspection, plan creation, and apply all use this same route. Plan and apply
retain the public receipt schema. Before publication, the service rereads the
manifest through the same stable boundary and checks its path, parsed model,
bytes, and digest against the original capture, then revalidates every declared
member. Project-source preconditions and the staged rollback-capable transaction
remain separate inputs to apply. A valid source bundle establishes local byte
identity and pin-number consistency only; it does not approve electrical use,
licensing, or physical fit.
