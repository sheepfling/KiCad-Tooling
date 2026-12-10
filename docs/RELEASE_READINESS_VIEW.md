# Saved release readiness view

Capture a computed release check for an explicitly selected manifest:

```sh
kicad-team release-readiness-view --manifest build/releases/<id>/manifest.json
```

Run it from the project checkout or pass `--root`. The command writes a fresh,
ignored `build/release-readiness-view/<id>-<run>/` with `index.html` and
`readiness.json`. `--output` chooses a fresh `build/` directory and `--format
json` prints the typed receipt. MCP `export_release_readiness_view` runs the same
service when exports are enabled; it takes `manifest` and a fresh `view_id`.

The receipt contains the **computed** release status and each policy issue,
along with the check date, selected manifest hash, checked source commit, a
checkout input inventory, and hashes of files directly declared as release
artifacts or evidence and the files listed inside retained native, electrical,
and export evidence reports. It records whether this dependency inventory was
complete, whether manifest evidence references match the captured report
bytes, and whether each parsed report's declared artifact digests match the
captured files. These are separate from `source_stable`: a stable capture can
record a reference or digest mismatch. `report_artifact_digests_match` is
`null` when a report could not be parsed well enough to enumerate its digest
claims. An enumerated but missing dependency keeps the inventory complete and
records a null file hash; if a report declared its digest, the digest check is
false. A `FAIL` result is retained so a later review can see why a candidate
was blocked. The page does not authorize build, approval, packaging, or
publication.

New readiness receipts use schema 4, which retains the selected manifest
release ID, status, and approval separately from computed readiness. Schema 4
validates that its manifest release ID matches `readiness.release_id`; history
also compares that ID, status, and approval with the selected manifest.
Schemas 1, 2, and 3 remain readable. Check fields absent from an older receipt
remain `null`, not `false`; receipt integrity and availability of each
historical check are separate. Issue-code deltas require two current receipts
with all four capture checks recorded as successful. Otherwise the receipts
remain readable, but history leaves those deltas unavailable. The release
package index uses schema 3 to retain the four independent capture outcomes.
Before publishing,
package creation rechecks the selected manifest bytes and captured artifact
inventory after its staged restore. Restore recaptures the reports and
dependencies and rejects a package whose recorded inventory claims do not
match the restored files.

To compare two saved results, select both readiness receipts and their release
manifests in [verification history](VERIFICATION_HISTORY.md). History rechecks
the receipt page, manifest, source binding, evidence-reference and report-digest
results, and declared files. `STALE`,
`MISSING`, and `UNAVAILABLE` are visible separately from the computed `PASS` or
`FAIL` status. A changed file never becomes evidence of improved readiness.
