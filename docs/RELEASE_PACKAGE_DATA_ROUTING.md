# Release package data routing

Release packaging carries a checked candidate and its retained evidence into a
portable archive. Restore verifies that archive in an isolated checkout before
it publishes a destination. These operations preserve candidate and approval
state; packaging does not grant release authority or publish a release.

```mermaid
flowchart TD
    CLI[CLI package / verify / restore] --> Service[packaging service]
    MCP[MCP package_release / verify_package / restore_package] --> Workflow[mcp_release_workflow]
    Workflow --> Service
    Service --> Manifest[Read captured ReleaseManifest bytes]
    Manifest --> Readiness[ReleaseRepositoryCapture + release.check]
    Readiness -->|PASS| Inventory[ReleaseArtifactInventoryCapture]
    Inventory --> Recheck[Recheck source, manifest, and evidence inventory]
    Recheck --> Bundle[Git source bundle + retained payload + ReleasePackageIndex v3]
    Bundle --> Staged[Staged ZIP]
    Staged --> Restore[restore staged archive to temporary checkout]
    Restore --> Verify[Validate hashes, source, readiness, config identities, evidence]
    Verify --> Publish[No-clobber hard-link publication]
    Publish --> Report[ReleasePackageReport with archive SHA-256]
    Archive[Existing ZIP] --> Open[One regular no-follow descriptor]
    Open --> RestorePath[Bounded extraction and isolated restore]
    RestorePath --> Verify
    Verify --> Atomic[Atomic destination publication]
```

## Owners and contracts

| Route step                            | Owner                                                     | Contract and boundary                                                                                                                                                                                                           |
| ------------------------------------- | --------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| CLI entry                             | `kicad_tooling/release.py`                                | Dispatches package, verify, and restore to the shared `packaging` service. A caller-selected in-repository package output must be under `build/`.                                                                               |
| MCP entry and output selection        | `hwrepo/mcp_release.py`, `hwrepo/mcp_release_workflow.py` | MCP uses the same service. Package and restore reserve fresh outputs under ignored `build/`; tool annotations retain the existing read-only or create-only permissions.                                                         |
| Readiness and source capture          | `hwrepo/release.py`                                       | `ReleaseRepositoryCapture` and `release.check` bind the manifest to current source, configuration, policies, and required approval evidence. A readiness result is still not a publication action.                              |
| Retained evidence closure             | `hwrepo/release_artifact_inputs.py`                       | `ReleaseArtifactInventoryCapture` captures manifest artifacts, evidence reports, nested artifact references, and their hashes. Enumeration, reference matching, and report-declared artifact matching remain separate outcomes. |
| Archive assembly, verify, and restore | `hwrepo/packaging.py`                                     | Owns Git bundle creation, ZIP validation, isolated restore, source/evidence recheck, freshness checks, and final publication. This is one cohesive archive lifecycle.                                                           |
| Archive contracts                     | `hwrepo/release_package_models.py`                        | `ReleasePackageIndex` and `ReleasePackageReport` carry source commit, manifest, file hashes, configuration identities, inventory claims, archive digest, and optional restored destination.                                     |
| Surface declarations                  | `kicad_tooling/tool-surfaces.json`                        | Declares CLI/MCP mappings and the distinct read-only versus create-only operations.                                                                                                                                             |

## Create and publish

`package()` reads the manifest as stable regular-file bytes and hashes those
same bytes before parsing. It captures the release repository, requires
readiness to pass, captures the complete retained artifact inventory, and
rechecks the captured repository before creating an archive. The source bundle
contains the selected commit and, when declared, its source tag. The payload
contains the manifest and its retained evidence closure; `.git` is never a
payload path.

The index is schema 3. It records the source commit, manifest path, hashes for
the source bundle and every retained payload file, selected project
configuration identities, and separate source/inventory/evidence claims. ZIP
assembly does not itself establish those claims: the staged archive must first
restore and pass release checks in a temporary checkout. Before publication,
the original source capture, manifest bytes, and artifact inventory are checked
again. A no-clobber hard link publishes the exact staged archive; the published
path's digest must equal the digest returned by the successful staged restore.

## Verify and restore

Restore refuses an existing destination, opens one regular no-follow archive
descriptor, rejects duplicate or case-conflicting names, symlinks and special
files, `.git` payloads, more than 100,000 members, or more than 4 GiB expanded
content. Every indexed file hash is checked before Git operations. Git hooks and
machine-specific checkout filters are disabled; restored project code is not
run.

The restored commit and manifest must agree with the index. Restore reruns
readiness, compares selected project-configuration identities for schema 2 and
3, and recaptures the artifact inventory claims for schema 3. It hashes the
same archive descriptor after validation and rejects descriptor or path changes
before atomically publishing the checkout. `verify()` uses this same restore
path in a temporary directory, then clears `restored_to` so its report does not
expose an expired path. Schemas 1 and 2 remain readable; only schema 3 requires
all inventory claims to be verified.

## Identity and authority limits

`ReleaseRepositoryCapture` requires its `ProductRepository.projects` index to
match every `ProjectRecord` in the captured registry. When a narrower selected
configuration scope is present, each entry must be the same captured source
object exposed by the related-project selection. Package readiness therefore
uses one registry projection and does not blend separately captured project
configuration facts.

The package digest identifies the ZIP bytes reported by the operation. The
source commit, manifest, project-configuration identities, retained report
hashes, and nested artifact hashes bind the archive to checked source and
evidence. The archive is not signed: these checks establish internal
consistency and freshness, not publisher authenticity or release approval.
Named approval remains authored and checked by the release workflow. Restore,
verify, and package creation do not create, change, or imply that approval.
Native KiCad checks remain limited to their declared native results.

The existing release package lifecycle, archive-mutation regressions, and
CLI/MCP parity tests cover these boundaries. They use synthetic projects and
do not establish electrical approval or manufacturing readiness. No separate
package alias, duplicate service, or line-count-only module split is needed.
