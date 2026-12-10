# Review handoff data routing

`review-handoff` creates an offline packet from two selected overview receipts,
one project-owned reviewer-notes file, and a bounded set of finding
fingerprints. The packet presents retained evidence and attributed review
claims; it never authorizes a build or release.

## Route

1. `export_review_handoff` captures the current project source identity through
   `project_source_identity.current_project_source_identity`, then loads the
   baseline and candidate snapshots through the verification-history evidence
   service. `report_receipt_access.selected_report_receipt_path` keeps selected
   receipt paths inside generated build scopes. The two snapshots must refer
   to different overview receipts.
2. The service admits the reviewer-notes file as project-owned JSON through
   `ProjectOwnedSourcePath`, parses it as `ReviewerNotesFile`, and checks that
   it names the selected project. It reads `absolute_path` by name; the
   portable repository identity remains available on the same typed result.
3. Selected fingerprints are checked against each findings receipt. Notes are
   classified by overview identity, findings-receipt availability, and
   fingerprint presence. Conflicting current assessments remain visible as
   conflicts; old or unavailable notes are not promoted to current review.
4. `HandoffEvidenceCapture` retains exact copied bytes, digest-linked packet
   paths, and missing-evidence issues for each snapshot. Its packet-file map is
   immutable and must match its source-link inventory exactly.
5. The captured `CurrentProjectSourceIdentity` keeps current source hashes
   paired with the selected manifest digest. `ReviewHandoffFreshnessEvidence`
   owns that value alongside the notes, snapshots, and evidence, then verifies
   them before publication and again after packet files, HTML, and JSON have
   been serialized. `ReviewHandoffReport.current_source_identity` retains this
   comparison basis in the packet.
6. The service writes the evidence, notes, `index.html`, and `handoff.json` to
   the shared source-bound staging directory. The report records the final
   output path while the shared publisher atomically renames staging into that
   location after the final verification succeeds.

If selected source or evidence changes, or serialization fails, the publisher
removes the private staging directory and reserved final path. Missing evidence
that was already absent at capture remains an explicit issue and is omitted
from copied links; it does not become a successful evidence link.

## Surfaces and limits

The CLI and MCP operation call the same typed service. MCP export authorization
is enforced at the adapter. Output receipts are fresh directories under the
ignored `build/` tree. `handoff.json` contains the immutable hash inventory for
the packet files other than itself, avoiding a self-referential digest.
It also retains the exact current project source inventory and manifest digest
used to classify each saved snapshot. The HTML summary presents this basis;
`handoff.json` carries the path-to-digest values.

Reviewer assessments and names are authored claims. This route does not
authenticate reviewer identity, infer electrical correctness, or confer
release authority. Historical source relation and evidence availability remain
separate report values.

## Findings receipt integrity

`HandoffSnapshot.findings_integrity` keeps the shared `EvidenceState` from the
loaded verification-history snapshot. Its values are `CURRENT`, `STALE`,
`MISSING`, `UNAVAILABLE`, and `NOT_SELECTED`; arbitrary non-empty text is not a
valid state. `CURRENT` means the findings receipt matches its selected overview
receipt and source scope. It does not mean the snapshot's project sources are
the current checkout: `HistorySnapshot.source_relation` carries that separate
meaning. Only `CURRENT` findings integrity allows a reviewer note to be
classified as current.

## Report semantic invariants

`HandoffFinding.fingerprint` must equal `finding_fingerprint(finding)` from
Findings View. `ReviewHandoffReport` enforces the bounded, unique requested
fingerprint set; baseline/candidate roles; unique findings and notes; and that
each retained finding belongs to the requested set. It recomputes each note's
state and conflict status from the selected snapshots and findings, then
rejects a serialized report whose values disagree. This keeps a packet from
claiming a current note or conflict that its own retained evidence does not
support.

When `current_source_identity` is present, the validator also recomputes each
snapshot's source relation from its captured source hashes and manifest digest.
An empty snapshot source inventory is `UNKNOWN`; matching inventory and
manifest digests are `CURRENT`; any other complete identity is `HISTORICAL`.
Schema-1 packets written before this field remain readable, but their relation
labels have no retained current comparison basis to replay.

`classify_handoff_notes` in `review_handoff_models.py` is the shared policy
owner. The service uses it to build the report, and the report validator uses
the same function to verify a loaded or reconstructed report. The optional
comparison-basis field leaves older schema-1 packets readable and leaves the
existing fingerprint algorithm unchanged.
