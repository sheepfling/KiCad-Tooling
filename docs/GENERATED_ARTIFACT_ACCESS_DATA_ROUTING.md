# Generated artifact access data routing

Generated files need a checkout-scoped path decision and a stable digest before
a saved receipt can use them as evidence. The shared access owner returns the
observed file identity; each capability still decides whether a missing,
changed, or unexpected digest makes its own report stale or unavailable.

## Route

| Stage               | Owner                                                                 | Contract                                                                                                               |
| ------------------- | --------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| Path policy         | `artifact_access.artifact_path`                                       | Confines generated reads to configured repository, project, or product `build/` scopes and rejects restored sources.   |
| Stable file digest  | `contracts.digest_regular_file`                                       | Streams one regular file without following the final symlink and checks descriptor plus path identity around the read. |
| Artifact identity   | `artifact_access.capture_artifact_digest`                             | Returns `ArtifactDigestCapture(repository_path, sha256, size_bytes)` after path policy and stable hashing succeed.     |
| Capability decision | Overview, verification history, readiness, product                    | Compares the observed digest with each receipt and keeps its existing stale, missing, and unavailable wording.         |
| Compatibility       | `evidence.digest`; `review_overview_evidence.checked_artifact_digest` | `evidence.digest` delegates to the shared stable hash; the overview helper keeps its former nullable digest result.    |

The path in `ArtifactDigestCapture` is repository-relative and portable. Its
digest and size describe the same stable descriptor read. The capture does not
claim who authored the artifact, whether its source is current, or whether a
review or release is approved.

`tests/test_artifact_access.py` checks build-scope admission and the typed
capture. `tests/test_evidence_digest.py` checks the shared file hash, symlink
rejection, and path replacement during hashing. The architecture suite guards
direct use by the overview, verification-history, readiness, and product-view
consumers. Alphus source-test coverage maps the access and digest owners to
these suites.
