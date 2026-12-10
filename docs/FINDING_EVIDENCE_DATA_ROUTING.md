# Finding evidence route

## Owner and serialized contract

`finding_evidence.py` owns the named `FindingEvidence` contract used by
`Candidate`, `CandidateEvidenceProjection`, `DesignLintFinding`, and
`ReviewFinding`. It is an immutable map from evidence field names to ordered
string tuples. Construction detaches the caller's map and freezes it; the
serializer retains the established JSON object with string arrays. The owner
does not decide whether evidence is electrically valid or source-bound.

The shared freezer accepts an open runtime input and validates it with a
reusable strict Pydantic adapter before copying. The outer value must be a
mapping, field names must be strings, and every value must be a tuple
containing only strings. Lists of pairs, list-valued fields, non-string keys,
and non-string tuple members are rejected. This prevents a scalar string from
being accepted as an iterable and projected as one evidence item per
character. Empty tuples remain valid for evidence such as an explicitly
observed open pin. The serialized evidence schema and fingerprint inputs do
not change.

This is the report wire contract, not the domain model for a rule. A new or
extended sniffer should retain its typed source observation in its theme-owned
evidence record and derive these strings in that owner's projector. The
projector and source record carry meaning; the shared evidence map only carries
the stable serialized projection and identity input.

## Candidate identity and ignore policy

Theme predicates project their typed observations into candidate evidence.
`design_lint_candidate_aggregation.fingerprint` hashes the rule ID, subject,
and evidence with sorted map keys and values. A project `DesignLintIgnore`
selects that exact digest. The disposition resolver rejects an ignore that
names a different rule, retains unused ignores as stale, and applies `off`
mode before an ignore. Mode, message, reason, and disposition do not change the
candidate identity. The frozen candidate map prevents later input mutation
from changing the bytes used for that identity.

`DesignLintFinding` carries the candidate digest and the same evidence map into
the validated report. Report validators and the inspection route retain their
existing catalog, project-policy, source-hash, netlist, and native-evidence
checks. The shared map type only establishes data shape and immutability; it
does not substitute for those source-binding checks.

## Findings View projection and identity

`findings_view._lint_snapshot` loads the saved typed report and checks it
against the selected project, native summary, current source, netlist,
manifest, and lint-policy identities. `findings_view_mapping.design_lint_finding`
passes the lint fingerprint and evidence to `ReviewFinding`; location markers
are added only when the exact schematic instance, source digest, native
version, and drawing frame support the mapping. Findings View does not resolve
lint policy again.

Design-lint review findings keep their explicit candidate fingerprint, so the
same ignore identity survives projection. Native ERC and DRC findings have no
explicit candidate digest; `finding_fingerprint` hashes their serialized
`ReviewFinding`, including evidence and any mapped markers. Freezing evidence
at both typed model boundaries keeps these derived identities stable after
construction. A changed evidence value changes the native fallback digest.

## Result and review boundary

The current route uses `DesignLintReport` schema 18 and `FindingsViewReport`
schema 1. Schema 18 retains typed digital-peer-voltage and serial
peer-reference candidate source rows. Schema 17 remains readable with typed
digital-peer-voltage rows and count-only serial peer-reference validation;
schema 16 keeps its legacy count-only digital-peer-voltage validation. Their
JSON object/array shapes, visible disposition, status, marker mapping,
freshness behavior, and CLI/MCP adapter remain stable. A findings view is a
review artifact; it does not approve an electrical design or authorize a
build.

The focused regression checks the shared type at all four boundaries,
defensive copying, mutation rejection, candidate ignore-fingerprint stability,
lint-to-view identity preservation, native fallback identity stability, and
schema hashes. The source/test relationship is recorded in
`quality-gates.toml`.
