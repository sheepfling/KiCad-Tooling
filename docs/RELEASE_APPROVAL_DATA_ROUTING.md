# Release approval data routing

Release preparation creates an engineering-review candidate. A later
project-authored manifest may record an approval. Readiness validates that
record against captured team policy and project governance assignments; it
does not create approval or authenticate the people named in the record.

```mermaid
flowchart TD
    Prepare[CLI prepare / MCP prepare_review_scope] --> Request[ReleasePreparationRequest]
    Request --> Candidate[ReleaseManifest: candidate, approval absent]
    Review[Project-authored approval edit] --> Manifest[ReleaseManifest: approved status + ReleaseApproval]
    Candidate --> Manifest
    Manifest --> Capture[ReleaseRepositoryCapture]
    Capture --> Policy[ReleasePolicyInputs: registry, assurance catalog, team policy]
    Capture --> Assignments[Project configuration and governance-record paths]
    Manifest --> Check[release.check]
    Policy --> Check
    Assignments --> Check
    Check --> ReviewResult[ReleaseApprovalReview: typed policy findings + captured sources]
    ReviewResult --> Fresh[Recheck source, policy, and assignment bytes]
    Fresh --> Readiness[ReleaseReadinessReport: computed PASS or FAIL]
    Manifest --> SavedView[ReleaseReadinessViewReport: captured status + named approval]
    Readiness --> SavedView
    SavedView --> Package[package / verify / restore preserve and recheck manifest]
```

## Owners and contracts

| Route step                      | Owner                                                                         | Contract and boundary                                                                                                                                                                                                                                                                                                                                         |
| ------------------------------- | ----------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Approval and manifest values    | `hwrepo/release_contract_models.py`                                           | `ReleaseApproval` carries reviewer/integrator/authority names, an approval date, and evidence artifact IDs. `ReleaseManifest` carries release class, candidate/approved status, and the optional approval record.                                                                                                                                             |
| Candidate preparation           | `hwrepo/releasing.py`, `hwrepo/mcp_release_workflow.py`                       | Preparation records `CANDIDATE` and no approval. It does not synthesize reviewer names or turn check execution into approval.                                                                                                                                                                                                                                 |
| Policy capture                  | `hwrepo/release_policy_inputs.py`                                             | Captures assurance catalog and, when an approval exists, the team policy via the selected project-registry snapshot.                                                                                                                                                                                                                                          |
| Assignment capture              | `hwrepo/governance_records.py`                                                | `read_governance_record_document` returns a typed `GovernanceRecordDocument`; `GovernanceSourceCapture` keeps the selected repository path and SHA-256 beside the exact bytes parsed into the assignment model.                                                                                                                                               |
| Approval evaluation             | `hwrepo/release_approval.py`                                                  | `ReleaseApprovalReview` returns policy findings and the exact policy/assignment sources used. It checks the release status, retained evidence references, future dates, minimum distinct actors, assigned roles, independent reviewers, and PCB mechanical review.                                                                                            |
| Readiness and freshness barrier | `hwrepo/release.py`                                                           | `release.check` combines approval issues with other release findings, then rechecks source, captured repository/policy, and approval inputs before returning a computed readiness report.                                                                                                                                                                     |
| Saved readiness presentation    | `hwrepo/release_readiness_view.py`, `hwrepo/release_readiness_view_models.py` | Schema 4 retains the manifest release ID, status, and typed approval beside computed readiness; it validates the manifest/readiness release-ID match. `ReleaseReadinessFreshnessEvidence` rechecks stable captures after serialization; the shared publisher stages both files. Names remain manifest-authored and identity authentication is `NOT_PROVIDED`. |
| Approval summary rendering      | `hwrepo/release_approval_presentation.py`                                     | Escapes authored values and consistently presents status, reviewer/integrator names, approval date, evidence IDs, and the identity-authentication boundary in readiness and history views.                                                                                                                                                                    |
| Package handoff                 | `hwrepo/packaging.py`, `hwrepo/release_package_models.py`                     | Packaging includes the checked manifest bytes in the indexed archive and reruns readiness in staged and restored checkouts. It does not create a separate approval or publication authorization.                                                                                                                                                              |

The shared summary accepts the source-owned `ReleaseStatus` from readiness and
`HistoryReleaseStatus` from verification history. Callers preserve those typed
values across the presentation boundary; the readiness view does not convert
the enum to plain text before rendering.

## Evaluation semantics

An engineering-review candidate may have no approval. Other release classes
require approved status and a non-null approval record. The record must refer
to retained artifact IDs and cannot be dated in the future. The checker counts
case-folded distinct actor names against `TeamPolicy.minimum_actors`; when a
non-review release is checked, each named reviewer, integrator, and release
authority must occur in the corresponding project assignment. PCB release
requires a mechanical reviewer. When `TeamPolicy.independent_review` is true,
the selected electrical and mechanical reviewers must also be disjoint from
the project's authors, compared case-insensitively. The shared
`governance_records.reviewers_are_independent` predicate serves both release
approval and governance-record review. Turning off `independent_review`
preserves the team's explicit policy choice. The exact class-specific
requirements remain in `release_approval.py` and the release models.

The saved readiness view stores the captured manifest release ID, status, and
optional `ReleaseApproval` record in schema 4. Schemas 1 through 3 remain
readable. Schema 4 validates that the manifest release ID matches the computed
readiness release ID. Its separate
`readiness.status` remains the computed `PASS` or `FAIL`. The report carries
`approval_identity_authentication: NOT_PROVIDED`; a passing check and authored
reviewer names do not authenticate a person or transform a candidate into an
approved release.

Policy and assignment records are captured alongside their source identity.
For each file, `GovernanceSourceCapture` binds the path and digest to the
exact bytes decoded and parsed. This keeps the source identity from becoming
separated from an unnamed positional pair; the typed assignment document
retains that identity for the existing freshness barrier.
The team policy path must agree with the captured repository layout; reviewer
assignment paths come from the selected project configurations. At the end of
readiness, the captured policy and assignment files are rehashed. A change
during the check becomes a readiness finding rather than silently applying a
newer policy to an older evaluation. This is a freshness barrier, not an
atomic repository snapshot.

The saved readiness view adds a publication barrier around `index.html` and
`readiness.json`. If the evaluation reported `source_stable: true`, its typed
freshness owner rechecks the selected manifest bytes, checkout input hashes,
declared artifact inventory, and Git commit after serialization. A mismatch
discards the staged receipt. If the evaluation itself observed source changes,
it can still publish the explicit `source_stable: false` result; it does not
claim that result belongs to one stable source snapshot. Successful reports
retain the final receipt path while the shared publisher atomically publishes
the staged directory.

## Identity and authority limits

The approval fields are authored strings and a date in a repository manifest.
The checker validates those values against locally authored team policy and
project governance assignments. It does not independently authenticate a
human identity, collect an approval action, or cryptographically sign the
record. Hosted governance observations are a separate route and are not
consumed by `review_release_approval`.

Therefore a readiness `PASS` means that the supplied manifest and retained
inputs satisfy the configured release checks at evaluation time. It does not
prove who authored the approval fields or authorize manufacturing. A team's
repository access controls and approval process remain responsible for
establishing who may change the authored records. Any future identity-backed
approval integration would need its own typed source, freshness, and failure
contract; it must not be inferred from the current name-to-assignment check.

The focused release and governance regressions already cover policy rules,
assignment binding, and assignment-byte mutation. This route audit found no
need to duplicate the approval service or split its owner by file size.
