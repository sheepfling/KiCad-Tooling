# Design-lint data routing decision: I²C pull-up pilot

This decision fixes the input boundary for one existing sniffer family before
reorganizing modules or changing report schemas. It uses the I²C pull-up hints
because they consume both a native netlist and a source-bound account of a
project-authored electrical requirement. The pilot changes routing only; it
does not add a rule or change an engineering conclusion.

## Current route

1. `design_lint_project_inspection.py` reads the project manifest and checks
   contract, records their hashes, and obtains a `ContractCoachReport` from the
   selected native summary. A ready report contains the observed
   `NetlistContract`, source hashes, netlist hash, and native command evidence.
2. `design_lint_project_contexts.py` derives
   `I2cPullupHeuristicCoverage` from the exact electrical contract and that
   netlist. It records contract path/hash when present, netlist hash, coverage
   status, and per-bus entries. It distinguishes an absent, pending, reviewed,
   or not-applicable electrical requirement.
3. `design_lint_evaluation_preparation.py` passes source-bound I²C coverage,
   including an empty `COMPLETE` result, and the coach's netlist hash to
   `resolve_i2c_pullup_coverage` in one typed request. A mismatch blocks the
   evaluation before candidate scanning. It then builds the complete
   `DesignLintCandidateInputs` bundle from normalized coverage,
   policy, and one `PeerDesignLintEvidence` scan, retaining both as typed
   records on `DesignLintEvaluationPreparation`.
4. `design_lint_evaluation_candidates.py` passes the prepared bundle directly
   to `scan_candidate_result()`. The public `candidates()` compatibility
   adapter constructs the same capability groups from its legacy arguments;
   both routes reach the shared scanner.
5. The I²C predicate emits `Candidate` records. Catalog validation, project
   modes, exact ignores, fingerprints, and report assembly occur after scanning.
   The report and reconciliation retain source identity and review state.

## Project and policy identity through report assembly

Project inspection captures the selected manifest digest and the lint-policy
path and digest before evaluation. It carries them as one
`ProjectPolicySourceIdentity` through both early and full
`DesignLintEvaluationRequest` routes. `ReportSourceIdentityEvidence` keeps that
policy identity beside the project source inventory and netlist identity, and
the final report projects it into the existing manifest and policy fields.
Report validation requires those three serialized fields together, so a report
cannot claim a manifest without identifying the policy bytes selected by it.

Project inspection passes an exact toolchain capture context into typed
evaluation. The evaluator captures the connectivity snapshot from the prepared
source inventory and includes it when constructing the report, so report
validators check source and netlist binding on the first construction. Project
inspection still rechecks the manifest, policy, declared sources, native
netlist evidence, and toolchain after the run. Direct evaluator callers may omit
project-policy provenance when they do not own a project checkout, while callers
that provide it must bind it to the same project ID as the report.

When connector coverage is present, schema 12 keeps its project-manifest digest
paired with the aggregate report identity: if either side supplies the digest,
both sides must supply the same digest, and the report must retain its complete
policy identity. Direct evaluator reports may omit both identities when no
project checkout owns the coverage evidence.

## Data to route into the theme

| Input                     | Producer and owner                  | I²C pull-up use                                                                                      | Absence or mismatch                                                                |
| ------------------------- | ----------------------------------- | ---------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------- |
| Run identity              | Project inspection and native coach | Kept in the report envelope; binds source, native summary, and catalog                               | Missing source or native proof blocks before scanning                              |
| Observed netlist          | Native coach as `NetlistContract`   | Required for local resistor, pin, and net topology                                                   | No ready netlist means no predicate run                                            |
| Project electrical intent | Project-owned electrical contract   | Read by the coverage producer, never inferred by the predicate                                       | Absent/pending/not-applicable remain distinct coverage states                      |
| Pull-up coverage          | `I2cPullupHeuristicCoverage`        | Required typed input at the theme boundary; can suppress a hint only with matching reviewed coverage | Stale source-bound coverage blocks before scanning; `NOT_CONFIGURED` is not a pass |
| Candidate output          | I²C predicate                       | Stable rule ID, subject, message, and exact evidence                                                 | Unknown active rule ID fails catalog validation                                    |

**Decision:** the first theme input is a frozen typed
`I2cPullupSnifferInput` containing `observed: NetlistContract` and
`coverage: I2cPullupHeuristicCoverage`. The coverage field is required at this
boundary; project inspection already produces a status-bearing record. The
predicate does not receive the whole project config, filesystem root, native
runner, or an untyped bag of optional evidence. Source and tool provenance stay
in the run/report envelope and the coverage record rather than being copied
into each rule's inputs.

The existing public `candidates()` and `evaluate()` signatures remain as
compatibility adapters during the pilot. The public candidate adapter
constructs typed theme inputs from its legacy arguments; full evaluation builds
the same required groups from prepared coverage and project policy. Both reach
the same scanner, and the bus group carries independent I²C pull-up and address
records through `BusCandidateInputs`. Each I²C predicate consumes its own
input directly. This step does not add another parameter to either central
signature.

## Evidence and decision rules

- `NOT_CONFIGURED`, `PENDING`, `NOT_APPLICABLE`, `COMPLETE`, `OPEN`, and
  `BLOCKED` are coverage states, not interchangeable Boolean values. Preserve
  the existing predicate behavior for each state during the pilot.
- A `COVERED` decision can occur only in `COMPLETE` or `OPEN` coverage. The
  latter can include both covered and open entries. Evaluation blocks a record
  that combines a covered decision with an unresolved state before the
  decision can suppress a review prompt. Older contradictory records remain
  parseable for diagnosis.
- `COMPLETE` is a positive scan result even when it has no hint entries. The
  producer retains the native netlist hash in that case; evaluation blocks a
  missing or stale hash before accepting the result. Older serialized records
  remain readable, but an unbound `COMPLETE` result cannot authorize a current
  evaluation.
- A covered pull-up or voltage entry must identify the electrical contract by
  path and digest before evaluation can use it. Project inspection reads and
  rechecks those bytes during the run. The lower-level evaluator has no project
  root, so it requires the identity but relies on its caller to verify that
  identity against the current contract.
- The I²C rule remains a review heuristic when no reviewed requirement covers
  it. A project-authored, source-matched requirement may supply coverage; it
  does not turn an inferred net name into a requirement.
- The low-equivalent-resistance scan returns one named observation per
  affected line, with its typed resistor paths and numeric effective
  resistance, plus explicit SDA and SCL pin tuples. All four I²C pull-up
  candidate rules retain their typed source record on `I2cPullupCandidate`.
  `project_i2c_pullup_evidence` is the single owner of the current string-keyed
  report projection; it preserves line order, pins, formatted values, and
  fingerprints. Internal candidate scans import the typed owner directly;
  `bus_heuristics.py` re-exports a small compatibility adapter for the former
  map-shaped low-resistance result.
- `Candidate.evidence` uses the shared immutable `FindingEvidence` wire
  projection used by existing report serialization and fingerprint
  normalization. For I²C pull-up rules,
  the retained typed source record is authoritative and the map is derived.
  Other themes still need this source-to-wire pattern. Changing the public
  evidence shape or fingerprint input requires an explicit versioned migration.
- I²C pull-up, I²C address, and USB data-path projections use the shared
  `CandidateEvidenceProjection` from `design_lint_types.py`. Theme owners still
  control the source-to-field mapping; the shared type freezes the rule ID and
  report fields before they reach the generic candidate boundary.
- `finding_evidence.py` owns the evidence type and defensive freezer shared by
  candidates, design-lint reports, and Findings View. Its mapping contract does
  not establish source freshness or electrical truth. See the
  [cross-capability finding evidence route](FINDING_EVIDENCE_DATA_ROUTING.md)
  for ignore identity and review projection semantics.
- An optional `None` at the compatibility API means legacy callers did not
  provide coverage. Normalize it to an explicit `NOT_CONFIGURED` coverage
  record before entering the new theme service. New theme inputs should not
  use `None` to hide missing, pending, or stale evidence.

## Pilot acceptance

Before and after routing, compare the same fault, valid control, absent
requirement, pending requirement, and stale-hash cases. The candidate tuples,
fingerprints, report JSON, and disposition statuses must retain their current
meaning. Exercise the focused I²C synthetic suite and exact native fixture
lane where available, then the catalog and CLI/MCP parity slices. Keep the
pilot in the I²C theme and its coordinator; avoid unrelated module or report
reorganization.

The typed predicate is an implementation owner, not a thin facade. Apply the
existing focused implementation limit to it; use the stricter facade review
limit for a coordinator whose job is only dispatch. A few lines of typed
routing are not a reason to split a cohesive predicate.

## Pilot comparison

The typed route landed in `6f7d968f`. On 2026-10-29, the pre-pilot
`i2c_pullup_candidates` predicate from `6f7d968f^` was run against the same
inputs as the typed theme predicate. A one-time migration check compared the
complete candidate records, their exact fingerprints, and full report JSON
after substituting each predicate into the same evaluation path. The compared
cases were missing pull-ups, both lines fitted, no configured requirement,
pending requirement, not-applicable requirement, reviewed array requirement,
and stale netlist hash. All seven matched; the stale case remained `BLOCKED`.
The check used the current evaluation path for both runs, so it verifies the
predicate migration and its routing, not unrelated changes between whole
checkouts.

The focused synthetic, CLI/MCP parity, architecture, Ruff, and Pyright checks
also passed for the I²C tranche. Keep the existing rule fixtures as the durable
behavior regressions; the historical comparison was a migration check.

The shared scanner now requires connector, component, control, power, bus,
peer, mapped-coverage, and PCB groups. Continue moving direct callers to the
smallest stable theme records their predicates need; do not replace the group
boundary with a global context of optional scans.

## Evaluation request route

Source-bound project inspection now constructs one `DesignLintEvaluationRequest`
and calls `design_lint_evaluator.evaluate_request`. The public
`evaluate(...)` compatibility function packs its established arguments into
the same request and delegates to that operation. Coverage that belongs to a
shared family travels in `ComponentMapCoverageInputs`, `PeerDesignLintScanInputs`,
`PcbInputCoverageInputs`, or `PcbMappedCoverageInputs`; candidate preparation,
catalog validation, disposition, and report assembly then use the same path.
This migration leaves the report contract and the legacy callable signature
unchanged. The inspection architecture test keeps the old adapter confined to
the public `design_lint.py` facade so new internal callers use the typed route.

The scanner forwards the bus record to its owner, adding only component-peer
findings computed during that scan. It does not reconstruct the record from a
fixed list of fields, so newly added bus evidence is not silently lost between
the typed scanner and the bus coordinator. The shared observed netlist and
reviewed connector scope must still agree at the scanner boundary.
The peer scanner in `design_lint_peer_scan.py` receives one
`PeerCandidateScanInputs` record. It combines
the typed peer group with the shared observed netlist, SPI roster, reviewed
connector scope, and `UsbDataPathCandidateInputs`. That USB-owned immutable
record pairs the authored map with its canonical digest; peer and mapped-path
candidate services receive the same instance. Candidate aggregation computes
the digest through `usb_data_path_models.usb_data_path_map_sha256`, which USB
peer coverage and mapped-topology coverage also use. Candidate and coverage
evidence therefore identify the same serialized map content. Internal
candidate aggregation imports the scanner from its owning module.
`design_lint_peer_candidates.py` retains the multi-argument compatibility
adapter and identity-compatible re-exports for older callers. The record and
peer evidence group are owned by `design_lint_peer_inputs.py`.
Mapped electrical coverage is passed as its own typed group to its coordinator;
the USB and power maps remain explicit shared inputs. Adding a field to either
group does not require rebuilding that group in the central scanner.

## PCB input-geometry coverage route

Signal-path, keepout, RF-antenna, and touch-pad clearance reports now enter
evaluation together as `PcbInputCoverageInputs`, owned by
`design_lint_pcb_geometry_coverage_policy`. The public evaluator remains a
compatibility adapter and packs its existing parameters into this record.
Preparation passes it intact to the policy owner, which binds positive reports
to the current authored map and native board/source identity before the records
reach candidate scanning and report assembly.

At this boundary, `None` means no supplied scan report. The policy owner
resolves that against the authored map: a configured map without a report is
`BLOCKED`, while no map and no report remains `NOT_REQUESTED`. An explicit
`NOT_REQUESTED` or `DISABLED` report cannot stand in for missing configured-map
evidence. This preserves the existing source and absence semantics while
removing four separate optional fields from the central evaluation request.

The mapped checks use a second group, `PcbMappedCoverageInputs`, owned by
`design_lint_pcb_coverage_policy`. It carries differential-pair,
switching-loop, reference-plane, and protection-path reports. Each report
retains its own authored-map digest and coverage status; the policy owner
checks that identity and the retained board/source identity before positive
coverage can reach candidate generation. Missing inputs remain optional at
this boundary so the owner can resolve absence against each check's own map
and mode.

At aggregate report construction, scanned differential-pair and signal-path
coverage are checked again against the report's authoritative `source_hashes`:
their source-inventory fingerprint and project, board, and rules digests must
match. When both reports are present, they must also retain the same native
summary and DRC receipt identity. This second check keeps source provenance
intact after typed preparation; blocked or unrequested records are not promoted
to scanned evidence.

## I²C address candidate route

The other I²C sniffers share the native netlist but have different authority
and absence rules. Their inputs stay distinct at the candidate boundary:

| Consumer                       | Current producer and input                                                                                                                   | Absence or stale meaning                                                                                                                                        |
| ------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Address mismatch and collision | `resolve_component_map_coverage` compares the project policy's `I2cAddressMap` to the native netlist and produces `I2cAddressCoverageReport` | No map is `NOT_REQUESTED`; missing or stale native-netlist or map hash is `BLOCKED`; only complete entries can establish a static-address mismatch or collision |
| Unmapped responder hint        | Native pin-function inventory plus the project policy's address map                                                                          | An absent map still produces a review hint and is named as `not_configured` in candidate evidence; it is not a successful address check                         |
| Peer reference hint            | `scan_i2c_peer_references` derives a native topology scan; component-peer findings prevent duplicate prompts                                 | An empty scan is a valid observed result; incomplete reference evidence remains a review prompt, not a grounding conclusion                                     |

**Decision:** `BLOCKED` and `NOT_REQUESTED` address coverage entries cannot
produce mismatch or collision candidates. A blocked report may retain entries
for diagnosis, but they are not authoritative observations. `INCOMPLETE`
coverage can still contain complete entries whose comparisons are valid;
incomplete entries remain coverage gaps. The unmapped-responder heuristic
continues to emit a review prompt when no map exists, and peer-scan duplicate
suppression remains separate.

If a project map is configured but a supplied address coverage report says
`NOT_REQUESTED`, evaluation changes that report to `BLOCKED` with an explicit
missing-comparison issue. A caller cannot turn a configured authored check into
a pass by providing an empty coverage record.

The address-map scanner already consumes a typed `I2cAddressMap`, a typed
native `NetlistContract`, and the netlist digest. The coverage resolver checks
freshness and absence before candidates run. Candidate aggregation now groups
the observed netlist, project map, and resolved coverage into a frozen
`I2cAddressCandidateInput`, and pairs it with the separately typed pull-up
input in `BusCandidateInputs`. The bus boundary rejects mixed native netlists.
The I²C address theme uses it for map mismatch/collision and unmapped-responder
prompts in their existing order. Missing coverage at the public `candidates()`
compatibility boundary becomes explicit `NOT_REQUESTED`; full evaluation still
normalizes a configured map with that state to `BLOCKED`. The public candidate
and report shapes, fingerprints, and central parameter counts remain stable.

Peer reference scans and pull-up coverage remain separate typed routes; their
different evidence and authority rules do not belong in an all-optional I²C
context. Prepared evaluation now carries these records into the same scanner
without expanding central compatibility signatures.

Address mismatch and collision candidates now retain the source-bound coverage
report with the exact eligible entries. Unmapped-responder candidates retain
the named native responder scan record and the map state used for discovery.
`project_i2c_address_evidence` owns the existing string-keyed report projection;
the candidate constructor verifies its rule ID and fields against that typed
source. `BLOCKED` and `NOT_REQUESTED` reports remain ineligible for mismatch
and collision candidates.

The public `candidates()` adapter retains its named legacy keyword inputs in
`LegacyCandidateArguments` while keeping the Python signature compact. Full
evaluation builds the grouped scanner inputs from
`DesignLintEvaluationPreparation`, whose coverage has already been
source-checked. Continue migrating direct consumers by capability group.
Direct `candidates()` calls remain unverified observations unless the caller
supplies and validates the relevant source identity.

Candidate registration has one shared check: after all theme, native, and
rule-specific candidates are collected, every rule ID must be active in the
packaged catalog before project modes and ignores are applied. This prevents
new extension paths appended outside the compatibility aggregator from
reaching disposition with an unknown rule ID.

Peer-reference coverage has a related boundary. Four protocol rule owners now
attach typed bus, clock, or pair identities to their internal candidates. A
candidate checks that its typed identity and serialized evidence agree at
construction. The shared candidate copies and freezes the established evidence
mapping, so later mutation cannot change either its coverage identity or
fingerprint. `PeerReferenceCandidateKeys` collects typed identities for
coverage; a candidate with the right rule ID but no typed identity fails before
disposition. The public finding evidence and fingerprint stay the same. The
broader extension path should formalize typed theme results rather than adding
metadata fields to the shared candidate type for each new rule.

The candidate aggregation route now represents that split with
`PeerReferenceCandidateBatch`: a group retains its full candidate tuple and a
separate typed peer-reference subset. Protocol scanners produce the batch;
legacy tuple-returning functions delegate to those scanners. The peer-key
collector consumes the typed subset directly, and group construction checks
that peer-rule candidates are neither omitted nor introduced from outside the
group. This removes a generic-candidate downcast from the route without
changing candidate order, coverage identities, serialized evidence, or
fingerprints.

The I²C, SPI, CAN, and RS-485 peer-reference adapters now use typed candidate
subtypes that retain their scan and bus/pair review while deriving
identity-owned wire fields through `project_peer_reference_identity()`.
`PeerReferenceCandidate.from_identity()` remains a compatibility constructor,
but no active peer-reference adapter relies on it. Supplemental evidence is
merged only after identity fields are reserved, so a producer cannot supply
conflicting values. The named `PeerReferenceIdentityProjection` keeps those
fields read-only; the candidate adapter projects them into the established
evidence mapping, which `Candidate` copies and freezes before report
serialization. The source-owning I²C and USB routes also use the shared
`CandidateEvidenceProjection`. The CAN peer-reference route now declares its
stable output keys in `CanPeerReferenceReportFields` and adapts that typed
projection into the unchanged serialized evidence map. Other per-rule evidence
fields still need their own staged migration by theme.

The component-peer identity helper now returns a named
`ComponentPeerPinIdentityContext` instead of a positional tuple containing an
unstructured evidence map. Its typed identity and message fields are the
authoritative internal record; the `evidence` property projects the established
`peer_group_*` and exact-symbol fields into the unchanged finding payload.
Part-ID and exact-symbol cases are covered separately so their authority and
serialized fields remain distinct.

Component-peer assignment checks now enter through
`ComponentPeerCandidateInputs` and return a `ComponentPeerCandidateResult`.
Its `ComponentPeerPinFindingCounts` summary is consumed by the component-peer
coverage owner directly; coverage no longer counts component findings by
scanning the full flattened candidate list. The aggregate scan verifies that
the component-owned counts still match the combined findings, and report
validation independently reconciles those findings with published coverage.
The keyword-based component-peer candidate function remains an adapter for
direct callers.

Mapped-coverage scanning receives `MappedCoverageCandidateInputs` and returns
`MappedCoverageCandidateResult`, which provides USB data-path, power-path, and
power-sequence finding counts. Component scanning receives
`ComponentTopologyCandidateInputs` and returns `ComponentCandidateScanResult`
with the oscillator-path count. Candidate aggregation combines those named
counts as `MappedTopologyFindingCounts`; the aggregate scan checks them against
its combined candidates. The report validator separately checks mapped-check
counts against its complete finding list.

## Peer scan context route

The peer evidence coordinator receives digital-voltage, serial-peer, and
RS-485 project contexts together as `PeerDesignLintScanInputs`. Each context
retains its own authored state and source provenance. An absent context remains
`None` in the request and is normalized by the owner to its existing
`not_configured` context; pending and not-applicable records retain their
distinct states. The observed netlist, netlist digest, connector scope, and
USB data-path map remain explicit coordinator inputs, and the resulting scans
flow into the prepared peer and bus candidate groups.

Candidate assembly is a separate route: it passes
`PeerCandidateScanInputs` to `design_lint_peer_scan.py`. That record keeps
the observed netlist, prepared peer scans, reviewed connector references, SPI
roster, and `UsbDataPathCandidateInputs` together. The USB-owned record binds
the authored map to its canonical digest; peer and mapped-path candidates
consume the same instance.

Full evaluation admits the SPI roster, USB-C port roster, and the serial,
digital-peer-voltage, and RS-485 contexts against
`DesignLintEvaluationRequest.electrical_contract_source_identity` before the
peer scan. A configured context is admitted only when its contract path and
digest both match. An untouched `not_configured` context without a source
receipt stays absent from the report's blocking issues. An active, unbound, or
stale context is downgraded to `pending`, its analysis is withheld, and its
observed path and digest are retained in a report issue alongside the current
identity. The report is `BLOCKED` and gives a refresh action; independent lint
checks still run. Standalone candidate calls remain responsible for their own
source admission.

### RS-485 authored map, observed pair, and report replay

`rs485_peer_reference_context` loads the project's `ElectricalAnalysisContract`
and captures the contract path and digest around the read. Full evaluation
passes that `Rs485PeerReferenceContext` through
`bind_electrical_contract_peer_contexts`; a missing or stale identity withholds
the map as `pending` and records a blocking source issue. The same contract's
`Rs485Analysis` also feeds `rs485_authored_pin_net_assignments` and
`rs485_checks`, keeping authored electrical conformance distinct from the
peer-reference review.

`scan_rs485_peer_references` combines the admitted authored bus/pair endpoint
map with the observed `NetlistContract`. Its `Rs485PeerReferenceScan` retains
the contract path/hash and a digest of the authored analysis. Coverage binds
that scan to the current netlist digest, records per-pair disposition, and
retains typed candidate source rows. `Rs485PeerReferenceCandidate` projects the
stable finding fields; report validation rebuilds those findings from the
retained coverage sources. A split-reference disposition asks reviewers to
check the authored topology; it does not declare that every RS-485 bus must
share a reference or that the board has an electrical fault.

The observed-only open-pin checks use a separate route. They build native
transceiver pin inventories from the current `NetlistContract`, identify one
unassigned pin beside its assigned D/R or A/B mate, and validate the pair with
`Rs485UnconnectedDataPinEvidence.from_pair` or
`Rs485UnconnectedLinePinEvidence.from_pair`. The corresponding typed candidate
factory retains that pair and projects the stable finding fields. These checks
do not consume the authored peer map or turn a one-sided assignment into an
electrical requirement. The route guard keeps each active catalog owner linked
to its fault, valid-control, and metamorphic test modules in
`quality-gates.toml`; coverage freshness still does not prove test execution on
the current dirty checkout.

The serial reference scanner builds its native pin, component, symbol,
footprint, pin-number, and DNP indexes as one `SerialPeerPinIndex` derived from
the supplied `NetlistContract`. The scanner passes named index fields to its
reference-domain and map-matching owners instead of destructuring a six-item
tuple, keeping those correlated observations together for the scan.

Connector alias scans share `complete_connector_footprint_peer_pin_inventory`
and now receive a `ConnectorFootprintPeerPinInventory` with common pin numbers
and each reference's native display-number map. Both mapping levels are
read-only; incomplete or ambiguous inventories still return `None` and cannot
be promoted to a complete comparison.

## External-protection source admission

Evaluation sends the supplied `ExternalProtectionCoverageReport` and the
coach's current netlist digest to `resolve_external_protection_coverage` as
one `ExternalProtectionCoverageRequest`. The owner checks source binding only
for positive scan states. A stale or unavailable digest produces `BLOCKED`
coverage, retains the report's scope, recorded digest, and electrical-contract
identity, and withholds rows from candidate generation. An absent report
remains `NOT_REQUESTED`; an already blocked report retains its existing issue.
The resolver returns the blocked report and binding issue together so report
assembly and early-blocked dispositions use the same result.

## Control-input and I²C pull-up source admission

Control-input bias and I²C pull-up coverage each enter their theme owner with
the coach's current netlist digest in a typed request. Their resolvers preserve
`None` as absent coverage, retain a supplied report unchanged when it is
admissible, and return a blocked report with the original contract and netlist
identity when binding fails. Blocked reports omit candidate-resolution rows;
the caller then creates the existing early blocked evaluation report. The two
owners keep their different validity rules for `COMPLETE`, `OPEN`, pending,
not-applicable, and not-configured coverage.

## Control-input candidate route

| Input or output   | Owner                                                     | Meaning at the theme boundary                                                                                                                                          |
| ----------------- | --------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Observed topology | Native coach's `NetlistContract`                          | Required; the shared scanner rejects a different observation from the bus or control group.                                                                            |
| Bias coverage     | Project context and `resolve_control_input_bias_coverage` | The project electrical contract can cover a bias hint. Missing legacy input remains absent; stale, unbound, or blocked coverage stops full evaluation before scanning. |
| Control result    | `design_lint_control_candidates`                          | `ControlCandidateResult` returns findings and normalized unconnected pin keys. Candidates retain their typed source records.                                           |

The scanner passes `ControlCandidateInputs` directly to the theme and consumes
the named result. The older `control_candidates()` tuple interface remains an
adapter, as do the central compatibility signatures. Full evaluation validates
coverage identity before the theme sees it; a direct caller of either candidate
API must establish source identity itself. Candidate order, evidence,
fingerprints, and serialized reports remain unchanged by this routing change.
The candidate builder keeps `UnconnectedControlInput`, `ControlInputBiasGap`,
and `OpenOutputBiasGap` records on their candidates. The theme-owned
`design_lint_control_candidate_evidence` module projects these sources into the
existing evidence fields and checks that the rule ID and fields stay aligned.
This preserves useful typed scan data internally without changing report
serialization.

Control-input candidate recognition obtains native case-folded pin
assignments from `netlist_pin_assignments.netlist_pin_net_index`. Bootstrap
capacitor recognition receives that same typed index and folds the exact net
values locally to preserve its existing same-device BOOT-to-switch
comparison. Its net-to-pin projection remains local because it represents
that topology's peer relation.

## IC decoupling candidate route

- **Project-authored intent:** `DesignLintPolicy.ic_decoupling_map` carries an
  `IcDecouplingMap` with exact IC identity, power pin and nets, mapped
  capacitors, and minimum nominal capacitance. Those fields are not inferred
  from net names.
- **Observed electrical data:** the native coach's `NetlistContract` supplies
  component identity, pin inventory and type, net assignment, DNP state, and
  capacitor values for comparison.
- **Requirement review:**
  `design_lint_power_decoupling._review_requirement` returns named mapping
  issues and per-capacitor values. Unknown capacitance remains explicit as
  `None`.
- **Candidate:** `ic_decoupling_candidates` retains the existing evidence keys
  and requirement digest. The result reports nominal comparisons and does not
  claim physical adequacy.

The private review result is `_IcDecouplingRequirementReview`, containing
`_IcDecouplingCapacitorValue` records. It replaces a nested tuple whose
positions combined mapping faults with capacitor measurements. Candidate
evidence still projects to the established JSON mapping, so this internal
route does not change the report schema or fingerprint.

## PCB measurement and requirement candidate route

| Input or output             | Owner                                                                                              | Meaning at the candidate boundary                                                                                                                                          |
| --------------------------- | -------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Project maps and policy     | Project-owned contract, normalized by `design_lint_pcb_coverage_policy` and evaluation preparation | A configured but unavailable or mismatched scan is represented by its coverage status and issue; an off rule is disabled, not measured.                                    |
| Native PCB and DRC evidence | Geometry and DRC capture services                                                                  | Coverage records carry the applicable source, receipt, and map identities; the candidate translators do not run native tools.                                              |
| PCB coverage groups         | `PcbCandidateInputs`                                                                               | Each translator receives its typed subgroup. Legacy direct calls may omit coverage; omission alone is not positive coverage.                                               |
| Candidates                  | PCB measurement and requirement translators                                                        | Existing rule IDs, evidence and fingerprints are retained. `COMPLETE`, `INCOMPLETE`, `BLOCKED`, `DISABLED`, and not-requested meanings remain in their respective reports. |

`PcbCandidateInputs` coordinates the PCB route. Its `measurements` group owns
decoupling, protection-path, track-width, reference-plane, and thermal-via
coverage. Its `requirements` group owns switching-loop, differential-pair,
signal-path, keepout, RF antenna, and touch-pad-clearance coverage. The
measurement and requirement translators accept only their corresponding
groups. Component inventory remains a typed report on `PcbCandidateInputs` and
enters `scan_pcb_inventory_candidates`, which routes it to the existing
inventory, board-only-footprint, required-fitted-reference, and pad-net
candidate owners. Project-kind context remains at the coordinator for explicit
thermal-pad scope; authored/native DRC candidates remain there for shared
catalog validation. STM32 pin-map coverage is a sibling field on
`DesignLintCandidateInputs`, routed directly to the STM32 candidate owner.
Thermal-via map and resolved coverage remain paired in
`PcbThermalViaCandidateInputs` within the measurement group.

The existing keyword-based PCB candidate functions remain callable. The new
typed entry points route their corresponding group to those existing translators; they do not
validate file freshness independently. Full project inspection owns source
capture and freshness checks, while prepared evaluation owns map and mode
normalization. Direct callers must establish the evidence identity themselves.

Differential-pair coverage is accepted for a configured, enabled map only
when its retained map digest matches the current authored map. Missing,
disabled, or differently bound coverage becomes `BLOCKED`; scanned coverage
without a current map is also blocked. Project policy can explicitly turn the
rule off, which produces `DISABLED` instead of claiming coverage.
An explicit `off` override takes precedence even when no authored map exists.
The prepared evaluation also checks the retained source-inventory digest and
the project, board, and rules identities against the current coach inventory.
Signal-path coverage uses the same source check and map binding before its
findings are translated. This check covers scanned `COMPLETE` and `INCOMPLETE`
reports; an explicitly disabled rule remains `DISABLED`.
Keepout, RF antenna, and touch-pad geometry coverage follow the same map and
board-source checks. Their reports are normalized by the geometry coverage
policy, which blocks scanned reports without a current map or matching board
identity.
Switching-loop, reference-plane, and protection-path coverage use the shared
board-source identity service and mapped-coverage policy. Scanned reports
reach candidate translation only when both their map digest and board
path/hash match the current authored map and coach source inventory. A scanned
report without its map is blocked; explicit `off` overrides disable the route
even when no map is present.

An incomplete differential-pair requirement finding retains both its typed
entry and the complete source-bound DRC coverage report in
`PcbDifferentialPairCoverageFindingEvidence`. Its constructor requires an
`INCOMPLETE` entry contained in an `INCOMPLETE` report. The PCB-owned projector
preserves the established positive/negative nets, selector, basis, uncovered
constraints, and issues; the candidate's report fields and fingerprint remain
unchanged. This retains the map and native source identities behind the
finding without moving freshness checks out of prepared evaluation.

An incomplete signal-path or skew-bundle finding follows the same source route
through `PcbSignalPathCoverageFindingEvidence`, retaining the exact entry and
complete source-bound report. The typed owner validates report membership and
projects the existing basis, uncovered constraints, issues, and bundle path
IDs. Path and bundle subjects remain selected by the translator; finding order,
report evidence, and fingerprints stay stable.

Switching-loop candidates retain the measured loop entry and complete coverage
report in `PcbSwitchingLoopFindingEvidence`; the projector owns the existing
area, route-edge, return-plane, and measurement-boundary fields. A fully
measured loop still produces a finding when no maximum area was authored, so
the source record preserves both that case and incomplete measurements.
`PcbKeepoutFindingEvidence` and `PcbRfAntennaFindingEvidence` retain their
incomplete named-area or module entry with its complete board-bound report.
Their projectors preserve the existing geometry, layer/restriction, module,
feed, and antenna-clearance fields. Each candidate remains a review prompt for
its owning comparison; map freshness and blocked/disabled handling remain in
coverage policy and evaluation preparation.

Touch-pad clearance findings retain their measured or incomplete entry and
full coverage report in `PcbTouchPadClearanceFindingEvidence`; blocked map
coverage uses a separate `PcbBlockedTouchPadClearanceFindingEvidence` record.
The compatibility service delegates to this typed owner, which preserves the
prior measurement and source-receipt fields and public fingerprint.

Touch-pad clearance candidate construction now belongs to
`design_lint_pcb_touch_pad_clearance_candidate_evidence`. Blocked coverage
retains a separate report-level source record; each incomplete or below-minimum
finding retains its exact entry and complete source report, including board,
snapshot, probe, request, and tool identities. The evidence projections keep
the established sparse blocked fields and per-pad receipt fields. The existing
`pcb_touch_pad_clearance.touch_pad_clearance_violations` function remains a
compatibility adapter, while the PCB requirement translator imports the typed
owner directly.

Decoupling, protection-path, track-width, and reference-plane candidates now
retain their exact coverage entry and source-bound report through
`PcbDecouplingFindingEvidence`, `PcbProtectionPathFindingEvidence`,
`PcbTrackWidthFindingEvidence`, and `PcbReferencePlaneFindingEvidence`.
Theme-owned projectors preserve the existing evidence fields and finding
fingerprints. Their candidate rules keep their distinct qualification:
unbounded complete decoupling coverage remains reviewable; protection-path
findings require incomplete coverage; track-width findings include complete
measurements below the authored minimum; reference-plane findings include
tracks below threshold on every measured reference layer, plus endpoint-via
hole context. Complete controls are filtered before constructing finding
records. Map freshness and blocked/disabled normalization remain in prepared
evaluation.

## Schematic geometry source route

The geometry scanner receives one schematic's bytes, repository path, exact
KiCad version, and native-unconnected pin identities. It binds the report to
the source digest and uses `SchematicSourceDocument` to retain decoded text
with its parsed root span. Wire, junction, and label parsers return named
geometry records with unsupported reasons; the scan coordinator routes those
reasons to the owning rule IDs before assembling `COMPLETE`, `PARTIAL`, or
`UNSUPPORTED` results. Candidate and report schemas remain unchanged.

At evaluation, `resolve_schematic_geometry_coverage` derives the coverage
summary again from the supplied scan, current coach netlist digest, and current
policy modes. It checks the source-tree digest against the scan's file
bindings and compares those bindings with the coach source inventory when
one is available. A precomputed summary that differs from that admitted state
blocks the report; an opted-in rule with no current scan also blocks, even if
a cached summary claims complete coverage. A source-capture failure that is
already blocked retains its specific reason when the policy and netlist still
match. This leaves scan findings, public report fields, and candidate
predicates unchanged.

Aggregate `DesignLintReport` construction repeats the identity check at the
report boundary. Scanned `COMPLETE`, `PARTIAL`, and `UNSUPPORTED` coverage must
match the report's root and child schematic hashes, the canonical tree digest
over unique bound paths, and the report's native netlist digest. Reused sheet
files can appear under distinct hierarchy instances without duplicating their
tree-hash entries. `BLOCKED`, `DISABLED`, and `NOT_REQUESTED` states keep their
existing evidence semantics.

Project inspection receives capture output as `SchematicGeometryScanResult`,
with named `scan` and `coverage` fields. The capture owner keeps a missing scan
paired with its `NOT_REQUESTED`, `DISABLED`, or source-bound `BLOCKED` coverage;
successful scans stay paired with the coverage derived from the same admitted
source snapshot. This internal result does not change report serialization or
the scan/coverage freshness checks.

## USB data-path finding evidence route

`UsbDataPathCandidateInputs` keeps the authored USB map and its canonical digest
together. `usb_data_path_mismatches` compares that map with the admitted native
netlist and returns `UsbDataPathMismatch` records. Each internal
`UsbDataPathCandidate` retains one mismatch and the exact map digest in
`UsbDataPathFindingEvidence`; `project_usb_data_path_evidence` is the only
projection to the existing report fields. The public evidence keys, values,
finding order, and fingerprint inputs remain stable. A missing map still emits
no mapped-path finding, and a finding remains a schematic review prompt rather
than proof of component conduction or PCB continuity.

## CAN termination finding evidence route

`can_buses_without_local_termination` and
`can_buses_with_excessive_local_termination` return the named
`CanTerminationGap` and `CanTerminationExcess` records. The internal
`CanTerminationCandidate` retains that scan record; the CAN-owned
`project_can_termination_evidence` function maps it to the established fields
through the shared `CandidateEvidenceProjection`. The message and evidence
remain a schematic review prompt: visible resistor count does not identify
physical bus endpoints or prove external termination.

### Authored contract and heuristic observation remain separate

The project-authored `ElectricalAnalysisContract.can_termination` is a typed
`CanTerminationAnalysis`. Its pin assignments are checked against the
electrical contract's native pin inventory, and
`ElectricalBusEvaluationRequest` carries that requirement beside
`ElectricalNetlistEvidence`. The observed evidence is admitted only when the
native report is ready and its source hashes match the current declared source
set; `can_termination_checks` then evaluates the authored pins, resistor
references, resistor-array maps, and split-termination requirements against
that observation.

Design lint follows a distinct discovery route. `BusCandidateInputs.observed`
feeds `can_buses_without_local_termination` and
`can_buses_with_excessive_local_termination`; their `CanTerminationGap` and
`CanTerminationExcess` records are retained by `CanTerminationCandidate` and
projected to the existing report evidence. This route does not consume the
authored contract or choose physical bus endpoints. Keep the authored
conformance result and the topology review prompt as separate authorities when
adding CAN sniffers or report consumers.

## CAN peer-assignment finding route

`can_peer_assignment_divergences` returns `CanPeerAssignmentDivergence`
records for complete native CANH/CANL pairs. `CanPeerCandidate` retains each
record, and `project_can_peer_evidence` maps it to the existing report fields.
The candidate builder owns message wording and finding order. Candidate
selection still describes a review prompt: shared pin roles and native net
names do not prove that devices are on one physical bus.

The predicate now reads assignments through the shared read-only,
case-folded `NetlistPinNetIndex`. A pin with no assignment or assignments to
multiple exact net names remains ineligible for a complete CAN pair. The
predicate still owns role qualification and divergence grouping; only the
native pin-to-net lookup has a shared owner.

## Unconnected protocol-pin finding route

The I²C, CAN direction, generic SPI/USB-C/CAN pin, USB 2.0 data, SPI data,
SPI clock, and serial scanners each own their protocol qualification and return
a typed source record. `design_lint_unconnected_interface_candidates` keeps
the existing scan order and message wording, while
`UnconnectedInterfaceCandidate` retains each record and
`project_unconnected_interface_evidence` maps it to the stable rule ID and
report fields. The RS-485 and USB-C SBU translators remain specialized owners.
Full evaluation admits one shared native netlist before these scanners run;
the candidate projection itself does not claim protocol use or PCB routing.

## Signal-pair finding route

The complementary-pin scanner returns `ComplementaryLineGap` records with
positive and negative assignments. Their side maps are read-only and typed,
with named accessors for internal consumers; the former `pins` and `nets`
attributes remain available as compatibility mappings. Name-based pairing
returns `NamedDifferentialPair` records. `SignalPairCandidate` retains either
source, and `project_signal_pair_evidence` owns their existing report fields,
including reviewed alias basis and digest. The scan predicates and their
review-only meaning remain unchanged.

## Generic component peer-pin outlier route

`scan_generic_component_peer_pin_assignment_outliers` returns a
`PeerPinAssignmentOutlier` with peer identity, per-reference assignments, the
strict-majority net, outlier pins, and a shared exact-net anchor. The source
record copies and freezes its assignment map. `GenericPeerPinCandidate`
retains that record, and `project_generic_peer_pin_evidence` owns the existing
report fields; the candidate builder continues to own selection and wording.
Repeated symbol or part identity and a shared anchor remain comparison clues,
not evidence that peer pins must connect.

## Component peer-pin evidence routes

The generic split, named split, partially open, and all-open power-input
findings retain distinct typed variants of their `PeerPinAssignmentOutlier`
scan record. The generic split also retains the exact per-peer native pin
functions used in its evidence. Constructors require the matching electrical
role and assignment state; one component-peer projector preserves the existing
rule-specific fields, including conditional PART_ID identity and open-peer
lists. Peer grouping remains a review heuristic and does not assert that
domains must be connected.

Recognized supply/return divergence retains its `PeerPowerPinAssignmentDivergence`
record. Open power-output, signal-output, signal-input, and bidirectional
findings retain their `PeerPinAssignmentOutlier` plus an explicit native-role
variant; the input rule still filters control pins before candidate creation.
Their projectors preserve the role-specific report fields and peer identity.
The component-peer candidate adapter no longer constructs evidence mappings;
selection and wording remain with the theme service, and projection remains
with its theme-owned evidence module.

## Unconnected component power-pin route

The component pin scanner returns `UnconnectedNamedComponentPin` with the
native pin, function, and closed `supply`/`return` category. Generic power
input and output scans return distinct records with literal `power_in` and
`power_out` roles. `UnconnectedComponentPinCandidate` retains any of these
records, and `project_unconnected_component_pin_evidence` derives the existing
rule ID and report fields, including the optional native pin function. The
component and power translators still own selection and wording; report fields
and fingerprints are unchanged.

## LED topology evidence route

The direct rail-bridge scanner and output-driven LED scanner return distinct
typed records. `LedTopologyCandidate` retains either record, while
`project_led_candidate_evidence` owns both established report projections.
Output-driven findings preserve the reviewed LED role binding and validate its
digest before exposing the existing role fields. Component translation still
owns candidate selection and wording; the report fields and fingerprints remain
unchanged.

## Unconnected connector-pin route

The connector pin scanner returns distinct source records for native or
project-mapped named supply/return pins and generic native `power_in` and
`power_out` pins. `UnconnectedConnectorPinCandidate` retains those records;
`project_unconnected_connector_pin_evidence` owns the existing rule IDs and
wire fields. It preserves project-interface role provenance and omits absent
native pin functions. Connector translation still owns suppression,
deduplication, and wording.

## Repeated and generic connector peer-pin routes

Repeated-function comparisons retain their `SimilarConnectorPinGroup` together
with the observed netlist and reviewed pin-role context used to create the
finding. Generic peer outlier and divergence candidates retain their typed
`ConnectorPeerPinAssignmentOutlier` or
`ConnectorPeerPinAssignmentDivergence` record. Their per-reference assignment
maps are copied and frozen at scan time. The connector evidence owner preserves
the existing role-source, peer-identity, outlier, missing-function, and
reviewed-scope fields; grouping and suppression remain in the connector
translator.

## Connector footprint-peer evidence route

The generic footprint-alias divergence, partially open, and all-open findings
now retain their `ConnectorFootprintPeerPinDivergence`,
`ConnectorFootprintPeerPinOpenOutlier`, or `ConnectorFootprintPeerPinAllOpen`
scan record on `ConnectorFootprintPeerPinCandidate`. The typed records copy
and freeze per-peer assignment maps; the connector-owned projector validates
the assignment state and preserves the existing evidence fields. Candidate
selection and review wording remain in the connector theme service, and the
public report shape is unchanged.

Mapped supply-domain findings retain the exact `NetlistContract`,
`ConnectorCoverageReport`, and ordered `ConnectorMappedPinEvidence` records
through `MappedSupplyDomainsCandidate`. Construction rechecks grouped pins
against current source-matched coverage and preserves the interface-catalog
path and digest. Domain names remain authored classifications; they do not
imply voltage incompatibility.

The scan consumes the `NetlistContract` supplied by its caller. Full evaluation
carries native netlist identity on `DesignLintReport` and
`ConnectorPeerPinHeuristicCoverage`; report validation requires those digests
to match and checks the coverage finding counts. The per-finding source record
does not duplicate that digest, and direct scanner calls do not independently
establish byte identity. These findings remain heuristic similarity reviews
and do not establish that matching connector contacts should be connected.

## BJT and MOSFET terminal-tie route

The six supported BJT collector/emitter, base/emitter, base/collector and
MOSFET drain/source, gate/source, gate/drain predicates now retain a
`ComponentTerminalSameNetEvidence` record on each internal
`ComponentTerminalCandidate`. The source owner validates the rule-to-device
pair and both native net assignments; `project_component_terminal_evidence`
maps the typed pair to the established role-specific pin/net keys and the
existing BJT family or MOSFET channel field. Predicate qualification, message
wording, finding order, report JSON, and fingerprints remain unchanged.

## PCB footprint inventory and population candidate routes

The two per-reference `pcb.schematic_component_inventory` findings now retain
a `PcbInventorySourceEvidence` record containing either the typed missing
placement or footprint-identity comparison and a shared
`PcbComponentInventorySourceReceipt`. The receipt owns the source netlist
digest, board path and digest, native snapshot digest and schema, KiCad
image/version, and probe digest for related PCB comparisons.
`project_pcb_inventory_evidence` owns the existing string-keyed report
projection. The candidate translator still owns finding selection and
wording; rule IDs, evidence fields, report JSON, and fingerprints remain
unchanged.

Per-reference schematic/PCB DNP mismatches use `PcbPopulationMismatchEvidence`
and `project_pcb_population_evidence`. The record includes the same native
receipt and, when present, the paired named-variant export identities. A
blocked named-variant comparison uses a separate
`PcbBlockedVariantPopulationEvidence` record whose constructor requires
`BLOCKED` coverage. `project_named_variant_population_evidence` is also used
by typed value findings that refer to a named variant. Its source owner is
`design_lint_pcb_variant_population_evidence.py`; it returns a
`CandidateEvidenceProjection` for either rule without coupling the two finding
owners. Per-reference value mismatches retain a
`PcbValueMismatchEvidence` record and use
`project_pcb_value_mismatch_evidence`. Blocked value comparisons retain
`PcbBlockedValueComparisonEvidence`, including the inventory state and explicit
`BLOCKED` comparison state. Its projector preserves the prior sparse evidence
shape when the whole inventory is blocked and the full receipt shape when only
the value comparison is blocked. These projectors preserve report fingerprints.

Top-level blocked inventory coverage now uses one
`PcbBlockedComponentInventoryEvidence` source record for both the footprint-
inventory and DNP findings. Its constructor accepts only a `BLOCKED` report;
separate projectors preserve each rule's prior sparse evidence fields, including
the DNP finding's optional snapshot digest. Completed per-reference footprint
and population records remain limited to completed comparisons. None of these
records infer package equivalence, assembly intent, electrical behavior,
physical placement correctness, or actual component population.

Schematic-to-PCB pad-net findings retain a
`PcbPadNetMismatchEvidence` record with the exact typed mismatch and shared
`PcbComponentInventorySourceReceipt`. A blocked comparison uses a separate
`PcbBlockedPadNetComparisonEvidence` record, preserving both the inventory
status and the pad-net comparison's `BLOCKED` state. Their projectors retain the
existing missing-source fallbacks, unconnected/unassigned labels, and public
evidence fields. The receipt's `from_coverage_report` constructor is shared by
the inventory and pad-net translators so optional native identity fields are
copied consistently.

Opt-in board-only footprint findings retain the typed footprint observation
with that same receipt; blocked board-only coverage retains the enclosing
inventory report. Project-required fitted-reference findings retain the exact
authored mismatch, requirement coverage and digest, native receipt, and named-
variant source coverage when applicable. Blocked requirement checks preserve
their enclosing report so the requirement gap and inventory state remain
available together. Both routes use theme-owned projectors for the existing
report fields and fingerprints.

The complete mismatch projection now declares
`PcbRequiredFittedReferenceReportFields`: its required base fields cover the
authored mismatch, map/netlist identities, native board receipt, and probe
identity, while named-variant evidence is an optional pair. The blocked
projection has a separate six-field `PcbBlockedRequiredFittedReferenceReportFields`
contract, preserving empty-value and issue semantics. Explicit serializers
adapt both contracts to the shared frozen evidence map without changing report
keys, values, or variant field ordering.

## Mapped network and protection candidate evidence routes

`RegulatorFeedbackFindingEvidence` and `CrystalNetworkFindingEvidence` retain
the exact non-complete coverage entry object and its configured report,
including the observed netlist digest. The crystal entry freezes its nested
pin-net and capacitance mappings while serializers preserve ordinary mapping
output. `CrystalNetworkEvidenceFields` names the existing 13-field projection.
At report validation, the crystal-specific owner rebuilds each expected
projection from its coverage entry and requires exact evidence equality,
matched one-to-one by oscillator reference. `INCOMPLETE` and `OUT_OF_RANGE`
entries remain review findings; complete entries are filtered before evidence
construction, and blocked or not-requested reports remain ineligible.
Evaluation continues to own policy disposition and source matching.

Regulator-feedback report validation now uses `regulator_feedback_candidates`
and the shared one-to-one projection validator. For complete reports, schema 41
requires saved findings to match the live candidate's rule, subject, message,
complete evidence, and fingerprint; schema 40 and earlier retain their
evidence-only compatibility check. The power report coordinator owns the
schema-aware route, while the regulator validator owns the rule projection.
The schema bump marks a validation-semantics change; no serialized fields,
electrical predicate, disposition, or approval meaning changed. Signal-divider
reports use full candidate replay at schema 42. Schema 43 adds the same replay
contract for RC-filter and crystal-network findings: the theme-owned validators
rebuild candidates from retained coverage entries and compare rule, subject,
message, complete evidence, and fingerprint one-to-one. RC-filter's 17-field
projection and crystal-network's 13-field projection stay owned by their
candidate evidence modules. Schema 42 and earlier keep their evidence-only
compatibility checks. The typed finding context carries the report schema
version to each validator, so the evidence coordinator does not accept a
second, potentially divergent schema input. No serialized fields, electrical
predicates, policy dispositions, or approval meanings changed.

## Power-path and RC-filter candidate evidence routes

`PowerPathFindingEvidence` retains the named `PowerPathMismatch` and the
canonical authored-map digest. `power_path_map_sha256` owns that digest in the
power-path domain and is shared by candidate projection and mapped-topology
coverage preparation. `RcFilterFindingEvidence` retains the exact coverage
entry and configured report, including the source netlist identity. Their
theme-owned projectors preserve existing evidence keys and fingerprints;
source freshness and policy disposition remain in evaluation.

## Digital-peer voltage candidate evidence route

The SPI and serial peer-voltage findings now share `DigitalPeerVoltageCandidate`
and `project_digital_peer_voltage_evidence`. The retained source combines the
grouped native peer review with its `DigitalPeerVoltageLintContext`; the owner
preserves each rule's distinct signal-assignment key, parsed label formatting,
authored-map state, and optional contract path and digest. Candidate order,
rule IDs, subjects, messages, and report fingerprints remain with the existing
theme adapters and evaluation path.

The ten schematic power and supply findings in `design_lint_power_candidates`
now retain typed scan records through `PowerCandidate`. Its projector owns the
existing same-voltage pin map, capacitor-gap fields, conditional source-anchor
state, connector/capacitor fields, repeated-supply pin map, numbered-rail map,
and the two native power-pin role findings. Those pin records retain the exact
observed netlist, native function, and unique assigned net; construction
rechecks fitted state, role classification, connector-return scope, and the
opposing rail label or peer-pin evidence. The shared pin-assignment index and
bounded name recognizers remain their canonical owners. The adapters still own
rule ordering and finding wording; serialized evidence keys and fingerprints
stay unchanged. Map-shaped source records are copied and frozen so their
projection cannot drift after candidate construction.

## External-protection candidate evidence route

`UnreviewedProtectionFindingEvidence` retains an undeclared connector pin and
its coverage report as an applicability prompt. `ProtectionMismatchFindingEvidence`
retains the exact incomplete or stale mapped entry and report. Separate
projectors preserve the existing connector, signal, observed-net, device, and
issue fields for both rule IDs. Coverage binding and blocked-state policy stay
in evaluation preparation.

## Return-domain candidate evidence route

Connector return-role gaps and the numbered or unroled return-net hints now
retain explicit source variants through `ReturnDomainCandidate`. The connector
variant carries its connected-pin coverage and optional return-like net-label
clues; the two net-group variants distinguish numbered siblings from labels
whose pins lack native return roles. Their projector preserves the current
conditional clue field and map-shaped report evidence. Connector pin maps and
typed return-net maps are copied and frozen at their source owners.

The authored connector return-distribution candidate retains its exact
`ConnectorReturnDistributionEntry` together with the enclosing
`ConnectorReturnDistributionCoverageReport`, including its authored-map,
netlist, and interface-catalog identities. A configured report must retain the
authored-map digest even when native netlist evidence is unavailable and the
coverage is `BLOCKED`. When evaluation turns `NOT_REQUESTED` into `BLOCKED`
because a map is configured, it binds that current map digest; stale evidence
keeps the digest of the map it actually inspected. The compatibility
`evaluate()` adapter passes current interface-catalog identity through its
typed legacy-keyword contract, preserving the established public signature
while keeping source identity checks in the typed request.

Its projector preserves the established role-count, pin-assignment, ratio,
basis, and issue fields. All six role maps are copied and frozen, with explicit
serializers preserving ordinary mapping output. Only `COMPLETE` or
`INCOMPLETE` coverage and `OUT_OF_RANGE` or `INCOMPLETE` entries can produce a
finding; blocked and not-requested evidence remain coverage states.

`design_lint_connector_inputs.py` owns `ConnectorCandidateInputs` and the
`ConnectorCandidateScanInputs` request; the shared candidate-input module
retains the old import as a compatibility re-export. The request binds the
observed netlist, its digest, reviewed connector scope, and the complete
connector evidence group. Shared aggregation builds that request and routes it
to `scan_connector_candidate_scan`. The former
`scan_connector_candidate_inputs` argument shape remains as an adapter that
builds the same request. Non-blocked connector coverage and actionable
return-distribution reports must match the current netlist identity before
candidate generation. A blocked return-distribution report may retain its
stale source identity because it produces no candidate. The route keeps report
identity and connector finding counts within the connector owner without
changing finding or report schemas.

At the report boundary, `ConnectorReturnDistributionEvidenceFields` names the
stable 17-field projection. Report validation rebuilds that projection from
each open row in the retained coverage report and requires a one-to-one match
by profile ID and complete evidence mapping. This catches missing or altered
findings while the report-level authored-map, netlist, and interface-catalog
digests retain the source identities. Blocked reports may preserve coverage
without claiming a complete finding list.

## SPI chip-select bias candidate evidence route

SPI chip-select bias findings now retain the exact `SpiChipSelectBiasGap`
returned by the heuristic scan through `SpiBiasCandidate`. Its projection
preserves the existing net, active-low pin, recognized rail, and empty visible
pull-up path fields. Resistance-band and authored array-path interpretation
remain in the SPI scan; the candidate adapter keeps the existing review
wording and order.

Unmapped SPI roster prompts retain the discovered participant and exact
`SpiRosterContext` through `UnmappedSpiParticipantCandidate`. Its projection
preserves the five endpoint fields, roster state, and optional authored
contract path and digest. Candidate wording and state selection remain in the
adapter.

USB-C port coverage prompts retain their exact `UnmappedUsbCPort` and
`UsbCPortRosterContext` through `UsbCPortCandidate`. The projector preserves
the CC pin and assignment fields, roster state, and optional authored contract
path and digest. Connector discovery and review wording remain in the adapter.

USB peer-reference prompts retain the exact `UsbPeerReferenceReview`, its
parent `UsbPeerReferenceScan`, and the authored `UsbDataPathCandidateInputs`
through `UsbPeerReferenceCandidate`. Construction rejects a review detached
from its scan. The projector preserves the bounded data topology, endpoint
reference assignments, policy state, component observations, and optional map
digest. Candidate wording remains in the adapter.

USB pin-versus-net polarity prompts retain the exact normalized
`NetlistContract` and the conflicting pin, function, and net through
`UsbDataPolarityCandidate`. Construction checks those values against the
source netlist and rejects a projection that disagrees with the source record.
The existing alias predicate still decides applicability and the adapter still
owns review wording.

SPI shared-clock reference findings retain their exact bus review and parent
scan through `SpiPeerReferenceCandidate`. The SPI projector combines the
canonical clock identity with endpoint, pin, and reference assignments, adding
incomplete-reference clues only when present. The candidate remains a
`PeerReferenceCandidate` subtype, so coverage reconciliation keeps using the
existing typed clock key.

I²C shared-bus reference findings likewise retain their review and parent scan
through `I2cPeerReferenceCandidate`, while keeping the canonical SDA/SCL
identity used by coverage reconciliation. Its projector preserves participant,
signal-pin, and reference-assignment ordering and emits incomplete-reference
clues only when the scan found them.

CAN shared-pair reference findings retain the exact bus and scan through
`CanPeerReferenceCandidate`, along with the canonical CANH/CANL identity. Its
projection preserves participant, line-assignment, and reference-assignment
ordering and keeps incomplete-reference clues conditional.

Mapped RS-485 reference findings retain the authored-map-bound scan, exact
pair, and canonical bus/pair identity through `Rs485PeerReferenceCandidate`.
The projector preserves the current line, participant, reference-assignment,
and sorted reference-net fields; map provenance remains attached to the typed
source record, and incomplete-reference clues remain conditional.

The one-sided-open I3C finding retains its exact `UnconnectedI3cSignalPin`
through `I3cUnconnectedCandidate`. The projection preserves the pin-keyed empty
assignment, role, channel fallback, and paired pin/function/net fields. Scan
selection and review wording remain in the existing translator.

Same-net findings for supported two-pin components retain the exact
`TwoPinComponentOnSameNet` record through `TwoPinSameNetCandidate`. The
component-kind projector preserves the existing rule ID, passive or component
kind field, net, pin assignments, and any reviewed custom-role evidence. It
rejects kinds owned by separate candidate routes, keeping source ownership
aligned with the component scan.

Transformer winding findings retain the exact normalized `NetlistContract`
through `SupportedTransformerObservation`. Named `TransformerWindingPinGroup`
and `TransformerPinNetAssignment` records replace positional group and
pin-to-net tuples. `TransformerCandidate` validates its report projection
against either the same-winding or cross-winding source record; the existing
predicate owners retain candidate selection and review wording.

Serial-peer coverage and reference-domain findings now retain their typed
source variants through `SerialPeerCandidate`. Unmapped endpoints preserve the
discovered endpoint and its authored roster scope; reference reviews preserve
the exact review and containing scan, and reject a review detached from that
scan. The projection keeps the existing conditional native-link, label-link,
discovery-basis, and contract identity fields. Candidate wording and order
remain in the serial adapter.

Power-sequence mismatch findings retain the exact mismatch and authored map;
cycle findings retain the map's declared-cycle state and observed cycles.
`power_sequence_map_sha256` owns the canonical map digest and is shared by
candidate projection and mapped-coverage preparation. Separate projectors
preserve the existing mismatch and cycle evidence fields. Both rule branches
remain eligible only under their existing source and coverage states.

## STM32 CubeMX candidate evidence route

`Stm32PinMapMismatchFindingEvidence` retains the exact pin mismatch and its
coverage report, with matching map, IOC, and native-netlist identities.
`Stm32UnmappedDeviceFindingEvidence` retains the name-based discovery
observation and its incomplete coverage report. Their shared projector keeps
the existing report fields, while source completeness and rule disposition
remain with coverage and evaluation.

`resolve_stm32_pin_map_coverage` is the admission point for prepared coverage.
It binds evaluated records to both the active native-netlist digest and the
canonical digest of the current authored pin maps, and a separately supplied
current IOC source-hash inventory. The IOC path set must exactly match the
configured pin maps, and each digest must match the IOC digest on the coverage
report. Missing, extra, or changed IOC identities make positive coverage
`BLOCKED`; they cannot be vouched for by the coverage report itself. A
configured map without evaluated coverage is also `BLOCKED`; a current `off`
override becomes `DISABLED`. Stale or internally inconsistent rows are
removed from blocked findings, and their IOC hashes do not enter the current
report source inventory. Project inspection supplies identities from its fresh
IOC scan and rechecks file freshness before returning. Direct evaluation
callers must supply the current identity inventory when they provide positive
prepared coverage. The typed candidate bundle independently checks the
netlist digest, and the STM32 candidate owner emits findings only from
`COMPLETE` or `INCOMPLETE` coverage. The report retains stale source identities
and the blocking issue for diagnosis without treating stale rows as current
findings.

The aggregate `DesignLintReport` boundary repeats the IOC and netlist identity
check through `Stm32ReportEvidenceValidationInput`. Scanned coverage must use
the report's native netlist, and every retained IOC path/digest must match the
report's `source_hashes`. Coverage tied to an authored map must retain at least
one IOC source digest. An `INCOMPLETE` unmapped-device result with no authored
map can remain netlist-bound without IOC hashes. `BLOCKED`, `DISABLED`, and
`NOT_REQUESTED` states keep their existing meaning; retained blocked hashes
remain diagnostic and are not treated as current scan evidence. Unrelated
report source entries are allowed, and the public schema is unchanged.

The resolver returns `Stm32PinMapCoverageResolution`, which keeps the admitted
coverage and merged report-source inventory together as one immutable result.
Preparation and direct callers use named fields instead of relying on the
position of an anonymous `(coverage, source_hashes)` tuple.

## Schematic geometry candidate evidence routes

All 11 schematic geometry routes now retain the exact source scan and finding
in typed candidates. `SchematicPinGeometryCandidate` owns the three
native-unconnected pin/wire proximity rules;
`SchematicWireTopologyCandidate` owns unmarked crossings and T-junctions;
`SchematicLabelEndpointCandidate` owns near-wire label hints;
`SchematicTextGeometryCandidate` owns coincident anchors, text-envelope
overlaps, and text-over-wire overlaps; and
`SchematicSymbolBodyObstructionCandidate` owns text and wire obstructions of
symbol bodies. Each typed source checks that its finding is the same record
held by its `SchematicGeometryScan`. Projections preserve the established
source path and digest, sheet occurrence, coordinates, UUIDs, measured
distances, optional pin-endpoint matches, and KiCad version. The adapter
preserves order while delegating construction; it has no direct
`Candidate(evidence=...)` maps. Common source binding and numeric box/segment
formatting have one owner. Candidate field projection validation keeps the
serialized report fields aligned with each typed record.

## Mapped connector-interface candidate evidence

Nine mapped-interface findings now route through
`MappedInterfacePinFindingEvidence` and `MappedInterfacePinCandidate`. The
source record retains the current `NetlistContract`, `ConnectorCoverageReport`,
exact source-matched `ConnectorMappedPinEvidence`, rule ID, rail-label clue,
and power-contact exclusion scope. Validation keeps each predicate's role,
connection state, generic-function requirement, and single-net clue explicit.
The open signal and shield checks retain their existing behavior when the
overall coverage report is not `COMPLETE`, provided the individual mapping
still source-matches; the other seven findings continue to require complete
coverage. The typed projector preserves the established rule IDs, messages,
subjects, evidence fields, and fingerprints.

## PCB DRC severity candidate evidence

The global severity route now replaces its `(path, digest, severities)` tuple
with `SourceBoundPcbDrcSettings`, which retains the project path, matched source
digest, project kind, KiCad version, and sorted explicit check severities. The
source reader constructs it only after checking the project bytes against the
source inventory both before and after parsing. The settings parser itself
returns `PcbDrcCheckSeverity` records rather than anonymous check/severity
pairs. Each finding carries one typed severity record, its category, and its
catalogued rule ID through
`PcbDrcSeverityFindingEvidence` and `PcbDrcSeverityCandidate`. Validation ties
the check ID to the canonical category inventory and the rule to the configured
severity. The existing KiCad version boundaries remain explicit: core checks
accept the supported `10.*` family, specialized categories require `10.0.*`,
and warning-default checks retain their exact supported-version set. Projection
preserves the established source path, digest, version, check ID, configured
severity, subjects, messages, and fingerprints; the route has no direct
`Candidate(evidence=...)` maps.

## Custom PCB DRC rule candidate evidence

The ignored-rule, excluded-rule, and unresolved text-variable findings now
retain their source through `PcbDruRuleCandidate` or
`PcbDruTextVariableCandidate`. `SourceBoundPcbDruRuleFile` carries the
repository-relative path, verified digest, project kind, KiCad version, and
resolved local read path. The resolved path is used only to read and recheck
the source; projections contain only the existing repository-relative source
identity. Ignored and excluded rule findings retain the canonical parser
record, rule severity, and source file. Text-variable findings retain distinct
project and board source identities and sorted variable names rather than a
dynamically assembled context dictionary.

The source inventory checks, linked-path rejection, byte rechecks, supported
KiCad version boundary for exclusion and variable review, and parser-owned rule
records remain in force. Report field names and ordering, candidate subjects,
messages, and fingerprints are preserved. The text-variable finding still
means only that the audit does not evaluate KiCad substitutions; it does not
claim the resolved rule is faulty or valid.

## Named connector power-alias candidate evidence

All six named power-input and power-output alias findings now retain their
`ConnectorNamedPowerAliasPeer` through
`ConnectorNamedPowerAliasFindingEvidence` and
`ConnectorNamedPowerAliasCandidate`. The evidence record ties the catalog rule
to the native electrical type and finding kind, then validates its exact
assigned/open or distinct-net pin list against the peer assignments. The shared
PART_ID peer scan freezes its assignment mapping, so the retained source cannot
drift after candidate construction. The projector preserves the existing pin
assignment keys, identity basis, PART_ID, peer symbols, pin metadata, optional
peer assignment group, and each finding's supplemental pin list. The six
predicate owners keep their existing selection conditions, rule IDs, subjects,
messages, and ordering.

The broader AST inventory now finds 101 direct `Candidate(evidence=...)`
constructions in production modules across 96 files and 72 in tests across 46
files. Of those, 87 production evidence values and 24 test values are literal
dictionaries. This is a route-triage queue, not a count of confirmed opaque
boundaries. The largest remaining production concentrations tie at two calls
each in `bus_ethernet_pair_labels.py`, `component_repeated_signal_pins.py`,
`connector_peer_pin_all_open.py`, `connector_stateful_contacts.py`, and
`mosfet_gate_connectivity.py`. Review their source records and rule families
before selecting another shared owner.

## Mapped connector contact-sharing candidate evidence

The mapped shield/signal and signal/return findings retain
`MappedConnectorContactSharingFindingEvidence` through
`MappedConnectorContactSharingCandidate`. The source record binds the current
netlist, complete connector coverage, the catalog digest, the selected role
pair, and its mapped pin records. Construction verifies each pin against
current source-matched coverage, rejects unpopulated references and open or
ambiguous pins, and confirms both roles share the recorded native net. The
projector preserves the existing report fields, rule IDs, subjects, messages,
and ordering; predicate selection is unchanged.

The shared source route now leaves 101 direct `Candidate(evidence=...)`
constructions in production modules across 96 files and 72 in tests across 46
files. Literal dictionaries account for 87 production calls and 24 test calls.
The largest remaining production concentrations tie at two calls each in
`bus_ethernet_pair_labels.py`, `component_repeated_signal_pins.py`,
`connector_peer_pin_all_open.py`, `connector_stateful_contacts.py`, and
`mosfet_gate_connectivity.py`.

## Repeated component signal-pin candidate evidence

The divergent-net and unassigned-member findings now retain
`RepeatedSignalPinFindingEvidence` through `RepeatedSignalPinCandidate`. It
binds the current `NetlistContract` to the exact repeated pin group, including
the native function, electrical type, and each pin's net assignments. The
unassigned-member variant also validates its assigned and open pin lists
against that group. The projector preserves the existing evidence keys and
values, rule IDs, subjects, messages, and candidate order.

This route leaves 99 direct `Candidate(evidence=...)` constructions in
production modules across 95 files and 72 in tests across 46 files. Literal
dictionaries account for 87 production calls and 24 test calls. The largest
remaining production concentrations tie at two calls each in
`bus_ethernet_pair_labels.py`, `connector_peer_pin_all_open.py`,
`connector_stateful_contacts.py`, and `mosfet_gate_connectivity.py`.

## Stateful connector contact candidate evidence

Stateful contact-map identity findings retain
`StatefulContactMapMismatchEvidence`; mapped topology findings retain
`StatefulContactTopologyEvidence`. Both retain the project-authored contact
map and exact requirement. Identity findings verify their mismatch details
against the current native component, symbol, value, footprint, PART_ID, and
pin inventory. Topology findings retain the exact contact pair and both pin
net assignments, then verify the derived unassigned, ambiguous, or permanently
bypassed state. The candidate projector preserves the current rule ID, report
fields, subjects, messages, and ordering.

This route leaves 97 direct `Candidate(evidence=...)` constructions in
production modules across 94 files and 72 in tests across 46 files. Literal
dictionaries account for 85 production calls and 24 test calls. The largest
remaining production concentrations tie at two calls each in
`bus_ethernet_pair_labels.py`, `connector_peer_pin_all_open.py`, and
`mosfet_gate_connectivity.py`.

## Ethernet pin-label candidate evidence

The data-pair and management-label findings retain either
`EthernetDataLabelMismatchEvidence` or
`EthernetManagementLabelMismatchEvidence` through
`EthernetLabelMismatchCandidate`. Each source binds the current netlist, exact
pin function and role, assigned native net, and recognized label role. The
shared projector preserves the two existing evidence shapes, rule IDs,
subjects, messages, and predicate ordering. Pair-short suppression remains in
the respective predicate, and the rule catalog now names the evidence and
label-role owners in `implementation_refs`.

This route leaves 95 direct `Candidate(evidence=...)` constructions in
production modules across 93 files and 72 in tests across 46 files. Literal
dictionaries account for 83 production calls and 24 test calls. The largest
remaining production concentrations tie at two calls each in
`connector_peer_pin_all_open.py` and `mosfet_gate_connectivity.py`.

## Generic connector all-open candidate evidence

The exact-symbol and PART_ID branches now retain
`ConnectorAllOpenPeerPinEvidence` through `ConnectorAllOpenPeerPinCandidate`.
The source record keeps the peer identity basis explicit and verifies current
fitted peers, native pin functions and electrical types, all-open assignments,
and shared-anchor contacts against the current `NetlistContract`. The
projector preserves the existing rule ID, report fields, subjects, messages,
and candidate ordering. Predicate selection, reviewed peer scoping, and
PART_ID subsumption are unchanged.

The connector all-open selection passed 80 source, architecture, catalog,
marker, selector, determinism, and CLI/MCP parity tests. Ruff, format,
targeted Pyright, Markdown checks, mdrepo, and `git diff --check` passed. No
exact native KiCad lane was run.

## MOSFET gate candidate evidence

No-peer, source-bias, and direct-drive findings retain distinct source types
through `MosfetGateCandidate`. Each binds a `SupportedMosfetGate` to the
current fitted component, exact supported symbol, complete three-pin
inventory, and unique native gate function through the canonical
`component_mosfet_symbols.mosfet_terminal_role` service. The no-peer variant
verifies the current gate assignment and absence of fitted peers. The
source-bias variant verifies the source terminal, distinct current gate/source
nets, exact fitted gate peers, and absence of a direct resistor recognized by
`resistor_paths.direct_resistors`. The direct-drive variant verifies all D/G/S
roles plus the current output-capable peer pins and types. The projector
preserves existing rule IDs and evidence shapes; predicate behavior, policy
modes, and CLI/MCP mapping are unchanged.

At the MOSFET-gate checkpoint, the AST inventory found 158 direct `Candidate(evidence=...)`
constructions across 132 modules: 86 production calls across 86 modules and
72 test calls across 46 modules. Literal dictionaries account for 76
production calls and 24 test calls. No production module has more than one
direct construction now; the remaining single-call routes still need to be
reviewed by source contract rather than by count alone.

The MOSFET gate selection passed 106 focused source, architecture, catalog,
marker, selector, and CLI/MCP parity tests. Ruff, format, targeted Pyright,
Markdown checks, mdrepo, and `git diff --check` passed. No exact native KiCad
lane was run.

## Footprint-similar connector named-divergence evidence

Named power-input, power-output, signal, and passive footprint-peer divergences retain a
`ConnectorFootprintPeerPinScanSource` with the exact `NetlistContract`, declared
reference scope, and frozen peer-assignment groups. Their shared source owner
checks current peer identity, complete pin inventory, matching native metadata,
per-pin assignments, the selected peer scope, and all common-net anchors. One
projector preserves each rule ID and existing evidence fields. Predicate
selection, findings, messages, and policy behavior are unchanged.

The connector footprint peer, CLI/MCP parity, source, architecture, catalog,
and marker selection passed 251 tests; 26 digest-pinned native cases were
skipped. Ruff, targeted Pyright, format, Markdown, mdrepo, and
`git diff --check` passed. No exact native KiCad lane was run.

## Two-pin same-net source evidence

All two-pin same-net candidates now retain their exact source `NetlistContract`
on `TwoPinComponentOnSameNet`. The shared evidence owner verifies the fitted
component, exact native symbol and value, complete two-pin inventory, single
net assignment for each pin, and any authored custom-role binding before
projecting the existing report fields. LED, buzzer, speaker, battery, motor,
solar-cell, and thermocouple candidates use the same owner as diode, crystal,
fuse, switch, and passive candidates. Rule IDs, messages, predicate selection,
policy behavior, and serialized report fields remain stable.

The focused two-pin source, behavior, catalog, selector, marker, determinism,
and CLI/MCP parity selection passed 235 tests; 26 digest-pinned native cases were skipped.
Ruff, format, targeted Pyright, Rumdl, mdrepo, and `git diff --check` passed.
The parity tests used the separate public `KiCAD-Test` checkout at `ed89536`;
no exact native KiCad lane was run.

The refreshed AST inventory finds 137 direct `Candidate(evidence=...)`
constructions across 111 Python modules: 65 production calls across 65
modules and 72 test calls across 46 modules. Literal dictionaries account for
58 production calls and 24 test calls. This inventory does not classify every
mapping used by typed projectors or other findings.

## BJT base review evidence

BJT base-bias and direct-drive findings retain separate typed source variants
through `BjtBaseCandidate`. Both bind the native symbol, role-mapped base pin,
and assignment to the current `NetlistContract`. Direct-drive evidence also
rechecks the exact fitted output-capable peers and their pin types. Base-bias
evidence rechecks the emitter assignment, fitted base-net peers, absence of a
recognized direct resistor, and the direct-drive exclusion. Their existing
rule IDs, report fields, messages, and selection remain stable. The catalog
preserves the different modes: direct-drive defaults to `review`, while
base-bias defaults to `off`.

The focused BJT source, behavior, catalog, selector, marker, determinism, and
CLI/MCP parity selection passed 80 tests; four digest-pinned native cases were
skipped. Ruff, format, targeted Pyright, and `git diff --check` passed. The
parity test used the separate public `KiCAD-Test` checkout at `ed89536`; no
exact native KiCad lane was run.

## Ethernet open-pair evidence

Ethernet TX/RX data-pair and MDC/MDIO management open-pin findings retain
typed source variants through `EthernetUnconnectedCandidate`. Each source
retains the exact `NetlistContract` and rechecks the fitted IC, complete native
pin inventory, unique complementary roles, open pin, and exact assigned peer
net. The two variants preserve their rule-specific evidence fields; candidate
selection, wording, and default-off policy remain stable.

The focused behavior, source, architecture, catalog, marker, and selector
selection passed 92 tests. Ethernet data CLI/MCP parity passed against the
separate public `KiCAD-Test` checkout at `ed89536`. Ruff, targeted Pyright,
Rumdl, mdrepo, and `git diff --check` passed. No exact native KiCad lane was
run.

## CAN and serial TX-sharing evidence

CAN and serial TX-output-sharing findings now retain `TxOutputSharingGroup`
through `TxOutputSharingCandidate`, alongside the exact source
`NetlistContract`. The typed source re-runs the canonical group service and
rejects a group that no longer matches the current native source. It keeps
each protocol's existing rules for supported references, inventory
requirements, return-like nets, and output-to-output ERC exclusion. The
report projection keeps the existing fields and channel labels; CAN channel
formatting now lives in the shared CAN function owner.

The focused CAN/serial output-sharing, CAN TX/RX, architecture, catalog,
selector, marker, and CLI/MCP parity selection passed 99 tests. Ruff, targeted
Pyright, Rumdl, mdrepo, and `git diff --check` passed. Parity used the separate
public `KiCAD-Test` checkout at `ed89536`; no exact native KiCad lane was run.

## I2C and I3C same-net evidence

I2C and I3C same-net findings retain separate protocol source records through
`TwoWireSameNetCandidate`. Each record binds the exact source `NetlistContract`,
current fitted IC, native SDA/SCL functions, role-pin inventory membership, and
exact shared assignment; the I3C source also keeps the parsed channel. The
projector preserves the distinct I2C and I3C evidence fields and keeps the
existing rule that leaves two native outputs to ERC.

The focused I2C/I3C behavior, source, architecture, determinism, catalog,
marker, selector, and I2C CLI/MCP parity selection passed 89 tests. Ruff,
targeted Pyright, Rumdl, mdrepo, and `git diff --check` passed. No exact native
KiCad lane was run.

## USB-C connector/controller CC same-net evidence

The connector and controller CC same-net rules now share
`UsbCcSameNetCandidate` with distinct source variants. The connector source
retains reviewed connector-reference scope alongside the exact netlist and
rechecks connector identity, native CC roles, role-pin inventory membership,
and exact assignments. The controller source rechecks fitted U/IC identity,
inventory membership for recognized CC pins, exact assignments, and the
existing two-output exclusion. The projection preserves the separate
connector/component fields and current review policies.

The focused source, behavior, architecture, determinism, catalog, marker,
selector, and CLI/MCP parity selection passed 111 tests. Ruff, targeted Pyright,
Rumdl, mdrepo, and `git diff --check` passed. No exact native KiCad lane was
run.

## CAN TX/RX same-net evidence

CAN TX/RX same-net findings retain one `CanTxRxSameNetEvidence` record through
`CanTxRxSameNetCandidate`. The record binds the TX and RX endpoints to the
exact source `NetlistContract`, validates the fitted component, unique roles
within the recognized channel, inventory membership, exact shared assignment,
and current electrical types. The existing output/output exclusion and
rule-specific report fields remain unchanged.

The combined Ethernet and CAN source, behavior, architecture, catalog, marker,
selector, and CLI/MCP parity selection passed 104 tests. Parity used the
separate public `KiCAD-Test` checkout at `ed89536`. Ruff, targeted Pyright,
Rumdl, mdrepo, and `git diff --check` passed. No exact native KiCad lane was
run.

## SPI same-net source evidence

SPI data-role, clock/data, and clock/chip-select same-net findings now share
`SpiSameNetCandidate` with explicit typed variants. Each variant retains the
exact `NetlistContract` and canonical `SpiRoleAssignmentGroup`; construction
rechecks that the role group is current, that each selected role has one
inventoried pin and one net, and that two explicit outputs remain excluded.
The data-role variant keeps its case-insensitive net comparison and preserves
the input-side native net spelling. Each projector emits its existing rule
fields, while predicate ownership, messages, policies, and rule IDs stay
unchanged.

The focused SPI source, behavior, architecture, catalog, marker, selector,
determinism, and CLI/MCP parity selection passed 158 tests. Ruff, format,
targeted Pyright, Rumdl, mdrepo, and `git diff --check` passed. No exact native
KiCad lane was run.

## Named-rail protocol signal source evidence

The CAN controller, I2C, I3C, SPI, serial, Ethernet data, Ethernet management,
USB, RS-485, and USB-C SBU signal-on-named-rail rules now share
`NamedRailSignalCandidate` while retaining protocol-specific typed source
variants. Each source carries a `NamedRailPinSource` bound to its
`NetlistContract`. Validation rechecks the fitted component, exact native
function and inventory, unique rail-like net assignment, and
protocol-specific role/channel or pair identity. RS-485 evidence also
rechecks explicit transceiver identity, while USB-C SBU evidence requires the
current unique SBU1/SBU2 pair and complete pin inventory. USB 2.0 and
SuperSpeed family/side recognition now has one shared owner. Existing
predicate owners, messages, policy modes, and serialized evidence fields stay
stable.

The direct `Candidate(evidence=...)` inventory is now 127 constructions:
55 production calls across 55 modules and 72 test calls across 46 modules.
Literal maps account for 48 production and 24 test calls.

The focused named-rail behavior, source, architecture, catalog, marker, and
selector selection, including RS-485 and USB-C SBU, passed 313 tests. Ruff,
format, targeted Pyright, Rumdl, mdrepo, and `git diff --check` passed. No exact
native KiCad lane was run. The combined regression also found and closed a CAN
TX/RX ambiguity where case-fold duplicate pin-function keys could reach
source construction.

## CAN and RS-485 named-rail line source evidence

CANH/CANL and RS-485 A/B findings retain their complementary line pins through
`NamedRailLineCandidate`, a separate owner from the single-pin signal route.
Each typed source carries a `NamedRailPinSource` bound to its current
`NetlistContract` and revalidates the unique native role pair and complete pin
inventory. The RS-485 variant also rechecks the explicit transceiver identity.
The projectors preserve each rule's existing complementary-pin fields,
identity field, messages, and review policy; malformed or incomplete pairs
remain skipped.

The direct `Candidate(evidence=...)` inventory is now 125 constructions:
53 production calls across 53 modules and 72 test calls across 46 modules.
Literal maps account for 46 production and 24 test calls.

The focused CAN/RS-485 line behavior, source, architecture, catalog, marker,
selector, determinism, and native-gate architecture selection passed 242 tests.
Ruff, format, targeted Pyright, and `git diff --check` passed. No exact native
KiCad lane was run.

## Named connector all-open source evidence

Named power-input, power-output, and signal contacts open across footprint
aliases now use `ConnectorFootprintAllOpenCandidate`. Its typed source retains
the exact `ConnectorFootprintPeerPinScan` and selected
`ConnectorFootprintPeerPinNamedAllOpen` record, then checks that the record
belongs to the scan, every peer remains open, a common anchor exists, and the
contact function and electrical type match the selected rule. Each projector
preserves its existing assignments, open-pin list, symbols, anchor fields,
and optional reviewed peer-group evidence. Predicate selection, wording,
coverage counts, and policy remain unchanged.

The direct `Candidate(evidence=...)` inventory is now 122 constructions:
50 production calls across 50 modules and 72 test calls across 46 modules.
Literal maps account for 43 production and 24 test calls.

The focused named contact behavior, source, architecture, catalog, marker,
selector, and native-gate architecture selection passed 213 tests; the
CLI/MCP parity test passed separately. Ruff, format, targeted Pyright, Rumdl,
mdrepo, and `git diff --check` passed. No exact native KiCad lane was run.

## I2C, CAN, and SPI signal-label role evidence

The I2C, CAN, and SPI label-mismatch adapters now pass typed source variants
through `SignalLabelRoleMismatchCandidate`. Each variant binds the finding to
the current native pin and its unique exact net assignment, and the source
owner rechecks fitted state, native function, parsed pin and net roles, and
the role mismatch. CAN also rechecks the same-symbol opposite-line short
exclusion. SPI label parsing is owned by `spi_participants.py` and reused by
the rule and source validator. Projectors preserve the existing evidence
fields, messages, policies, and rule owners.

The direct `Candidate(evidence=...)` inventory is now 119 constructions:
47 production calls across 47 modules and 72 test calls across 46 modules.
Literal maps account for 40 production and 24 test calls.

The focused I2C/CAN/SPI behavior, source, architecture, catalog, marker,
selector, native-gate architecture, and candidate-scanner parity selection
passed 130 tests. Ruff and targeted Pyright passed. No exact native KiCad lane
was run.

## RS-485 and serial signal-label source evidence

The shared `SignalLabelRoleMismatchCandidate` route now covers RS-485 D/R
pins against explicit UART/USART labels, RS-485 A/B functions against bounded
line labels, and serial TX/RX functions against same-channel UART/USART
labels. The D/R variant retains its exact paired pins and same-channel source
assignments. The A/B variant retains explicit transceiver identity, complete
pin inventory, the complementary native pin, and both distinct assigned
nets. Serial TX/RX evidence rechecks fitted state, exact function and
assignment, complete inventory, and channel. Bounded RS-485 line-label
recognition now belongs to `rs485_line_functions.py`. Existing rule owners,
policy, messages, report fields, and fingerprints remain stable.

The direct `Candidate(evidence=...)` inventory is now 116 constructions:
44 production calls across 44 modules and 72 test calls across 46 modules.
Literal maps account for 37 production and 24 test calls.

The six-rule behavior, typed source, catalog, architecture, marker, selector,
native-gate architecture, and candidate-scanner parity selection passed 146
tests. The RS-485 A/B CLI/MCP parity test passed separately. Ruff, targeted
Pyright, Rumdl, mdrepo, and `git diff --check` passed. No exact native KiCad
lane was run.

## Connector footprint peer metadata evidence

The four connector-footprint metadata rules now project through
`ConnectorFootprintPeerMetadataCandidate`. Its source retains the exact
`NetlistContract`, authored peer grouping, footprint identity group, complete
native pin inventory, target pin, scoped assignment partition, role metadata,
and common-anchor pins. Construction recomputes the current group, scope,
metadata, assignments, and anchors before projection. A typed state selects
one of four separate predicates: complete metadata with split assignments,
complete metadata with partial opens, missing metadata with split assignments,
or missing metadata with partial opens. The rule-specific evidence keys,
missing-value formatting, peer-symbol field names, part-ID basis, messages,
and policies remain unchanged.

The direct `Candidate(evidence=...)` inventory is now 112 constructions:
40 production calls across 40 modules and 72 test calls across 46 modules.
Literal maps account for 33 production and 24 test calls.

The four rule behavior, typed-source, catalog, architecture, marker, selector,
native-gate architecture, and candidate-scanner parity selection passed 182
tests, including the rules' embedded CLI/MCP parity cases. Ruff and targeted
Pyright passed. No exact native KiCad lane was run.

## Unreviewed connector peer-scope evidence

The unreviewed peer-scope rule now constructs
`ConnectorUnanchoredPeerScopeEvidence` from its current peer scan, observed
netlist, complete connector coverage, and one alias cohort. The source owner
rechecks the scan/netlist identity, current fitted alias group, complete
inventory and matching native pin metadata, exact one-net assignments, absence
of common anchors, and source-matched complete interface maps without a
peer-assignment group. It projects the established finding evidence, including
catalog and inventory review identifiers, through
`ConnectorUnanchoredPeerScopeCandidate`; the rule ID, message, policy, and
serialized evidence fields stay stable. The peer scan and source validators
use `netlist_pin_assignments.netlist_pin_net_index` for the shared immutable
case-folded pin-to-exact-net index. The connector-owned assignment projector
retains its deterministic ordering contract without rebuilding the index.

The focused connector scope, peer metadata, named-divergence, typed-source,
architecture, marker, selector, catalog, active-rule reachability, and
public-template CLI/MCP parity selection passed 162 tests. Ruff, targeted
Pyright, Rumdl, mdrepo, and `git diff --check` passed. No exact native KiCad
lane was run. The reviewed-assignment route is documented below.

## Unanchored connector coverage-missing evidence

The incomplete-coverage variant now projects through
`ConnectorUnanchoredCoverageEvidence` and
`ConnectorUnanchoredCoverageCandidate`. The source retains the current native
peer scan, optional connector coverage report, and one cohort of split or
partially open generic contacts. Shared validation checks that the contact
records belong to the current scan, the fitted alias identity and complete
pin inventory still match, native function and electrical metadata remain
complete and equal, assignments still match the current netlist, and no
common-net anchor or authored peer-assignment scope has appeared.

Absent and incomplete coverage remain reviewable under the rule's existing
disposition policy; stale and not-applicable entries suppress the prompt.
Entries marked covered must still have exact source-matched pin maps. The
projection preserves the published evidence keys and coverage statuses. The
rule catalog references the adapter, typed source/candidate, projection,
coverage policy, and shared current-source validator. The new owner modules
are guarded by the connector architecture suite.

The cross-module connector coverage index uses the named
`ConnectorCoverageReferenceKey`; `connector_coverage_reference_key` owns the
case-folding used to build and query it. Coverage records retain their authored
reference spelling, while lookups are case-insensitive. This makes the
normalized key contract explicit without changing report JSON or coverage
semantics.

The coverage and scope routes, peer metadata and named-divergence regressions,
catalog, marker, selector, and architecture selection passed 278 tests. The
peer assignment regressions passed 14 tests; two exact native-fixture cases
were skipped. Ruff, format, targeted Pyright, JSON parsing, Rumdl, mdrepo, and
`git diff --check` passed. No exact native KiCad lane was run. The reviewed
assignment route is documented below.

## Reviewed unanchored connector assignment evidence

The reviewed assignment adapter now routes through
`ConnectorUnanchoredAssignmentEvidence` and
`ConnectorUnanchoredAssignmentCandidate`. The source retains the exact peer
scan and `ConnectorCoverageReport`. Before projection, it recomputes the
source-matched peer groups from that report, checks that the scan and each
divergence retain the current group and review basis, and revalidates native
identity, complete pin inventory, native metadata, exact net assignments, and
absence of common anchors. The candidate preserves the existing evidence
keys, message, subject, and rule owner. The adapter no longer creates a raw
`Candidate(evidence=...)` for this rule.

The combined reviewed-assignment, unreviewed-scope, coverage-missing, connector
peer metadata, named-divergence, catalog, marker, selector, and architecture
selection passed 298 tests; two native-fixture tests were skipped. Ruff,
format, targeted Pyright, and adjacent connector quality checks passed. No
exact native KiCad lane was run.

At this checkpoint, an AST inventory of direct `Candidate(evidence=...)`
construction finds 109 calls: 37 production calls across 37 modules and 72
test calls across 46 modules. The calls contain 32 production and 24 test
literal evidence maps. This inventory covers direct `Candidate` calls only;
it does not measure other dictionary-shaped interfaces.

## Named connector open-peer evidence

The six named-open connector rules now route through
`ConnectorNamedOpenEvidence` and `ConnectorNamedOpenCandidate`. The typed
source retains the exact peer scan, optional coverage report, open-contact
record, and rule ID. Before projection, it recomputes source-matched peer
groups, rebuilds the scan from the observed netlist and declared references,
and confirms the record still belongs to both scans and matches the selected
electrical role, open pins, and common-anchor scope. The shared peer-group
normalizer is owned by `connector_coverage.py` and is also used by the reviewed
assignment route.

The six adapters preserve their current subjects, messages, rule owners, and
serialized evidence fields. The rule catalog points to the typed owner,
projection, source-group validator and normalizer, scanner, and adapter. The
connector architecture suite guards the new owner's size and checks every
catalog route.

The named-open and adjacent connector behavior, typed-source, architecture,
catalog, marker, selector, CLI/MCP parity, and peer parity selection passed
111 tests. The AST inventory now finds 108 direct `Candidate(evidence=...)`
calls: 36 production calls across 36 modules and 72 test calls across 46
modules. Literal maps account for 31 production and 24 test calls. This
inventory covers direct `Candidate` calls only; it does not measure other
dictionary-shaped interfaces. No exact native KiCad lane was run.

## Generic component peer open evidence

The generic component all-open and mixed-open rules now retain
`GenericComponentPeerOpenScanEvidence` and
`GenericComponentPeerOpenEvidence`. The scan source binds the observed
`NetlistContract`, the exact peer scan, declared connector references, and
rule ID. It rebuilds the rule-specific scan once for the batch; each selected
outlier must belong to that scan and still satisfy the rule's all-open or
same-net mixed-open conditions before projection.

The all-open and mixed-open adapters preserve their existing subjects,
messages, rule owners, evidence keys, and field order. The catalog references
the typed scan and candidate, current-scan validation, semantic validation,
and projection. Component and evidence marker registries include the source
and architecture suites.

The source, behavior, candidate scanner, coverage, architecture, catalog,
marker, selector, determinism, and CLI/MCP parity selection passed 150 tests;
two native fixture tests were skipped. The AST inventory now finds 106 direct
`Candidate(evidence=...)` calls: 34 production calls across 34 modules and 72
test calls across 46 modules. Literal maps account for 29 production and 24
test calls. This inventory covers direct `Candidate` calls only; it does not
measure other dictionary-shaped interfaces. No exact native KiCad lane was
run.

## Native power-pin role evidence

The named power-pin/net-role conflict and named supply pin/negative rail rules
now retain `NamedPowerPinNetRoleConflictEvidence` or
`NamedSupplyPinNegativeRailEvidence` through the existing `PowerCandidate`
projector. Each source binds one native pin function to its exact unique net
assignment and checks fitted state. The role-conflict source also validates
connector-return scope and freezes the bounded opposing label or peer-pin
clues. Both rule adapters still select findings and preserve their existing
order, wording, evidence fields, and fingerprints. The catalog now names the
typed source, projection, and shared assignment index.

The two rule suites, source projection, architecture, catalog, marker, and CLI
and MCP parity tests passed 122 tests. Ruff, targeted Pyright, Rumdl, mdrepo,
JSON parsing, and `git diff --check` passed. No exact native KiCad lane was
run. The AST census now finds 104 direct `Candidate(evidence=...)` calls: 32
production calls across 32 modules and 72 test calls across 46 modules;
literal maps account for 27 production and 24 test calls. This census still
does not measure other dictionary-shaped interfaces.

## Authored power-map candidate evidence

The project-authored IC decoupling and regulator required-passive findings
now also retain typed sources through `PowerCandidate`. The IC decoupling
source keeps the complete authored map, exact requirement, native netlist,
reviewed topology issues, and parsed nominal capacitor values; construction
recomputes the review, total, minimum, and map digest. The regulator source
keeps its authored topology map, exact mismatch, and netlist; construction
reruns the topology comparison. Their projector preserves the existing
serialized evidence fields, including conditional capacitance totals and the
sorted component list. The rule adapters remain responsible for selection,
message wording, and order.

The local decoupling, regulator, power-role, source, architecture, catalog,
marker, rule-selector, regulator CLI/MCP, and power-role CLI/MCP selection
passed 151 tests. The IC decoupling CLI/MCP parity test could not start because
this checkout has no `KICAD_TEMPLATE_ROOT` configured. Ruff, targeted Pyright,
Rumdl, mdrepo, JSON parsing, and `git diff --check` passed; no exact native
KiCad lane ran. The updated AST census now finds 102 direct
`Candidate(evidence=...)` calls: 30 production calls across 30 modules and 72
test calls across 46 modules; literal maps account for 26 production and 24
test calls. Other dictionary-shaped interfaces remain outside this narrow
census.

## Component named-rail terminal-order evidence

The BJT collector/emitter and MOSFET drain/source rail-order scanners now
project through `ComponentTerminalOrderCandidate` with distinct
`BjtTerminalOrderEvidence` and `MosfetTerminalOrderEvidence` source records.
Each record retains the observed netlist, exact fitted symbol and pin roles,
unique native pin-to-net occurrences, and recomputed named-rail potentials.
Construction rejects stale assignments, changed rail evidence, unsupported
roles, and a repaired conventional order. The existing rule owners still
select candidates and supply the same subjects and messages; the projection
keeps the current serialized evidence fields. Both rules now reference the
typed source, projection, and shared source-order-preserving pin assignment
index in the catalog.

The terminal-order source, BJT and MOSFET rule regressions, pin-assignment
index, catalog, and architecture checks passed 125 tests. Catalog, marker,
collection, selector, backlog, and power-pin CLI/MCP parity checks passed 56
more. Ruff and formatting passed; targeted Pyright reported zero errors,
warnings, or information messages. JSON parsing, Rumdl, mdrepo, and
`git diff --check` passed. No native KiCad lane ran. The IC decoupling
CLI/MCP parity lane remains unavailable because `KICAD_TEMPLATE_ROOT` is not
configured.

The refreshed direct-candidate census finds 100 `Candidate(evidence=...)`
calls: 28 production calls across 28 modules and 72 test calls across 46
modules. Literal maps account for 26 production and 24 test calls. This
census covers direct `Candidate` construction only; other dictionary-shaped
interfaces remain outside it. The adjacent diode and polarized-capacitor
routes are completed in the next entry.

## Diode and polarized-capacitor named-rail evidence

The diode A/K and polarized-capacitor pin 1/2 rules now retain separate
`DiodeRailOrientationEvidence` and
`PolarizedCapacitorRailOrientationEvidence` records through
`ComponentPolarityCandidate`. Their symbol services return named terminal
number records and validate the supported identities, native role metadata,
and complete inventories. Both sources use the shared
`NamedRailTerminalEvidence` and validator, which recompute the exact pin
assignment and current named-rail potential while preserving each scanner's
existing evidence spelling. Rule owners still control selection, subjects,
and messages; serialized evidence keys and fingerprints remain unchanged.

The source, diode and capacitor rule suites, BJT/MOSFET source regressions,
pin-assignment helper, and catalog selection passed 95 tests. The catalog,
marker, collection, selector, reachability, and architecture slice passed 58;
component determinism passed 11. Ruff and formatting passed, targeted Pyright
reported zero diagnostics, and JSON parsing, Rumdl, and mdrepo passed. No exact
native KiCad or CLI/MCP parity lane ran; `KICAD_TEMPLATE_ROOT` is not set in
this checkout.

The refreshed direct-candidate census finds 98 calls: 26 production calls
across 26 modules and 72 test calls across 46 modules. Literal maps account
for 24 production and 24 test calls. This census covers direct `Candidate`
construction only; the remaining mapping-shaped interfaces still require a
separate source-bound inventory.

## Connector comparison-scope route

Connector peer, return, and supply comparisons now carry a
`ConnectorComparisonScope` record with named `group` and `basis` fields. The
reference-keyed index remains a map because lookups are by connector
reference; the map values no longer encode two meanings in positional tuples.
Source-matched coverage creates read-only scope maps only for complete maps
whose pin evidence still matches the current netlist. Case-insensitive index
normalization rejects duplicate references.

The public `connector_pins` facade converts its supported legacy tuple-valued
scope inputs into these records before calling the owning services. Internal
candidate and coverage code imports the typed owners directly, so the legacy
shape does not continue through the scan route.

At the scanner boundary, a missing or incomplete scope still produces one
unscoped partition for all participating assignments. It cannot partially
partition the peers and accidentally suppress a finding. The return/supply
singleton review consumes the same named scope fields. This is comparison
scope evidence only: it does not establish a required shared net, continuity,
or electrical isolation. Candidate evidence serialization and fingerprints
remain unchanged.

## Typed connector pin evidence map (2026-11-05)

`netlist_pin_net_index` already exposes the named `NetlistPinNetIndex`
read-only contract: case-folded `reference.pin` keys map to `frozenset`
collections containing the exact native net names. Its 23 production consumer
modules use lookup/iteration only. This corrects the earlier backlog note that
described the published result as mutable.

The occurrence-preserving `netlist_pin_net_assignments` projection now uses
`NetlistPinNetAssignmentsByPin`. It returns a read-only mapping whose
case-folded pin keys map to tuples retaining duplicate native assignments and
source iteration order. Its five production consumers use lookup/iteration
only; `netlist_pin_net_index` derives its set-valued view from this owner.

`source_matched_connector_pin_evidence` now exposes
`ConnectorMappedPinEvidenceByComponentPin`, owned by
`connector_coverage_models.py`. The key type is `Reference`, and each key
retains the exact native `reference.pin` spelling. The producer returns a
`MappingProxyType` for populated and empty results; the frozen
`ConnectorMappedPinEvidence` values retain their existing source-match checks.
Fifteen production consumer modules make 23 direct calls, and the caller audit
found no mutation of the returned maps. Consumers import the named contract
from its theme-owned model module. Lookup behavior, coverage requirements, and
serialized evidence/fingerprints are unchanged.

The focused connector-map, mapped-interface, peer-compatibility, and
architecture slice passed 98 tests with one skipped case. Ruff, formatting,
and targeted Pyright passed. No native KiCad lane ran. Continue the API census
with other mutable mapping routes; do not infer that all such routes are
complete from this checkpoint.

## Component pin-function index route (2026-11-05)

`NetlistContract.pin_functions` remains the source observation. The
component-owned `native_pin_function_index` derives a case-folded pin-key map
with trimmed native function text; `normalized_pin_function_index` derives
the same keys with case-folded function text. Both use the named
`ComponentPinFunctionIndex` contract and return read-only mappings, including
when no function data is present.

The BJT and MOSFET terminal-order scanners and their source-evidence validator
consume these views by lookup or pass them to role/potential checks. The audit
found no consumer mutation. These indexes are derived lookup aids, not source
evidence: terminal evidence continues retaining the exact observed
`NetlistContract`, and validation recomputes the current roles and potentials.
No serialized candidate fields, fingerprints, selection behavior, or report
wording change.

The focused terminal-order and component-polarity selection passed 12 tests;
13 unrelated or marker-excluded cases were deselected. Ruff, targeted Pyright,
Rumdl, and `git diff --check` passed. Alphus runtime-types, Python-style,
Pydantic-practices, and input-contracts report scans found no findings in the
four route modules. No exact native KiCad lane ran.

## Component symbol role-number route (2026-11-05)

The exact BJT and MOSFET symbol services now return `BjtPinRoleNumbers` and
`MosfetPinRoleNumbers` frozen records instead of `dict[str, str]`. Their
fields name the supported roles directly (`base`, `collector`, `emitter`;
`drain`, `gate`, `source`). The service owners still require the exact
supported symbol identity, a complete three-number inventory, and one
unambiguous native function for every required role; unsupported or incomplete
inputs still return `None`.

The import-aware audit found 13 consumers across eight modules (seven BJT and
six MOSFET calls); consumers read fields and do not mutate results. The role
records are derived lookup results, not source evidence. Candidate evidence
continues retaining the observed `NetlistContract` and recomputes symbol roles
against it. Rule selection, source checks, serialized evidence, and report
wording remain unchanged.

The BJT/MOSFET rule, source-evidence, and architecture selection passed 195
tests; 20 native or marker-excluded cases were deselected. Ruff and targeted
Pyright passed. Alphus runtime-types, Python-style, Pydantic-practices, and
input-contracts scans reported no findings in the 11 changed production files.
No exact native KiCad lane ran.

The combined connector/component mapping and role-record selection passed 265
tests with one skipped case. Ruff check/format, targeted Pyright, and
`git diff --check` passed. No exact native KiCad lane ran.

## USB case-folded netlist index route (2026-11-05)

`NetlistContract` retains exact source keys and accepts distinct spellings such
as `U1` and `u1`. The USB peer route now uses the shared
`casefolded_unique_index` owner in `casefold_mapping_lookup.py`. It returns an
immutable mapping of normalized keys and excludes every key with more than one
case-folded source match, so a lookup cannot select a value based on input
order. The four USB peer consumers use this owner directly across 25 calls;
the audit found no mutation of any returned index.

These indexes remain derived lookups, not source evidence. USB candidate
evidence continues to retain its existing scan and authored map; endpoint
recognition fails closed when a required component symbol becomes ambiguous.
The netlist contract and serialized candidate evidence are unchanged.

The focused case-fold tests, USB peer regressions, and architecture guards
passed 146 tests, with two deselected cases. Ruff and targeted Pyright passed.
The six Alphus profiles retained their current totals and reported no findings
in the five route modules. The 1,500-line `hwrepo` file-size candidate and
scoped test-quality candidate both returned zero findings. No exact native
KiCad lane ran. Continue the SA-01 inventory with other returned maps, keeping
local accumulation dictionaries out of the shared-route count.

## Resistor-path map route (2026-11-05)

`visible_resistor_pullups` and `visible_resistor_paths` now return the named
`VisibleResistorPathsByNet` contract: an immutable mapping from exact net names
to sorted tuples of `VisibleResistorPath` records. The import-aware audit found
nine external calls across six production consumers; each performs lookup or
iteration, with no mutation of the returned result.

These maps remain derived resistor-path views, not source evidence. The
underlying `NetlistContract`, discovered paths, numeric resistance, and lint
evidence are unchanged. No serialized candidate or report fields changed.

The focused resistor, I²C, SPI, open-drain, control-input, USB, and architecture
selection passed 216 tests. Ruff and targeted Pyright passed. The fresh
runtime-types, Python-style, Pydantic, and input-contract scans found no
findings in the changed route modules. The architecture profile still reports
low-confidence source-family prompts that can mention themed modules; they do
not establish ownership or call for a split. No exact native KiCad lane ran.
Continue SA-01 with another import-aware returned-map audit, keeping local
accumulators out of the shared-route count.

## Cross-probe board-anchor index route (2026-11-05)

`board_footprint_anchors` now returns the named
`BoardFootprintAnchorsByCasefoldedReference` contract. Its read-only mapping
groups all placements under a case-folded reference key and retains the native
reference spelling and source order in each frozen `BoardFootprintAnchor`.
Case-only collisions therefore remain a multi-anchor result and cannot become
a unique board location.

The import-aware audit found one production consumer in `cross_probe.py`; it
only reads the index. The index is a derived lookup, not source evidence:
`cross_probe.py` verifies the board bytes against the current source hash, and
the resulting `CrossProbeReport` retains that source-hash inventory. No
serialized report or marker behavior changed.

The focused parser and cross-probe consumer selection passed three tests using
the separate public template checkout. Ruff and targeted Pyright passed. The
fresh Alphus scan found no runtime-type, Python-style, Pydantic, or
input-contract findings in the changed route; its provisional complexity scan
still flags `build_cross_probe` for responsibility review. No native KiCad tool
ran.

The optional variant route now also exposes read-only maps in its frozen
`VariantObservation`: artifact paths to validated digests, case-folded
references to parsed schematic components, case-folded references to exact
native names, and the full-board reference index. Construction copies every
map before wrapping it, so caller-owned dictionaries cannot mutate an
observation after validation. The cross-probe operation reads these maps and
revalidates the retained variant evidence before export. Variant evidence
hashes still project into the existing report field; report schema and source
binding are unchanged.

The complete cross-probe and named-variant selection passed 15 tests against
the separate public template checkout. Ruff and targeted Pyright passed. The
scoped Alphus profiles retain their existing totals; the complexity candidate
continues to identify `build_cross_probe` for an ownership review.

### Typed cross-probe request and receipt admission

`CrossProbeBuildRequest` now carries the project identifier, selected parts
receipt, findings receipt, output path, and optional named variant into
`build_cross_probe_request`. The positional `build_cross_probe` function stays
as a compatibility adapter. CLI, MCP, and variant-review composition now build
the same request model and call the typed operation.

`cross_probe_admission.py` owns receipt selection and validation. It admits
only parts and findings that match the selected project and current source
hashes, binds the native summary and optional variant, verifies each retained
drawing, and returns a frozen envelope containing the exact accepted records
and bytes. The operation rechecks that envelope before and after preparing the
HTML view so source or receipt changes abort publication. Anchor capture,
reconciliation, report assembly, and publication remain coordinated by
`cross_probe.py`; no new publication owner is implied by this extraction.

Ruff and targeted Pyright pass for the changed production modules. The
stable current-head Alphus re-sniff found no findings in the changed route
modules across runtime-types, Python-style, Pydantic, input-contracts,
complexity, and shared-utilities. No native KiCad lane is part of this slice.

## Schematic source-tree route (2026-11-05)

The hierarchical schematic reader now returns a VerifiedSchematicSourceTree.
Each SchematicSourceFile retains its repository path, verified SHA-256 digest,
and exact bytes together; model validation checks the digest against those
bytes. The tree also retains the root path and project directory used for
sheet resolution and exposes read-only path-to-file, path-to-bytes, and
path-to-digest projections.

The schematic coverage scanner and findings-view sheet binder now consume
those projections. Schematic instance bindings take the verified tree itself
and reuse each retained digest instead of hashing the payload again. The public
scanner API, serialized finding fields, and source-tree fingerprint remain
unchanged.

The focused source-tree, findings-view, inventory, architecture, and synthetic
open-drain lane selection passed 35 tests with 2 skipped. Ruff and targeted
Pyright passed. No exact native KiCad lane ran. The fresh Alphus scan found no
new finding in this route; see the current record in ALPHUS_QUALITY_GATES.md.
Continue SA-01 with the electrical input-binding map audit, keeping source
admission records distinct from local accumulation dictionaries.

## Electrical input-binding route (2026-11-05)

Electrical input admission now returns BoundElectricalInputs, a frozen record
of path-and-digest entries with explicit roles for design sources, the project
manifest, project checks, electrical requirements, and simulation models.
Repeated paths retain all applicable roles and must resolve to one digest.
Read-only projections expose the complete input hash inventory and the
design-source and simulation-model subsets.

The analyzer uses the source-only projection for native-netlist admission and
simulation requests. End-of-run validation compares the same complete
path-to-digest mapping as before. Saved electrical reports still serialize
input_sha256 with its existing JSON shape, and the evidence verifier continues
to compare that saved map against current inputs. The setup-time
ElectricalInputInventory remains separate: it is an unreviewed capture receipt
and does not include manifest, checks, or requirements as a current-run
admission record.

The electrical evidence, report-owner, CLI/MCP parity, I2C parity, PCB return
parity, and simulator parity selection passed 44 tests and 14 subtests. Ruff
and targeted Pyright passed. No exact native KiCad lane ran.

## Setup and source-state inventory maps (2026-11-05)

The setup-time `ElectricalInputInventory` route is now closed. Its
`source_sha256` and `model_sha256` fields are read-only after validation, while
the shared CLI/MCP service continues to serialize ordinary JSON mappings. This
unreviewed capture receipt remains distinct from the current-run
`BoundElectricalInputs`, which also admits the manifest, checks, and
requirements files.

`SourceState.files_sha256` is also read-only in memory and retains its normal
mapping shape when nested inside static-pipeline and electrical reports. Its
model remains owned by `source_state_models.py`; `models.py` keeps the same
identity-compatible public export. A named Pydantic serializer converts the
immutable mapping at the serialization boundary, avoiding a warning without
changing the report contract.

The focused source-state and electrical setup selection passed 31 tests and 15
subtests with warnings treated as errors. Project Pyright, Ruff, formatting,
and `git diff --check` passed. The three `ElectricalAnalysisReport` indexes
(`input_sha256`, `artifacts_sha256`, and `commands`) have since been traced
through their producer, verifier, release/readiness consumers, and shared
CLI/MCP operation. They are copied and frozen on the report while retaining
their existing JSON objects. The focused implementation and verification are
documented in `ELECTRICAL_ANALYSIS_DATA_ROUTING.md` and the architecture
backlog. Continue the SA-01 inventory with cross-module returns that still
expose an untyped mapping; exclude local accumulation dictionaries.

## Catalog-to-surface route audit: mapped connector supply domains

The active catalog entry for `connector.mapped_supply_domains_share_net`
declares `connectors` as its theme and
`design_lint_connectors_supply_domains.py#mapped_supply_domains_shared_net_candidates`
as its implementation owner. That predicate receives the observed
`NetlistContract` and source-matched `ConnectorCoverageReport`, then emits a
typed candidate whose `MappedSupplyDomainsFindingEvidence` retains both source
records and the exact shared-net assignments. It treats distinct authored
domain identifiers as a review prompt; it does not infer voltage incompatibility
or a physical board fault.

The route continues through `connector_candidates` and
`scan_candidate_result`, then `evaluate_request` applies catalog default modes,
project overrides, and exact-fingerprint ignores through
`resolve_finding_dispositions`. Report assembly retains the catalog and source
identity with the resulting `mode` and `disposition`. The CLI inspection and
MCP `inspect_design_lint` operation both reach the same project-inspection
service and canonical evaluator.

The gap was that no CLI/MCP parity regression selected this exact rule ID.
`tests/test_design_lint_mcp_parity_connector_supply_domains.py` now exercises
the authored interface catalog, native-netlist XML, review mode, and source
digest on both surfaces. It checks the rule owner in the report catalog, the
open review finding and its mapped evidence, and semantic CLI/MCP equality. Its
two controls cover one shared net with one authored domain and distinct domains
on separate nets. A second scenario saves a quiet same-domain report, changes
the authored voltage-domain mapping, and checks that CLI baseline reconciliation
and MCP `reconcile_design_lint` both retain the exact rule as a `NEW` review
transition. The tests use synthetic netlist evidence and do not run native KiCad
or certify electrical approval.

The focused rule, reconciliation-parity, catalog-fixture, rule-selector, and
pytest-marker selection passed 24 tests. Ruff and targeted Pyright passed, and
`git diff --check` was clean. No catalog schema or runtime surface change was
needed. Continue with a rule that has a different evidence input class before
considering module moves.

## Source-bound custom DRC text-variable route

`pcb.custom_drc_text_variable_review` uses a different evidence class from the
connector map route: it reads the project-owned `.kicad_dru` source, the paired
`.kicad_pro` and `.kicad_pcb` sources, their exact digests, and the configured
KiCad version. `pcb_dru_rule_review.py` verifies those inputs against the
current source-hash inventory and emits `PcbDruTextVariableFindingEvidence`.
That typed record retains the unresolved variable names and all three source
identities; it deliberately does not resolve variable values.

Project inspection routes the candidate through the PCB input group into
`evaluate_request`. The catalog's default review mode and project overrides or
exact-fingerprint ignores are applied by the normal disposition service, and
the report preserves the catalog owner and projected hashes. CLI inspection
and MCP `inspect_design_lint` share that evaluator. The CLI and MCP
`reconcile_design_lint` surfaces also share the typed reconciliation service.

`tests/test_design_lint_mcp_parity_pcb_dru_text_variable.py` now asserts the
catalog owner, the source hashes, and the quiet-to-review transition across
inspection and reconciliation. The transition compares separate synthetic
project snapshots with and without the target rule finding, so each side has a
source-matched native-summary receipt. No native KiCad DRC command runs and no
resolved variable value or manufacturing conclusion is asserted.

The focused custom-DRC parity, parser, reconciliation, catalog-fixture,
rule-selector, and marker selection passed 35 tests. Ruff and targeted Pyright
passed; Rumdl and `git diff --check` were clean. The source-text review does not
replace native DRC compilation or validation of resolved variable values.

## Source-bound PCB value-comparison route

`pcb.schematic_pcb_value_mismatch` is owned by
`pcb_component_values.py#compare_schematic_pcb_values`. Project inspection
reaches it through `scan_pcb_geometry`, which captures one native PCB snapshot
and shares that typed evidence with the inventory, population, value, and
pad-net comparisons. The capture binds the board path and digest to the
project's source-hash inventory, checks the configured KiCad version and
pinned image, checks the probe digest and refilled-zone state, and retains
snapshot and native-command receipts. Receipt bytes and digests are checked
again before coverage is returned.

The base-value comparison requires a supported snapshot schema from 13 through
18. It compares
trimmed CAD value strings for case-insensitive references that have a
nonempty schematic footprint assignment and are fitted in both inputs. Values
are compared case-sensitively. For named variants, the scan requests
same-name netlist and PCB position exports; missing or stale variant evidence
blocks that comparison rather than falling back to base-design data. The
catalog's default disposition is `review`; project overrides and exact
fingerprint ignores use the shared disposition resolver.

`PcbValueMismatchEvidence` retains the mismatch, the shared
`PcbComponentInventorySourceReceipt`, and variant coverage state. The report
projection includes netlist and board identity, snapshot digest and schema,
KiCad version, pinned image, probe digest, and any variant export identities.
The report validator checks the projected board identity against its source
hash inventory. The CLI and MCP inspection paths use the same project
inspection service and evaluator; both reconciliation surfaces use the same
typed reconciliation service.

`tests/test_design_lint_mcp_parity_pcb_value_mismatch.py` now drives the real
capture, inventory comparison, candidate, disposition, and report path for a
source-matched synthetic quiet baseline and value mismatch. Only the external
native-command execution adapter is replaced; the test keeps the capture's
source, version, image, probe, command-shape, and receipt checks active. It
asserts the catalog owner and captured identities, CLI/MCP inspection parity,
and a `NEW` open-review transition through CLI and MCP reconciliation. The
native command result is synthetic, so this verifies route and receipt
semantics without claiming KiCad execution or electrical approval.

The older broad fixture in `tests/test_pcb_component_inventory_mcp_parity.py`
(`test_component_inventory_findings_match_cli_and_mcp`) replaces the entire
geometry scan. It remains useful as report-projection parity coverage; it does
not prove source capture. The new focused fixture separates that guarantee and
is registered as both a fault and valid-control fixture for the active rule.

The focused value-route, underlying comparison, broad inventory parity,
reconciliation, catalog-fixture, selector, and marker selection passed 31
tests. Ruff and targeted Pyright passed. No exact native KiCad lane ran.

## Source-bound PCB pad-net comparison route

`pcb.schematic_pcb_pad_net_mismatch` is owned by
`pcb_pad_net_comparison.py#compare_schematic_pcb_pad_nets`. Project inspection
provides the admitted native schematic netlist and source hashes to
`scan_pcb_geometry`. The scan resolves the rule's mode, captures one shared
`PcbGeometrySourceEvidence`, and passes it to
`scan_pcb_component_inventory` alongside the inventory, population, and value
modes. The source capture checks the authoritative board path and digest,
configured KiCad version, pinned image, probe digest, refilled-zone state,
native command shape, and snapshot/command receipts. The inventory comparison
accepts snapshot schemas 12 through 15.

`evaluate_native_component_inventory_coverage` coordinates the comparisons
that share the snapshot; it is not the owner of the individual pad-net
predicate. It carries the source receipt fields in
`PcbComponentInventorySourceReceipt`: netlist digest, board path and digest,
snapshot digest and schema, KiCad version, image, and probe digest. Missing
netlist identity or unsupported snapshot schema blocks the comparison route.
If only the pad-net predicate raises `ValueError`, the pad-net subcomparison is
`BLOCKED` while other successfully completed inventory checks can remain
complete. An `off` rule mode stays `DISABLED` and emits no pad-net candidate.

The predicate compares explicit schematic pin assignments with same-numbered
native PCB pads for matching case-insensitive references and footprint IDs.
Net names remain exact after native netlist normalization. The result reports
assignment mismatches; it does not infer that peer pins must be bonded or prove
routed copper continuity or physical conduction.

`design_lint_pcb_pad_net_candidates.py` converts either an exact mismatch or a
blocked comparison into a candidate. The evidence owner,
`design_lint_pcb_pad_net_candidate_evidence.py`, projects the typed observation
with the shared source receipt. The active catalog entry points at the
predicate owner. The default rule mode is `review`; the normal disposition
resolver applies project overrides and exact fingerprint ignores after
candidate generation. CLI inspection, MCP inspection, and their
reconciliation operations share the same typed evaluator and source route.

`tests/test_design_lint_mcp_parity_pcb_pad_net_mismatch.py` exercises a quiet
baseline and a mismatching source-bound synthetic project through live source
capture, receipt checks, comparison, candidate projection, CLI/MCP parity, and
a `NEW` open-review reconciliation transition. The test replaces only native
process execution; its snapshot and command receipt are synthetic, and no exact
native KiCad lane ran. The test is registered in the active rule's fault and
valid-control fixtures. The broad
`test_pcb_component_inventory_mcp_parity.py` fixture remains projection
parity because it replaces the full geometry scan; it does not certify source
capture.

## Source-bound PCB DRC exclusion candidate evidence

`pcb.drc_exclusion_present` remains owned by
`pcb_drc_exclusion_review.py#source_bound_pcb_drc_exclusion_candidates`. The
review service admits the configured `.kicad_pro` path from the source-hash
inventory, checks the exact settings digest before and after parsing, and
restricts the rule to PCB projects using the supported KiCad 10.0 settings
schema. Missing, stale, linked, malformed, or unsupported inputs fail closed
or remain out of scope according to the existing service contract.

The candidate route now carries `PcbDrcExclusionFindingEvidence`: the exact
project-relative path, captured source digest, configured KiCad patch version,
and parsed marker/comment record. `project_pcb_drc_exclusion_evidence` owns the
projection into the stable report evidence keys. `PcbDrcExclusionCandidate`
derives its subject and message from that source object and rejects report
fields that do not match the projection. The outer review service still owns
source admission and freshness checks; retaining a digest in a candidate does
not itself prove the file is current.

The candidate rule ID, subject fingerprint, wording, evidence values and key
order, ordering behavior, and disposition flow remain unchanged. This route
does not run DRC, resolve markers against board geometry, or decide whether an
exclusion is acceptable. At the DRC-route checkpoint, a direct-AST inventory
found 28 production `Candidate(evidence=...)` constructions in 28 modules,
with 26 literal maps; this inventory only recognized direct calls named
`Candidate` and did not claim complete data-flow coverage.

## Mapped LED current candidate source evidence

`component.mapped_led_current_range_mismatch` retains the authored
`LedCurrentMap`, an independent typed copy of the normalized netlist, its
supplied source digest, and the exact calculated entry in
`LedCurrentRangeFindingEvidence`. Construction re-evaluates the entry against
those retained inputs. `project_led_current_range_evidence` owns the existing
report mapping, while `LedCurrentRangeCandidate` checks that the candidate
subject, message, rule ID, and evidence still match that source projection.

`led_current_range.py#evaluate_led_current_requirement` remains the
calculation owner and the component scanner remains responsible for whether an
entry becomes a candidate. The report schema, evidence values and key order,
finding order, fingerprint inputs, and review-only policy are unchanged. The
candidate retains the scanner-supplied digest; it does not independently
authenticate the native file. The active catalog-reachability fixture now
exercises this fault. The focused route validation passed 20 tests, targeted
production and test Pyright plus Ruff, and the direct-call census reports zero
generic `Candidate(evidence=...)` calls in production design-lint modules.

`LedCurrentRangeReportFields` names the complete serialized field set and its
string-tuple value shape at the projection boundary. The projector builds this
typed record before passing it to the shared frozen `FindingEvidence` adapter;
the adapter preserves the established JSON keys and values.

## Component-role report-field projection

The shared component-role projector previously returned a generic
`dict[str, tuple[str, ...]]` to the LED and two-pin candidate owners. Those
candidates already retained the authored `ComponentRoleBinding` and its
identity; the returned map represented only the corresponding report fields.

`component_roles.py` now names that output as
`ComponentRoleBindingReportFields`, with explicit keys for role, part ID,
symbol, footprint, pin inventory, basis, and binding digest. Each rule-owned
projector merges those fields only while constructing its existing
`CandidateEvidenceProjection`. The common projection freezes the final
mapping. Synthetic regressions check the exact evidence values and key order;
the architecture test checks the named field set and return type. No rule,
source identity, disposition, or serialized field changed.

The focused LED/two-pin source and architecture selection passed 34 tests.
Targeted Pyright, Ruff, formatting, and scoped `git diff --check` passed. No
exact native KiCad lane was required for this mapping projection.

## Mapped connector signal candidate evidence

`connector_mapped_signal_sharing.py` and
`connector_mapped_signal_split_nets.py` retain their predicate ownership and
review wording. Both now pass the exact source-matched
`ConnectorMappedPinEvidence` contacts, complete `ConnectorCoverageReport`,
and observed `NetlistContract` into
`design_lint_connector_mapped_signal_candidate_evidence.py`. The evidence
record checks current coverage membership, connector reference, fitted state,
signal role, native pin-function support, and the rule's shared-net or
split-net condition before projecting the candidate.

`project_mapped_connector_signal_evidence` owns the existing six report keys;
`MappedConnectorSignalCandidate` rejects a projection that does not match its
retained source records. The catalog keeps both predicate owners and adds the
projector as an implementation reference. Candidate IDs, subjects, messages,
ordering, evidence values and key order, disposition, and serialized report
shape remain unchanged.

The architecture checks verify stale-source and tampered-projection rejection,
the projector references, and the focused implementation modules. The
20-call production census above was an earlier snapshot. The current live
census is recorded at the end of this decision; it counts only direct calls
named `Candidate` and is not a complete data-flow inventory.

## Explicit thermal-pad scope evidence route

The PCB prompt for an explicit exposed-pad pin with no authored thermal-via
scope now retains `PcbExplicitThermalPadScopeEvidence`: the observed netlist,
optional project map, exact pin function, and fitted footprint. Its PCB-owned
projector produces the existing five report fields, and the candidate checks
that the report still matches those retained inputs. The predicate owner keeps
candidate selection, DNP and footprint filtering, and ordering, using the
evidence owner's exact function normalizer. The report wording, evidence
values and key order, review-only meaning, and serialized output are unchanged.

The catalog keeps the predicate as `implementation_owner` and names the
projector as supporting evidence logic. The source fixture also rejects a
tampered report projection. No direct `Candidate(evidence=...)` constructor
remains in this predicate owner. The review prompt does not treat an explicit
pin label as proof that vias are required or adequate.

## Mechanical-edge DRC coverage candidate source route

The mechanical-edge rule's `implementation_owner` remains
`mechanical_edge_rule_coverage_issue`. Candidate assembly now retains the
project-authored map and requirement, an immutable typed snapshot of parsed
native rule constraints, the `BoundDrcEvidence` receipt, configured KiCad
version, and the predicate's coverage issue. Construction reparses the exact
retained custom-rule text and rejects constraints that do not match it.

The PCB-owned projector produces the existing 21 evidence fields in their
current order, including map, rule-source, board, native DRC, summary, and
version identities. The candidate checks its subject, message, and report
projection against those records. The catalog keeps the predicate owner and
lists the projector as supporting evidence logic. It does not evaluate board
geometry or change the review disposition.

## Mapped oscillator output candidate source route

`oscillator_output_path_candidates.py` now constructs
`OscillatorOutputPathCandidate` through
`oscillator_output_path_candidate_evidence.py`. The candidate retains the exact
authored `OscillatorOutputPathMap`, its typed mismatch, and the source
`netlist_sha256` already carried by the component scan input. The evidence owner
checks mismatch identity and topology fields against the selected authored
requirement before projecting the report.

`oscillator_output_path_map_sha256` in
`oscillator_output_path_models.py` is now the canonical map digest used by both
the candidate evidence and mapped-check coverage receipt. The existing eight
candidate evidence fields, their key order, rule owner, message, subject,
fingerprint, and review mode remain unchanged. A missing netlist digest remains
explicitly `None`; the mapped-check receipt stays `BLOCKED`, and the report
retains the existing next action to restore source identity.

The active rule catalog lists the evidence projector as supporting logic while
keeping `oscillator_output_paths.py#oscillator_output_path_mismatches` as the
predicate owner. Focused oscillator behavior, mapped-check coverage, catalog
reachability/integrity, architecture, and CLI/MCP parity tests passed 59 cases.
Ruff and targeted production Pyright passed. Full CI and exact native KiCad
were not run for this route.

## GPIO control-voltage candidate source route

The direct GPIO-to-control voltage prompt now retains the exact observed
`NetlistContract`, the optional authored digital-peer voltage context (including
its source path and digest), and the source netlist digest when one is available.
Its power-owned source record
rechecks the endpoint net assignments and both named supply rails before
projecting the existing six evidence fields. The candidate checks its subject,
message, and evidence projection against that source record.

`DesignLintCandidateInputs.netlist_sha256` now reaches the peer scan boundary
and this rule's candidate, preserving source identity already present at the
top-level design-lint request. A missing digest remains explicit and does not
change this review-only heuristic's disposition. Predicate ownership, exact
digital-peer-map suppression, report wording, evidence values and order, and
CLI/MCP output remain unchanged. The catalog names the candidate as supporting
evidence logic while retaining the GPIO predicate as `implementation_owner`.

## Open-collector pull-up candidate source route

The open-collector control-voltage candidate now retains the observed netlist,
its optional source digest, the selected output and control-input pins, the
complete visible resistor path records, and all three voltage-named rails. Its
power-owned source record rechecks endpoint assignments, native pin roles,
fitted IC status, rail resolution, and the resistor paths against the same
netlist before projecting the existing evidence fields. Candidate construction
checks the report projection against that retained record.

The digest flows from `DesignLintCandidateInputs` through the power-candidate
scan; direct legacy calls may omit it. A missing digest remains explicit, and
report wording, evidence values and key order, predicate ownership, review
meaning, and CLI/MCP surfaces are unchanged.

## Connector scope singleton candidate source route

The return or supply scope singleton candidate retains the observed
`NetlistContract`, current `ConnectorCoverageReport`, comparable mapped-pin
group, and one typed current scope binding for each participating connector.
The evidence owner rechecks the mapped group against the same netlist and
coverage, then verifies every selected scope binding against the
source-matched comparison-scope service. Its projector owns the report fields,
including the catalog digest and per-pin assignments.

The predicate remains the catalogued owner and still selects only complete
return or same-domain supply groups with isolated comparison references.
Missing or stale coverage keeps the previous broad-comparison behavior. The
candidate wording, evidence values and key order, fingerprint, policy
disposition, and CLI/MCP report contract are unchanged.

## Connector return-positive-rail candidate source route

The `connector.return_pin_on_positive_rail` predicate remains in
`connector_return_supply.py`. Its source record and stable report projector
live in `connector_return_positive_rail_candidate_evidence.py`. The shared
candidate composition passes the prepared scan's optional `netlist_sha256`
through connector aggregation and return-domain dispatch to the rule owner.

The source record retains the exact `NetlistContract`, optional source digest,
connector coverage, reviewed connector references, selected pin and assigned
net, and one typed role variant: a native return function or a complete
source-matched interface return mapping. Construction rechecks the connector
identity, DNP and shield exclusions, return role, exact-case pin assignment,
and the shared positive-rail recognizer against those retained inputs.

Both candidate selection and source revalidation use the canonical
`netlist_exact_pin_net_index` from `netlist_pin_assignments.py`. This preserves
exact native pin spelling, deduplicates repeated pin/net entries, and keeps the
immutable assignment index under its shared owner instead of rebuilding a
theme-local mapping.

The projector keeps the existing subject, message, evidence key, evidence
values and order. A recognized rail remains review evidence only; it does not
establish physical potential or electrical approval. No CLI/MCP request,
catalog predicate owner, policy mode, or report schema changes.

## Connector return/protocol-signal candidate source route

The `connector.return_pin_shares_protocol_signal_net` predicate remains in
`connector_return_signal_net.py`; its typed source and stable report projection
live in `connector_return_signal_net_candidate_evidence.py`. The source retains
the observed netlist, optional netlist digest, current connector coverage,
reviewed connector references, selected native net, return pins, and exact
native signal functions with their recognized protocol roles.

Construction rechecks that each selected pin is fitted, uniquely assigned to
the retained net, and still has the recorded return or protocol role. It also
rechecks source-matched mapped return/signal coverage so the more specific
mapped contact-sharing rule keeps ownership of those nets. The candidate
projection preserves the established subject, message, evidence fields and
ordering. The rule remains a review prompt and does not establish an approved
pinout, required isolation, PCB path, or off-board behavior.

The optional digest now flows from `DesignLintCandidateInputs` through return
domain dispatch into this candidate. Direct calls may still omit it; missing
source identity remains explicit. CLI/MCP inputs, policy behavior and the
catalogued predicate owner do not change.

## USB D+/D− same-net candidate source route

The `bus.usb_dp_dm_same_net` predicate remains in `usb_data_same_net.py`. Its
source record and report projector live in
`design_lint_usb_data_same_net_candidate_evidence.py`. The record retains the
exact `NetlistContract`, optional netlist digest, fitted component identity,
recognized positive and negative data pins, their native functions and
electrical types, port group, and exact assigned net.

Construction rechecks fitted inventory, unique USB data roles and assignments,
current electrical types, and output/output exclusion against the retained
netlist. The digest flows from `DesignLintCandidateInputs` through shared bus
candidate inputs to the predicate owner; direct legacy calls may omit it, and
missing source identity remains explicit.

The candidate projector preserves the established subject, message, evidence
fields, values, and order. The rule remains a schematic review prompt and does
not identify USB capability or intended topology. Its catalogued predicate
owner, CLI/MCP contract, policy mode, and public report schema are unchanged.

## SPI shared data-output candidate source route

`bus.spi_data_outputs_share_net` keeps its predicate in
`spi_shared_data_outputs.py`. It now consumes the canonical
`spi_role_assignment_groups` records, so component/channel identity, native
pin function, exact net assignments, pin type, and inventory membership come
from the shared SPI role owner rather than a second set of local indexes.

`SpiSharedDataOutputsEvidence` in
`design_lint_spi_same_net_candidate_evidence.py` retains the exact observed
`NetlistContract`, optional source digest, selected current role groups, and
shared net. It rechecks each selected endpoint against that netlist, including
the recognized output role, fitted/inventoried assignment, supported native
type, and ERC exclusion for two native outputs. The report projector preserves
the existing subject, wording, five evidence fields, their values and order.

The prepared source digest now flows from `BusCandidateInputs` through
`spi_protocol_bus_candidates` and `spi_signal_candidates` into this rule.
Direct calls remain compatible and retain a missing digest as `None`. The
catalogued predicate owner, default-off review policy, candidate fingerprint,
and CLI/MCP output are unchanged. This route reuses the existing SPI same-net
evidence owner; it does not create a new source family or split a module for
size.

## USB peer data-crossing candidate source route

`bus.usb_peer_data_pair_crossed` keeps its selection predicate in
`usb_peer_data_crossing.py`. A typed evidence owner now retains the exact
observed netlist and optional digest, authored USB path map, declared connector
scope, selected connector and PHY endpoint records, and the accepted
D-designated shunt branches on each crossed net. Construction rechecks both
endpoints against the current source, confirms opposite net assignments and
matching port groups, defers explicitly labelled D+/D− nets to the polarity
rule, and rejects pairs owned by the authored path map or unsupported branch
topologies.

The projector preserves the rule's established subject, message, twelve
evidence fields, values, and order. The predicate and catalogued
`implementation_owner` remain in `usb_peer_data_crossing.py`; catalog refs now
name the evidence owner and its source validators. The prepared peer-scan
digest flows through `usb_peer_group_candidates`; legacy direct calls remain
valid with an explicit `None` digest. No physical-route or device-behavior
claim is added.

## Evidence-route candidate review before the same-voltage connector route (2026-11-07)

The production AST census finds 13 direct `Candidate(evidence=...)` calls in
13 modules. All 13 evidence expressions are dictionary literals, but one uses
a conditional `**` expansion, so the map shape is not fixed: the unanchored
same-voltage connector power-input rule conditionally adds peer-assignment
group and basis fields. This syntax-only count does not cover indirect
candidate builders, other mapping boundaries, or tests.

The next route selected from this census was
`connector_footprint_same_voltage_power_input.py#unanchored_same_voltage_power_input_candidates`.
It combines connector peer scope, native pin metadata, authored voltage clues,
and optional peer-assignment context in one conditionally shaped evidence map.
The route below keeps its predicate and report values stable while making the
optional source variant and projection explicit. This priority comes from the
input and evidence contract, not file size or call-site count.

## Same-voltage connector power-input candidate source route

`connector.footprint_same_voltage_power_input_unanchored` keeps its predicate
in `connector_footprint_same_voltage_power_input.py`. Its candidate now retains
the selected `ConnectorFootprintPeerPinNamedDivergence`, whose source is the
exact `NetlistContract`, declared connector references, authored peer groups,
and optional netlist digest captured by
`ConnectorFootprintPeerPinScanSource`. The digest now flows from
`DesignLintCandidateInputs` through the connector coordinator and peer scan.
Direct scan calls remain compatible and retain an explicit `None` digest.

`ConnectorSameVoltagePowerInputEvidence` rechecks the native peer identity,
pin inventory and metadata, current net assignments, authored peer scope, and
the absence of a shared-net anchor. It verifies the supported equal-voltage
label projection before the candidate is constructed. The report projector
preserves the original eight fields, values and order; the authored
`peer_assignment_group` and `peer_assignment_basis` fields appear together only
when a peer group was present.

This route exposed a stale-source bug in the shared named-divergence validator:
its saved assignment comparison was reconstructed from the current netlist,
so distinct changed nets could satisfy the check. The validator now compares
the captured assignment tuples with current native assignments, while allowing
this rule to require an empty anchor set. Anchored named-divergence rules keep
their existing anchor requirement.

The default-off review policy, predicate owner, candidate fingerprint fields,
CLI/MCP report contract, and wording remain unchanged. The route does not
assert that equal labels prove electrical equivalence or that the rails should
be joined; it does not split modules by size.

The focused source, projection, catalog, marker, and named-divergence suites
passed 37 tests. CLI/MCP parity and the shared connector peer evidence slice
passed 26 tests. The wider connector/power marker selection passed 221 tests
with the separate public template checkout configured. Ruff and formatting
passed, and targeted Pyright reported zero errors, warnings, or informations.
Full CI and native KiCad were not run.

The narrow production AST census now finds 12 direct `Candidate(evidence=...)`
calls across 12 modules. All 12 outer expressions are literal dictionaries
with fixed key sets; this census does not cover indirect candidate builders,
other mapping boundaries, or tests. The next route should be selected by
source ownership and validation behavior among the remaining protocol
candidates, not by their physical size.

## USB-C CC endpoint-pairing source route

`bus.usb_c_cc_endpoint_crossed` keeps its predicate in
`usb_c_cc_endpoint_pairing.py`. The shared USB-C CC evidence owner is now
`design_lint_usb_c_cc_candidate_evidence.py`, which covers both same-net and
crossed-endpoint findings. The crossed record retains the exact observed
`NetlistContract`, optional digest, recognized connector scope, four native
CC pin/function records, all four current net assignments, and their sorted
pair.

Construction rechecks that both endpoint components are fitted, the connector
remains in recognized scope, the controller is a U/IC reference, both current
CC roles are unique, their pin numbers remain in native inventory, each pin
still has the recorded unique net, and controller/connector assignments remain
opposite. The projector keeps the existing seven evidence fields in their
original order. The bus coordinator passes the digest already held by its
typed inputs; direct legacy calls may omit it.

The finding's subject, message, review policy, catalogued predicate owner,
fingerprint inputs, and CLI/MCP report contract remain stable. This is a
schematic-topology review clue, not proof of an incorrect connection or valid
PCB copper. The evidence owner is 392 lines, below its architecture limit; no
size-driven split is warranted.

The focused USB-C behavior, source-tampering, same-net evidence, catalog,
marker, and ownership checks passed 35 tests. Ruff, formatting, and targeted
production Pyright passed. The ten configured Alphus v0.0.2 profiles were
refreshed with unchanged counts, and the upstream ref inventory was unchanged;
no new selector is ready to enable. The exact v0.0.3 `test-layout` trial
remains applicable because the Python test path set did not change. Full CI and
exact native KiCad were not run.

The production AST census now finds 11 direct `Candidate(evidence=...)` calls,
all literal dictionaries. This constructor-only count does not inventory
indirect builders or other mapping boundaries. The next evidence route should
be chosen from remaining predicates by source ownership and validation
semantics, then checked against the capability map before any module split.

## Serial TX/RX same-net candidate source route (2026-11-07)

`bus.serial_tx_rx_same_net` keeps its predicate in `serial_same_net.py`. Its
candidate now retains `SerialTxRxSameNetFindingEvidence` from
`design_lint_serial_same_net_candidate_evidence.py`: the exact observed
`NetlistContract`, optional source digest, fitted component identity, serial
channel, TX/RX pin functions, and their current net assignments. Construction
rechecks the component and fitted state, native pin inventory, unique role
assignments, exact pin/net identities, and shared-net condition.

The prepared netlist digest now flows through the serial signal and bus
candidate coordinators. Direct legacy calls can omit the digest explicitly.
The projector preserves the original five evidence fields and their order;
the digest and typed source record do not change the report or fingerprint
contract. The predicate owner, message, rule policy, and CLI/MCP shape remain
stable. The finding is a review clue about schematic topology and does not
identify design intent or establish electrical correctness.

The focused serial behavior, source-digest, architecture, catalog, selector,
and CLI/MCP parity suites passed 40 tests with 8 subtests. Ruff, formatting,
targeted Pyright, and `git diff --check` passed. All ten configured Alphus
v0.0.2 profiles reproduced the previous finding counts. The low-confidence
source-family profile still has 45 candidates; the `design_lint_serial_*`
family grew from six to seven members with the new cohesive owner. The exact
v0.0.3 `test-layout` trial was rerun against the updated test tree and returned
1,218 findings: 1,024 unmirrored test directories and 194 misplaced modules.
The one added finding is this route's root-level architecture test. The
test-layout candidate remains disabled because its mirrored-directory
assumption does not fit these behavior-organized suites. No new selector was
found. Full CI and exact native KiCad were not run.

The production AST census now finds 10 direct `Candidate(evidence=...)`
dictionary calls across 10 modules, down from 11. This constructor-only count
does not inventory indirect builders or other mapping boundaries. The next
route should be selected from remaining predicates by the evidence owner and
source-validation contract, then checked against the capability map.

## USB-C SBU1/SBU2 same-net candidate source route (2026-11-07)

`bus.usb_c_sbu_same_net` keeps its predicate in `usb_c_sbu_same_net.py`. Its
candidate retains `UsbCSbuSameNetFindingEvidence` from
`design_lint_usb_c_sbu_same_net_candidate_evidence.py`: the exact observed
netlist, optional digest, fitted controller, native pin inventory, unique
SBU1/SBU2 role records, electrical types, and current pin-to-net assignments.
Construction rechecks fitted state, role uniqueness, inventory membership,
single-net assignments, and the same-net condition before projecting the
existing six fields in order.

The prepared bus candidate passes its netlist digest through the typed input;
direct legacy calls can omit it. The predicate, subject, message, output/output
exclusion, report fingerprint inputs, policy, and CLI/MCP contract remain
stable. This is a schematic-topology review prompt, not evidence of intended
alternate-mode use, electrical correctness, or PCB routing.

The focused route, source-tampering, architecture, catalog, selector, parity,
and package suites passed 234 tests. Ruff, formatting, focused Pyright, and
`git diff --check` passed. Full CI and exact native KiCad were not run. The
production constructor-only AST census is now eight literal
`Candidate(evidence=...)` maps across eight modules; it does not count indirect
builders or other evidence boundaries.

The one-sided-open SBU rule shares the pair owner described below and keeps
its distinct one-open/one-assigned contract.

## USB-C SBU one-sided-open source evidence route

`usb_c_sbu_pair_analysis.py` is the shared owner for fitted-controller
recognition, unique SBU1/SBU2 role records, exact native inventory and net
assignments, normalized electrical types, and optional digest retention. The
same-net and one-sided-open rule modules consume that pair record but retain
their distinct predicates.

`design_lint_usb_c_sbu_unconnected_pin_candidate_evidence.py` owns the typed
source record, candidate, and report projector for
`bus.usb_c_sbu_unconnected_pin`. It retains the observed pair, open role,
assigned peer role, and exact peer net. Candidate construction rechecks the
pair against the current netlist and optional digest, then verifies that
exactly one SBU pin is open and the other has the recorded unique net. The
projector preserves the existing six evidence fields and order. Prepared bus
inputs pass the current netlist digest to the source owner.

The shared recognizer uses the numeric U/IC component-reference contract also
used by the same-net rule; this removes the former prefix-only acceptance of
malformed names such as `UFO`. The finding predicate, wording, output fields,
fingerprint behavior, policy, and CLI/MCP surface otherwise stay stable. The
finding remains a topology review clue, not evidence of intent, correctness,
or board routing.

## Serial endpoint role-collision candidate source route (2026-11-07)

`bus.serial_endpoint_role_collision` keeps its predicate in
`serial_endpoint_role_collision.py`. Its evidence now lives in
`design_lint_serial_endpoint_role_candidate_evidence.py` as a typed source
record and candidate. The record retains the observed `NetlistContract`, an
optional netlist digest, selected connector and controller references, the TX
or RX role, endpoint pins and functions, pin electrical types, and exact net.
Construction rechecks fitted and connector/IC scope, native inventory,
unique role assignments, current pin types, and exact pin-to-net assignments.

The prepared digest reaches the route through the serial signal and bus
coordinators. The projector preserves the existing evidence fields and order;
predicate ownership, finding wording, fingerprint inputs, policy, and CLI/MCP
output remain stable. The finding stays a topology review prompt and does not
establish design intent or electrical correctness.

The focused behavior, architecture, catalog, selector, CLI/MCP parity, and
package suites passed 204 tests with 8 subtests; the final route-only rerun
passed 7 tests after correcting the read-only collection annotation. Ruff,
formatting, targeted Pyright, and `git diff --check` passed. The ten Alphus
v0.0.2 profile rollups match the previous finished scan. The direct production
`Candidate(evidence=...)` census is now nine literal dictionaries, down from
ten; this counts constructor syntax only. The next candidate is
`usb_c_sbu_same_net.py#usb_c_sbu_same_net_candidates`, selected because its
typed source boundary can be reviewed independently of its rule predicate.

## RS-485 one-sided-open pair source route (2026-11-08)

The D/R unconnected-data rule and A/B unconnected-line rule previously built
their own pin-to-net index and independently checked fitted-component scope,
explicit transceiver identity, and one-to-one coverage of the complete native
pin inventory. Those shared source facts now live in
`rs485_unconnected_pin_inventory.py`. Its frozen
`Rs485TransceiverPinInventory` retains the observed `NetlistContract`, exact
identity basis, native pin functions, and canonical assignment index. A
validated `Rs485OneSidedOpenPinPair` can be created only for two distinct
inventory pins where one has no net and the other has exactly one.

The rule owners still decide whether the pair has the D/R or A/B roles they
review, and still own applicability, wording, and finding order. Typed
rule-specific records and projections in
`design_lint_rs485_unconnected_candidate_evidence.py` preserve their existing
evidence keys and values. The rules use `netlist_pin_net_index` and
`explicit_rs485_transceiver_identity` through their canonical owners. This
route consolidates duplicated source preparation and report assembly; it does
not combine the predicates or infer intent, electrical correctness, or PCB
routing.

The inventory and rule suites, together with the related architecture checks,
passed 52 focused tests. Ruff, formatting, focused Pyright, and
`git diff --check` passed. No full-suite or exact native KiCad run was made;
these regressions use synthetic source contracts and do not certify a physical
design.

## CAN TX/RX label-mismatch source route (2026-11-08)

`can_tx_rx_label_mismatch.py` now retains each finding's source in
`design_lint_can_tx_rx_label_candidate_evidence.py`. The frozen
`CanTxRxLabelMismatchEvidence` binds the exact `NetlistContract`, fitted IC pin,
native function, parsed pin role and channel, uniquely assigned net, and
opposite parsed net role and channel. Construction revalidates the current
component, DNP state, native function, pin inventory, canonical
`netlist_pin_net_index`, and opposite-role condition.

The existing predicate owner still selects only explicit CAN/FDCAN TX/RX
functions on a net label with the opposite direction; it intentionally does
not require equal channel labels. The typed candidate projection preserves the
existing evidence fields, values, order, subject, and wording. Synthetic tests
also verify that corrected source assignments and altered projections cannot
be attached to the finding. These label clues do not prove intended topology
or electrical connectivity.

The CAN rule and architecture-selector suites passed 14 tests. Ruff,
formatting, targeted Pyright, and `git diff --check` passed. Full CI and exact
native KiCad were not run.

## SPI clock/select label-mismatch source route (2026-11-08)

`spi_clock_select_label_mismatch.py` now retains source in
`design_lint_spi_clock_select_label_candidate_evidence.py`. The frozen
`SpiClockSelectLabelMismatchEvidence` stores the current `NetlistContract`,
the exact `SpiRoleAssignmentGroup`, selected role pin, parsed label role, and
channel. Construction regenerates the group through
`spi_role_assignment_groups` and verifies its current native assignment,
inventory membership, and opposite clock/select roles.

The rule owner still decides that a mismatch exists and retains its current
two-role iteration and findings order. The typed candidate projection keeps
the established eight report fields, values, subject, and wording. The source
record rejects a stale role group or a tampered report projection. The finding
remains a naming review cue; it does not establish required routing or design
intent.

The SPI rule and architecture-selector suites passed 14 tests. Ruff,
formatting, focused Pyright, and `git diff --check` passed. Full CI and exact
native KiCad were not run.

## USB-C CC named-rail candidate source route (2026-11-08)

`usb_c_cc_named_rail.py` still owns the review decision. It now builds a
`NamedRailPinSource` from the canonical fitted IC pin and rail recognizer, then
retains that source in `UsbCCSignalNamedRailEvidence`. Construction checks that
the selected native function matches CC1 or CC2 and that the component has
exactly one current CC1 and CC2 function, both present in the complete native
pin inventory. It retains the exact source netlist through the pin record.

`NamedRailSignalCandidate` projects the original six fields in their existing
order. The predicate, message, rule policy, fingerprint inputs, and CLI/MCP
contract remain unchanged. Altered source pairs and candidate projections are
rejected. This route records native schematic evidence only; it does not
establish the controller's electrical requirements or intent.

The focused USB-C CC, shared named-rail evidence, architecture, catalog,
selector, determinism, and tag-selection suites passed 128 tests. Ruff,
formatting, focused Pyright, and `git diff --check` passed. Two direct literal
`Candidate(evidence={...})` constructions remain in production code, in
`spi_shared_chip_select.py` and `usb_c_superspeed_lane_labels.py`.

## SPI shared chip-select source route (2026-11-08)

`spi_shared_chip_select.py` now emits a typed candidate backed by
`SpiSharedChipSelectEvidence`. The source retains the exact current
`NetlistContract`, optional netlist digest, and all recognized chip-select
assignments on the reported net. `spi_shared_chip_select_net_assignments`
reuses `spi_role_assignment_groups` and keeps the rule's exact-case inventory
membership behavior, unique net assignment requirement, and recognized
chip-select aliases.

Evidence construction rebuilds that grouped source from the current netlist,
requires a single exact net spelling, and rechecks that distinct fitted IC
references each contribute exactly one native input. It also preserves the
existing suppression when two or more native output pins share that net. The
typed projection keeps the existing five evidence fields, order, subject, and
message. This remains a schematic review cue; it does not establish design
intent, PCB continuity, or electrical approval.

The focused SPI regression and architecture/catalog suites passed 25 tests.
Ruff, formatting, targeted Pyright, and `git diff --check` passed. Full CI and
exact native KiCad were not run.

## USB SuperSpeed lane-label source route (2026-11-08)

`usb_c_superspeed_lane_labels.py` now retains each lane-label finding in
`design_lint_usb_superspeed_lane_label_candidate_evidence.py`. The frozen
`UsbSuperSpeedLaneLabelEvidence` binds the observed `NetlistContract`, optional
netlist digest, exact pin/function, typed pin lane and polarity, exact assigned
net, and typed label lane and polarity. Construction rechecks the supported
connector/IC function form, DNP state, unique native net assignment, explicit
label role, and actual mismatch.

The rule owner keeps its existing predicate, finding order, subject, message,
and seven report fields. The shared bus scan passes its current netlist digest
into the evidence record; direct compatibility calls may omit it. The focused
USB rule and architecture tests passed 13 cases. Ruff, formatting, targeted
Pyright, and `git diff --check` passed. Full CI and exact native KiCad were not
run.

## Candidate mapping boundary inventory (2026-11-08)

The current Alphus v0.0.2 `python-style` profile reports zero opaque-mapping
findings. A bounded AST census over `kicad_tooling/` and `scripts/` found 1,744
typed mapping annotations and no direct bare, `Any`, or `object` mapping
annotations. This is annotation evidence only; it does not prove that every
runtime map has a domain contract or that aliases and dynamic payloads are
fully understood.

In `hwrepo/`, the same syntax census found 187
`CandidateEvidenceProjection` constructions across 124 modules. Of these, 108
pass literal evidence maps from 73 modules and 79 pass computed evidence
values. The projection type is the stable `Mapping[str, tuple[str, ...]]`
report boundary. The direct `Candidate(evidence={...})` syntax census is now
empty, but that does not make every projection source typed by itself.

Keep source ownership and report presentation as separate questions. Review
each rule-owned projection's input route as source-bound typed evidence,
computed values derived from typed records, or an unverified legacy mapping.
Preserve the stable report projection while resolving the third category; do
not convert every lookup or report dictionary into a new model by syntax
alone. This inventory is a bounded continuation of the route work, not a
claim that every mapping boundary in the package has been reviewed.

## Generic protocol connector pin-assignment route (2026-11-08)

The CAN, I²C, and RS-485 generic-connector scanners each rebuilt a
case-folded pin-to-net lookup from `NetlistContract.nets`. Those scans now use
`netlist_pin_assignments.netlist_pin_net_index`, the shared read-only owner for
that source-derived index. Their protocol-specific endpoint checks still own
role recognition, connector scope, assignment eligibility, and finding
selection. The shared index returns sets of exact assigned net names, matching
the previous local set construction; report fields and scan order are
unchanged.

A focused architecture check requires all three scanners to call the shared
index. Their behavior, CLI/MCP parity, index, and architecture selection
passed 27 tests with the clean public `KiCAD-Test` checkout at
`ed89536f0dbbcb013145af2994fef41b2250143e`. Ruff, formatting, targeted
Pyright, and `git diff --check` passed. No native KiCad lane ran. This removes
duplicated source-index construction; it does not attempt to replace every
well-typed local lookup map.

## Shared protocol pin-index continuation (serial and SPI, 2026-11-08)

The UART and SPI generic-connector scanners now also consume
`netlist_pin_assignments.netlist_pin_net_index`. The CAN, I²C, RS-485, UART,
and SPI scanners therefore share the canonical case-folded netlist pin index.
USB continues to use its `UsbPeerPinNetIndex`, which carries USB-owned pin/net
views through endpoint analysis. Each protocol keeps its own role recognition,
eligibility, and finding decisions.

The architecture check now covers all five shared-index protocol scanners.
The focused behavior, CLI/MCP parity, pin-index, and architecture selection
passed 29 tests against the clean public `KiCAD-Test` checkout at
`ed89536f0dbbcb013145af2994fef41b2250143e`. Ruff, formatting, focused
Pyright, and `git diff --check` passed. No native KiCad lane ran.

## CAN and UART label-check pin assignment route (2026-11-08)

The CAN and UART TX/RX label predicates each rebuilt a case-folded pin-to-net
set from `NetlistContract.nets`, despite their typed CAN evidence validator
already using `netlist_pin_net_index`. Both predicates now use that canonical
read-only index. The shared signal-label evidence validator uses the same
index for its case-folded assignment checks; its case-sensitive protocol
checks retain exact pin-key comparison. CAN and serial role recognition,
fitted-component and inventory checks, channel rules, evidence projections,
finding order, wording, and public reports remain in their existing owners.

The architecture guard now requires the two label predicates and the five
generic connector predicates to use the shared index. The focused CAN/UART
behavior, typed signal-label evidence, architecture, and existing serial/CAN
CLI/MCP integration selections passed 23 tests against the clean public
`KiCAD-Test` checkout at
`ed89536f0dbbcb013145af2994fef41b2250143e`. Ruff, formatting, targeted
Pyright, and `git diff --check` passed. All ten configured Alphus v0.0.2
profile counts remain unchanged. No exact native KiCad lane ran.

## RS-485 paired label evidence assignment route (2026-11-08)

The typed RS-485 D/R and A/B label evidence records each rebuilt a
case-insensitive pin-to-net set for the selected pair. Both now use
`netlist_pin_net_index` for the pair assignments, matching the shared
case-folded check in `_source_mismatch_matches`. The evidence records still
retain and validate the exact `NetlistContract`, exact native net spellings,
the selected pins, complete component inventory, paired roles, channels, and
transceiver identity. The protocol predicates and report projections remain
unchanged.

The signal-label architecture guard requires both pair evidence validators to
use the canonical index and prevents them from rebuilding their own map. The
RS-485 data-direction, A/B-line, typed evidence, determinism, architecture, and
existing MCP parity selection passed 20 tests. Ruff, formatting, targeted
Pyright, and `git diff --check` passed. All ten configured Alphus v0.0.2
profile counts remain unchanged. No exact native KiCad lane ran.

## Digital-peer-voltage pin assignment route (2026-11-08)

`digital_peer_voltage_analysis.pin_assignment_index` and
`digital_peer_voltages.digital_peer_voltage_checks` both reconstructed the
case-folded pin-to-net set from `NetlistContract.nets`. Both now use
`netlist_pin_assignments.netlist_pin_net_index`, and the typed
`DigitalPeerPinAssignmentIndex` names that canonical index contract.
Case-folded pin identity, exact net names, set-valued ambiguity checks, and
duplicate same-net collapsing are preserved. The native pin-inventory union,
component identity, footprint, symbol, DNP, and voltage-limit decisions stay
in their existing digital-peer owners.

The interface architecture regression requires both service functions to call
the shared index. This consolidates derived source indexing without changing
electrical conclusions, report fields, or project-authored source records.

The focused digital-voltage, serial/SPI peer-voltage, pin-index, parity, and
architecture selection passed 50 tests with the public template checkout at
`ed89536f0dbbcb013145af2994fef41b2250143e`. Ruff, formatting, targeted
Pyright, Rumdl, and `git diff --check` passed. All ten Alphus v0.0.2 profile
rollup counts remain unchanged. The v0.0.3 `test-layout` trial still reports
1,221 errors against the unchanged test-path inventory. No exact native KiCad
lane ran.

## SPI role and participant pin-index route (2026-11-08)

`spi_role_assignments.spi_role_assignment_groups` and
`spi_participants.unmapped_spi_participants` both constructed case-folded
pin-to-net sets from `NetlistContract.nets`. They now use the canonical
read-only `netlist_pin_net_index`. Exact net spellings, set-valued ambiguity,
duplicate same-net collapsing, and the existing sorted report assignments are
preserved. SPI role recognition, roster membership, fitted/DNP checks, and
candidate selection remain in their SPI owners.

The SPI bias heuristic keeps its exact pin-key lookup contract; it needs a
separate review before it can join the case-folded index route.

Architecture guards require both services to use the canonical index. The
focused SPI participant, source-evidence, shared-chip-select/data-output,
CLI/MCP parity, and architecture selection passed 39 tests. Ruff check/format,
targeted Pyright, Rumdl, and scoped `git diff --check` passed. This route keeps
the existing SPI behavior and report ownership; no exact native KiCad lane ran.

## Native pin lookup identity contracts (2026-11-08)

`netlist_pin_assignments` now exposes two read-only, set-valued views over the
same native `NetlistContract.nets` source. `netlist_pin_net_index` folds pin
keys for consumers whose matching contract is case-insensitive;
`netlist_exact_pin_net_index` preserves native pin spelling for consumers that
match exact pin identifiers. Both retain exact native net names and collapse
duplicate occurrences of the same pin/net pair. Their distinct `NewType`
contracts make the key-normalization choice visible at call sites and in
source-bound record types.

SPI chip-select bias, I²C signal-label, Ethernet data-label, and connector
identity analysis use the exact-spelling view. Ethernet management-label
analysis uses the case-folded view. Their role rules and the Ethernet
net-to-pin peer view remain in their existing owners; the shared module owns
only the source-derived pin index.

The focused index semantics, SPI bias, I²C label, Ethernet labels, connector
identity, and architecture selection passed 56 tests. Ruff check/format,
targeted Pyright, Rumdl, and scoped `git diff --check` passed. No exact native
KiCad lane ran.

## Connector peer metadata pin assignment route (2026-11-08)

The four connector peer-metadata checks for split, open, and missing-role
assignments previously built their own case-folded pin-to-net sets. They now
use the shared read-only `netlist_pin_net_index` from
`netlist_pin_assignments`, including for the common-anchor comparison. Their
peer grouping, native metadata checks, assignment partitioning, and candidate
projection remain in the connector-specific services. The shared index keeps
exact net names and set-valued ambiguity while collapsing duplicate native
pin/net occurrences.

Ruff check and formatting passed, targeted Pyright reported zero diagnostics,
and the Alphus profile re-scan remained unchanged. Behavioral test suites were
not run in this slice; no exact native KiCad lane ran.

## Peer-pin analysis uses explicit native key contracts (2026-11-08)

Component and connector peer-pin scans, findings, all-open analysis, and
coverage previously rebuilt pin-to-net dictionaries. Case-insensitive
comparisons now consume `netlist_pin_net_index`; connector coverage and the
exact-symbol outlier path consume `netlist_exact_pin_net_index` so native pin
spellings remain exact. Both indexes retain native net names and set-valued
ambiguity. Peer grouping, role checks, inventory comparison, candidate
selection, and report projection remain in their existing owners.

The architecture guard at
`tests/test_design_lint_architecture_peer_pin_assignment_index.py` pins each
consumer to its intended normalization contract. Focused peer-pin behavior,
coverage, parity, and architecture checks passed 136 tests, with 10 native or
slow cases deselected. Ruff check/format and targeted Pyright (zero
diagnostics) passed. No exact native KiCad lane ran.

## Component power-input peer scan pin assignments (2026-11-08)

The exact-symbol generic power-input peer scan was the remaining component
peer scan that rebuilt a case-folded pin-to-exact-net set from
`NetlistContract.nets`. It now reads the shared read-only
`netlist_pin_net_index`. Peer identity, complete-inventory checks, native
function and electrical-type checks, ambiguity handling, and finding
projection remain in `component_power_input_peer_scan.py`; exact native net
names and the existing deterministic assignment order are preserved.

The architecture route guard now covers this specialized scan as well as the
general peer scanner. Focused generic/named peer-power, all-open, pin-index,
and architecture tests passed 40 tests. Ruff check/format and targeted Pyright
passed; no exact native KiCad lane ran.

## Protocol peer-reference pin assignment routes (2026-11-08)

The CAN, I²C, RS-485, SPI, and serial peer-reference scans each built a
case-folded pin-key to exact native net-name set from `NetlistContract.nets`.
They now consume `netlist_pin_net_index`. `SerialPeerPinIndex.pin_nets` names
that contract directly. The shared index retains distinct exact net values
for ambiguity checks; protocol grouping may still fold net names where that
is its existing comparison rule. Endpoint recognition, authored-map matching,
peer grouping, evidence retention, and finding projection stay in their
protocol-owned modules.

The architecture guard covers the five source functions and the serial index
field type. Focused protocol peer-reference behavior, evidence, architecture,
and candidate-scanner tests passed 158 tests; the CAN, I²C, RS-485, SPI, and
serial CLI/MCP parity selection passed 14 tests against public `KiCAD-Test`
revision `ed89536f0dbbcb013145af2994fef41b2250143e`. Targeted Pyright reported
zero diagnostics. No exact native KiCad lane ran.

## Single-pin unconnected-protocol pin assignment routes (2026-11-08)

The CAN direction, I²C, I3C, SPI data and clock, serial, Ethernet data and
management, and USB 2.0 data scans each built the same case-folded pin-key to
exact native net-name set from `NetlistContract.nets`. They now read the
canonical, read-only `netlist_pin_net_index`. The protocol services retain
their existing recognition, missing/ambiguous/multi-net decisions, and finding
projection. Ethernet function-role inventories remain independent data.

`usb_c_ports.py` is intentionally outside this route: its assignment view also
records `NetlistContract.unconnected_nets` using explicit `unassigned (...)`
sentinel values. The assigned-net index does not represent that state, so
replacing its specialized view would erase evidence. No line-driven module
splits were made.

The focused synthetic behavior and architecture selection passed 116 tests;
selected CLI/MCP parity suites passed 13 tests against public `KiCAD-Test`
revision `ed89536f0dbbcb013145af2994fef41b2250143e`. Ruff check and format,
targeted Pyright, and Rumdl passed. No exact native KiCad lane ran.

## Protocol same-net pin assignment routes (2026-11-08)

CAN TX/RX, I²C SDA/SCL, I3C SDA/SCL, and serial TX/RX checks also rebuilt
case-folded pin-key to exact native net-name sets from `NetlistContract.nets`.
They now consume `netlist_pin_net_index`; the existing RS-485 same-net check
already used that owner and is included in the architecture guard. Each rule
retains its protocol-specific function recognition, inventory requirements,
net-name comparisons, typed source evidence, and candidate projection. This
route removes only the duplicated assignment projection.

The focused behavior and architecture selection passed 43 tests. Ruff
check/format and targeted Pyright passed. No exact native KiCad lane ran.

## CAN termination and USB-C contract assignment routes (2026-11-08)

CAN signal-pair recognition, the authored CAN termination contract, and the
USB-C contract each rebuilt exact native pin-key to net-name sets from
`NetlistContract.nets`. They now use `netlist_exact_pin_net_index`. The CAN
midpoint-capacitor check separately uses `netlist_pin_net_index` because its
pin lookup is case-insensitive. Exact pin spelling and case-folded matching
therefore remain distinct at their original domain boundaries.

The shared indexes retain exact native net names, set-valued ambiguity, and
duplicate same-pin/net collapsing. CAN role recognition, fitted/DNP and
component checks, USB-C inventory union, authored endpoint comparisons, and
report projection remain in their existing CAN and USB-C services. No
unconnected-net sentinels are introduced into these assigned-net views, and no
module was split.

The architecture guard covers the three exact-index consumers and the
case-folded CAN capacitor consumer. Seventy-five focused CAN, USB-C, and
architecture tests passed; the combined electrical CLI/MCP parity case passed
against public `KiCAD-Test` revision `ed89536f0dbbcb013145af2994fef41b2250143e`.
Ruff check/format and targeted Pyright passed. No exact native KiCad lane ran.

## Grounding and pin-relationship assignment routes (2026-11-08)

`electrical.grounding_checks` and `electrical.pin_relationship_checks` each
rebuilt an exact native pin-key to net-name set from `NetlistContract.nets`.
Both now use `netlist_exact_pin_net_index`. Exact authored pin lookup,
set-valued ambiguity handling, sorted assignment reporting, and duplicate
same-pin/net collapsing are preserved.

Ground-domain comparison, return-net review, component coverage, approved
relationship topology, and symbol-inventory decisions remain in the existing
electrical service. The assigned-net index does not add unconnected-net
sentinels or replace the separate pin-inventory checks.

The architecture guard covers both consumers. Twenty-seven synthetic
grounding, pin-connectivity, and architecture tests passed; the connector
pin-relationship CLI/MCP parity selection passed two tests against public
`KiCAD-Test` revision `ed89536f0dbbcb013145af2994fef41b2250143e`. No exact
native KiCad lane ran.

## Resistor services reuse canonical pin assignments (2026-11-08)

`resistor_paths.direct_resistors` now reads the exact-key
`netlist_exact_pin_net_index` instead of building its own pin-to-net sets.
`ResistorArrayNetlistEvidence.from_netlist` now carries the typed,
case-folded `NetlistPinNetIndex`; its local pin-map builder was removed. These
two routes retain their different pin-key policies while sharing exact native
net names, set-valued ambiguity, and duplicate same-pin/net collapsing.

Resistor recognition, fitted/DNP state, symbol and pin inventory, resistance
parsing, channel mapping, and topology decisions remain with their existing
owners. No source identity or report fields changed, and no module was split.
The architecture guard enforces both index selections and the array evidence
field type. The focused resistor, array, I²C, CAN, SPI, control-input,
architecture, and CLI/MCP parity selection passed 139 tests. Ruff,
formatting, targeted Pyright, and `git diff --check` passed. No exact native
KiCad lane ran.

## Ethernet open-pair validation uses the shared pin index (2026-11-08)

The source-bound Ethernet TX/RX and MDC/MDIO open-pair evidence owner used to
rebuild pin-to-net sets while checking that the candidate pin was open and its
paired pin retained one exact assigned net. `_validate_open_pair` now consumes
the case-folded `NetlistPinNetIndex` from `netlist_pin_net_index`. The evidence
owner still owns native inventory, fitted-component, role, pair-uniqueness,
and report-projection checks. It does not merge `unconnected_nets` sentinels
into assigned-net evidence; an empty assigned set keeps the former open-pin
meaning.

The combined behavior, source-evidence, architecture, pin-index, and selected
CLI/MCP parity selection passed 58 tests. It also exercises the membership
service's connectivity, grounding, and power-tree consumers. Ruff check and
format, targeted production Pyright with the isolated Python 3.11 interpreter,
and `git diff --check` passed. The public template checkout was clean at
`ed89536f0dbbcb013145af2994fef41b2250143e`; no exact native KiCad lane ran.
This route removes a duplicated native source projection without changing
predicate ownership, report fields, or module layout.

## IC rail-capacitor review reuses the canonical pin index (2026-11-08)

`power_decoupling.ic_power_rails_without_fitted_capacitors` had a local
case-folded pin-to-net set builder over `NetlistContract.nets`. It now consumes
the read-only `NetlistPinNetIndex` from
`netlist_pin_assignments.netlist_pin_net_index`. Pin lookup remains
case-insensitive, exact native net names and set-valued ambiguity remain
unchanged, and only pins assigned to exactly one net enter the rail review.

The capacitor-reference-to-assigned-net map remains local because it groups
only fitted and mapped capacitor terminals for the decoupling topology rule.
Return recognition, distinct-terminal requirements, connector exclusions,
positive-rail recognition, report ordering, and review meaning remain in the
power rule owner. This route does not add unconnected-net sentinels or move
topology policy into the shared index.

The focused behavior and architecture selection passed 37 tests with nine
unrelated cases deselected. The IC decoupling and power-role CLI/MCP parity
selection passed three tests. Ruff check/format and targeted Pyright passed;
`git diff --check` passed. No exact native KiCad lane ran, and no module split
was made.

## Component return-pin review reuses the canonical pin index (2026-11-08)

`component_return_pin_domains.component_return_pin_net_divergences` built a
case-folded pin-to-exact-net set directly from `NetlistContract.nets`. It now
consumes the read-only `NetlistPinNetIndex` from
`netlist_pin_assignments.netlist_pin_net_index`. The return-domain service
still owns component and symbol inventory, DNP and connector exclusions,
return-function recognition, distinct-net comparison, source evidence, and
candidate ordering. Missing pins and pins assigned to multiple exact nets
remain excluded from the predicate.

The focused return-pin behavior and architecture selection passed 13 tests;
selected component CLI/MCP parity checks passed three tests. Ruff check/format,
targeted Pyright, and `git diff --check` passed. No exact native KiCad lane
ran, and no module split was made.

## Connector/capacitor-only DC-reference review reuses the canonical pin index (2026-11-08)

`net_dc_reference.connector_capacitor_only_nets` built a local mapping from
case-folded native pin names to sets of exact net names. It now consumes the
read-only `NetlistPinNetIndex` from
`netlist_pin_assignments.netlist_pin_net_index`. The rule still owns fitted
component and symbol inventory, connector/capacitor classification, return
exclusion, ambiguous-assignment rejection, candidate ordering, and its bounded
review meaning. The shared index represents assigned pins only; no explicit
unconnected sentinel is introduced. No public report shape changed and no
module was split.

The behavior and architecture selection passed 40 tests, including the
case-variant ambiguous-pin regression and selected CLI/MCP parity against the
clean public template at `ed89536f0dbbcb013145af2994fef41b2250143e`. Ruff
check/format and targeted Pyright passed. No exact native KiCad lane ran.

## RS-485 label checks reuse the canonical pin assignment index (2026-11-08)

`rs485_line_label_mismatch_candidates` and
`rs485_data_direction_label_candidates` each built a case-folded
pin-to-exact-net-set map from `NetlistContract.nets`. Both now read the
read-only `NetlistPinNetIndex` from
`netlist_pin_assignments.netlist_pin_net_index`. The RS-485 rule owners retain
their transceiver and pin-function checks, signal-label role matching,
channel requirements, and candidate ordering. Case-fold aliases spanning
multiple exact nets remain ambiguous and are rejected; the index still
represents assigned pins only.

The focused behavior, architecture, and selected CLI/MCP parity tests passed
17 tests. Ruff check/format, targeted Pyright, and `git diff --check` passed.
No exact native KiCad lane ran, and no module split was made.

## Connector return-signal evidence uses the canonical pin index (2026-11-08)

`connector_return_signal_net.return_pin_protocol_signal_net_candidates` and
`ConnectorReturnProtocolSignalSource.__post_init__` previously called a local
`connector_pin_net_assignments` projection. That helper is removed; both
consumers use the read-only `NetlistPinNetIndex` from
`netlist_pin_assignments.netlist_pin_net_index`. Pin keys remain case-folded,
values retain exact native net names, and set-valued ambiguity still causes
assignments spanning multiple nets to be rejected. Connector inventory,
fitted and return-role checks, protocol-role recognition, mapped-coverage
exclusion, and candidate ordering remain with the connector-return owner. The
rule catalog now references the canonical index. No public report changes or
module split were made.

The focused behavior, architecture, catalog, and selected CLI/MCP parity
selection passed 22 tests. Ruff check/format and Pyright with the checkout's
Python 3.11 interpreter passed. No exact native KiCad lane ran.

## CAN TX/RX evidence reuses one canonical pin-index snapshot (2026-11-08)

`CanTxRxSameNetEvidence.__post_init__` used `_assignments` to scan
`NetlistContract.nets` separately for both endpoints and again for every
inventoried pin. The per-pin helper is removed. Validation now constructs one
read-only `NetlistPinNetIndex` from
`netlist_pin_assignments.netlist_pin_net_index` and reuses it throughout the
source check. Pin keys remain case-folded, exact net names remain the set
values, and missing or multi-net assignments remain excluded. The rule owner
still validates the fitted controller, complete native pin inventory, CAN
role and channel, electrical types, candidate projection, and report meaning.
The catalog now references the shared index; no public fields or module layout
changed.

A case-variant pin alias on a second net is covered as ambiguous. The focused
behavior, architecture, and catalog selection passed 105 tests. Ruff
check/format, targeted Pyright, and `git diff --check` passed. No exact native
KiCad lane ran.

## USB SuperSpeed lane-label review uses the exact pin assignment index (2026-11-08)

The lane-label scanner and source-evidence validator now consume
`NetlistExactPinNetIndex` from `netlist_pin_assignments.py` instead of building
the same pin-to-net projection locally. Exact native pin keys preserve the
existing `pin in pins` behavior; this route deliberately does not case-fold
pin identity. Net-name sets still collapse duplicate same-pin/same-net entries
and retain multi-net ambiguity, while unassigned pins remain absent. The
rule's native role recognition, unique-assignment requirement, source
validation, and report projection remain with their existing owners.

A focused architecture assertion guards both exact-index consumers and the
catalog reference. A case-variant pin regression guards the exact-key contract.
The selected behavior/architecture/catalog tests passed 107 cases, and the
docs-policy suite passed 13. Ruff, formatting, targeted Pyright, Rumdl, and
`git diff --check` passed. No exact native KiCad lane ran.

## Route thermal-via maps and resolved coverage as one PCB candidate input (2026-11-08)

Project preparation previously placed the authored `PcbThermalViaMap` and its
resolved `PcbThermalViaCoverageReport` in separate optional fields on
`PcbCandidateInputs`. They now travel together in the typed
`PcbThermalViaCandidateInputs` record. Normal preparation constructs that
record from the project policy and normalized coverage; the legacy candidate
adapter packs its former arguments into the same record.

The measurement translator consumes the coverage report from the group. The
explicit thermal-pad scope prompt consumes the authored map from that same
group. Its source-bound candidate evidence still retains the report and
selected entry; map identity and PCB source freshness remain the responsibility
of the upstream coverage policy. The separate map-scope prompt continues to
mean that an explicit exposed-pad pin lacks authored via scope; it does not
assert that vias are required or adequate.

Absence and authority remain unchanged: no map and no report resolve to
`NOT_REQUESTED`; an off rule resolves to `DISABLED`; a configured map without
current source-bound evidence resolves to `BLOCKED`; and only a matching
coverage report reaches candidate translation. No predicate, report field,
candidate order, or module layout changed.

The focused thermal-via, thermal-pad-scope, PCB candidate architecture, and
scanner-parity selection passed 65 tests with native and slow lanes excluded.
Ruff, formatting, targeted Pyright, and `git diff --check` passed. No exact
native KiCad lane ran.

### Native thermal-via request wire boundary

`thermal_via_pad_copper_request_set` converts the authored
`PcbThermalViaMap` into typed request records. Capture serializes those records
to a temporary JSON file and hashes the exact bytes. The assembled native
probe admits that file through named raw envelope, request, and span shapes;
each `TypeGuard` checks the exact key set before the parser validates values
and normalizes them into `ThermalViaPadCopperRequest` records. Request IDs are
case-insensitively unique, layer pairs are unique without direction
significance, and radii must be positive integers. The parser uses no generic
dictionary casts at this external input boundary.

No request path means an empty request list with no digest. A malformed
present file fails the native command before it can produce observations. A
valid probe reports the same request-byte digest in its snapshot; capture
compares that digest with the current temporary file before admitting the
snapshot's typed observations. The probe observation remains geometry
evidence, while authored-map coverage and source freshness remain owned by the
PCB coverage route. The wire schema, report fields, fingerprints, candidate
meaning, and approval boundary are unchanged.

## Route the complete PCB candidate group through its coordinator (2026-11-08)

`scan_pcb_candidate_inputs` now receives the prepared `PcbCandidateInputs`
record and dispatches measurement, requirement, inventory, thermal-pad-scope,
and prepared DRC findings through their current owners. It returns a typed
result containing those candidates and the peer identities derived from the
same group. Shared aggregation passes the group intact and merges the returned
peer keys with the bus result; it no longer opens PCB input fields or assembles
PCB candidates itself.

This is a composition boundary only. Rule predicates and report projections
remain with their theme owners, and the evaluation preparation/coverage path
continues to decide whether authored maps and source-bound reports are current,
blocked, disabled, or not requested. Candidate ordering after aggregation,
serialized findings, and compatibility keyword entry points are preserved.

## Return LED mapped-topology counts from the component owner (2026-11-08)

The component candidate result already owned oscillator-path counts, but shared
aggregation independently counted LED-current findings from the globally
flattened candidate list before constructing `MappedTopologyFindingCounts`.
`ComponentCandidateScanResult` now returns both component-owned mapped counts;
the aggregate route forwards the LED count to mapped-coverage evaluation.
`DesignLintCandidateScanResult` still recounts the complete final findings as
an integrity check, so a disagreement between owner counts and emitted
candidates remains an error. Coverage meaning, candidate ordering, report
serialization, and public compatibility calls are unchanged.

## USB 2.0 data-path endpoint assignment route (2026-11-08)

`usb_data_paths.usb_data_path_mismatches` receives the selected
`UsbDataPathMap` and the observed `NetlistContract`. When the map has
interfaces, it builds one typed, read-only `NetlistPinNetIndex` and reuses it
for connector and PHY pin checks. `_assigned_nets` case-folds the pin key,
then sorts the exact native net names so the existing one-net comparison,
mismatch ordering, and wording remain stable. A pin assigned to multiple
exact nets remains ambiguous and produces the same review issue; an absent pin
remains an empty assignment.

This route only consolidates the source projection. USB endpoint identity,
data-function roles, authored path topology, resistor and protection checks,
reference policy, finding order, and report fields stay with their current
owners. The source-bound map and admitted netlist remain separate inputs; this
index is derived from the observed netlist and does not become coverage or
project intent.

## Reuse the USB peer scan pin index for reference observations (2026-11-08)

`scan_usb_peer_reference_reviews` builds one `UsbPeerPinNetIndex` from the
observed native netlist. It now passes that same typed index to endpoint
reference-pin checks and to `usb_reference_net_component_observations`. The
standalone endpoint-reference helper retains an optional index parameter, so
existing facade calls continue to build their own index when no scan-owned
snapshot is available.

Reference-component observations compare the exact native net set for each
case-folded pin key. A component pin counts for one reference net only when
that set contains exactly the target net; assignments to multiple nets remain
ambiguous and excluded. This route does not infer component conduction,
reference bonding, PCB continuity, or authored intent. Report fields,
fingerprints, and catalog ownership are unchanged.

Validation also fixed the SuperSpeed-only dispatch path in
`usb_data_path_mismatches`: a map containing no USB 2.0 interfaces but one or
more SuperSpeed interfaces now reaches the existing SuperSpeed mismatch owner.
The focused USB peer/path and architecture selection passed 80 tests. No
module was split and no exact native KiCad lane ran.

## Component output-peer assignment route

`component_pin_types.fitted_output_pins_on_net` supplies output-capable peer
pins to BJT and MOSFET checks. It now uses the shared
`NetlistPinNetAssignmentsByPin` projection from
`netlist_pin_assignments.netlist_pin_net_assignments`. This tuple-valued
contract preserves case-folded pin identity, native net iteration order, and
duplicate occurrences. The peer check still accepts only the exact
single-occurrence tuple `(net,)`; absent assignments, assignments spanning
multiple nets, and duplicate occurrences remain excluded. Pin-type
classification, component fitting, candidate evidence, and report meaning
remain with their current owners.

## Debug connector pair source route (2026-11-08)

The generic SWD/JTAG connector-pair review receives the admitted
NetlistContract and builds one canonical, read-only NetlistPinNetIndex for the
scan. Endpoint recognition reuses that index for fitted IC pin assignments;
case-folded pin keys and exact native net names retain their existing meaning.
DNP references use a read-only set contract. Source-map contact checks accept
read-only sequences, and immutable role tables define SWD/JTAG aliases and
required pairs. A private accumulator groups contacts by connector and exact
net while retaining the recognized endpoint pairs for the existing typed
candidate and report adapters.

A complete source-matched connector role continues to suppress the generic
pair candidate. Native assignment ambiguity, endpoint role recognition,
source-map admission, candidate ordering, public evidence, and fingerprints
remain with their current owners. This route shares the canonical source
projection without changing the public report shape or splitting the module.

## Repeated signal pins use the shared pin assignment index (2026-11-08)

`component_repeated_signal_pins._repeated_signal_pin_groups` previously built
its own case-folded pin-to-net set from `NetlistContract.nets`. It now reads
`netlist_pin_assignments.netlist_pin_net_index`, the shared read-only
case-folded index. The scan still sorts exact native net names before storing
assignments in the typed repeated-signal records. Same-net duplicates remain
collapsed, and pins assigned to multiple exact nets remain ambiguous under the
existing candidate predicates.

The repeated-signal owner retains component and symbol inventory, connector
and DNP exclusions, function and electrical-type eligibility, source evidence,
and candidate meaning. No serialized report, ordering, fingerprint, or public
API changed. The architecture test requires this shared owner and rejects a
direct `observed.nets` projection in the scan.

## BJT checks use the canonical pin occurrence projection (2026-11-08)

`component_bjt_base_drive.bjts_with_direct_output_base_drive`,
`component_bjt_base_bias.bjts_without_visible_emitter_bias`, and the shared
`design_lint_component_bjt_terminals._fitted_bjt_role_mappings` each built a
case-folded pin-to-net list directly from `NetlistContract.nets`. They now use
the typed `NetlistPinNetAssignmentsByPin` view from
`netlist_pin_assignments.netlist_pin_net_assignments`.

The view retains native net iteration order and every occurrence, including a
repeated pin entry on the same net. Existing predicates still require exactly
one occurrence where they previously required a one-item list, so duplicate
occurrences and multiple exact net assignments remain ambiguous. BJT symbol
and role identification, output-peer recognition, resistor-path checks, and
candidate evidence remain with their existing owners. Base-bias still derives
reverse net membership and detects case-folded duplicate net names locally;
those projections support its fitted-peer and topology decisions, not pin
assignment lookup. No policy, candidate order, report, or public API changed.

## MOSFET same-net scans use the canonical pin occurrence projection (2026-11-09)

The MOSFET drain/source, gate/source, and gate/drain scans previously rebuilt
the same case-folded pin-to-net lists from `NetlistContract.nets`. They now
consume `NetlistPinNetAssignmentsByPin` from
`netlist_pin_assignments.netlist_pin_net_assignments`. The shared projection
preserves native net traversal order, exact net spellings, and every
occurrence, including repeated pin entries on one net.

Each predicate retains its existing exactly-one-assignment check, so missing,
multi-net, and repeated-occurrence pins remain unclassified. MOSFET role
recognition, fitted/DNP filtering, same-net comparisons, candidate evidence,
and report meanings remain with their current owners. No public report,
fingerprint, or module layout changes.

The focused MOSFET behavior, rule-owner, architecture, and canonical-index
selection passed 33 tests. Ruff check/format, targeted Pyright, Rumdl, and
scoped `git diff --check` passed. No exact native KiCad lane was needed for
this in-memory projection route.

## MOSFET gate checks reuse canonical pin occurrences (2026-11-09)

The direct-output gate-drive, gate-without-peer, and missing-source-bias
checks now read their case-folded pin assignments from
`NetlistPinNetAssignmentsByPin` instead of constructing local occurrence
lists. Exact net names and repeated assignments are preserved. Each rule keeps
its existing exactly-one-assignment condition, native peer-membership
observation, fitted/DNP and symbol checks, candidate evidence, and report
meaning. The original pin-spelling field in the gate-without-peer temporary
pair was unused after assignment lookup and is no longer carried.

The focused MOSFET gate behavior, ownership, candidate-evidence, and
canonical-index selection passed 78 tests. Ruff check/format and targeted
Pyright passed; no native KiCad lane was required for this in-memory route.

## Transformer winding checks use the canonical pin-net index (2026-11-09)

`design_lint_component_transformers._supported_transformers` previously built
a local case-folded pin-to-net set and a second fixed pin-number dictionary.
It now reads `NetlistPinNetIndex` from
`netlist_pin_net_assignments.netlist_pin_net_index` and projects the four accepted
pins directly into typed `TransformerPinNetAssignment` records.

This preserves the existing contract: repeated occurrences of a pin on one
exact net collapse to one assignment, while missing pins or assignments to
multiple exact nets keep the transformer unclassified. Winding grouping,
source evidence, findings, and report behavior remain with their current
owners. No public report or fingerprint changed.

The focused transformer behavior, candidate-evidence ownership, and canonical
pin-index selection passed 19 tests; the two transformer catalog-owner checks
also passed. Ruff check/format, targeted Pyright, Rumdl, and scoped
`git diff --check` passed. This in-memory route did not require a native KiCad
lane.

## Same-voltage IC supply review uses canonical pin occurrences (2026-11-09)

`component_power_input_domains.same_voltage_power_inputs_on_different_nets`
previously built a case-folded `dict[str, list[str]]` from the native netlist.
It now consumes `NetlistPinNetAssignmentsByPin` from
`netlist_pin_assignments.netlist_pin_net_assignments`.

The projection preserves exact net spellings, source traversal order, and
repeated pin occurrences. The rule still requires exactly one assignment for
each candidate supply pin, so a duplicate occurrence stays ambiguous. Function
classification, electrical-type checks, voltage-label parsing, split-domain
qualification, and report projection remain with their existing owners.

## RS-485 one-sided-open candidates keep typed evidence until report projection (2026-11-09)

`rs485_transceiver_pin_inventories` admits only a complete fitted IC pin
inventory with an explicit RS-485 identity, exact native pin functions, and
the canonical `NetlistPinNetIndex`. Its `one_sided_open_pair` method retains
the source inventory and accepts a pair only when one pin has exactly one
assignment and the other has none.

The D/DI/R/RO and A/B predicates keep their role vocabularies in their own
services. Each builds a theme-owned `Rs485Unconnected*Evidence` from the
source-validated pair; that record validates role identity and produces the
existing `CandidateEvidenceProjection`. The `Candidate.evidence` mapping is
created only at that report boundary. Do not add a second map wrapper or move
the rule-specific role decisions into the shared inventory owner.

`tests/test_rs485_unconnected_pin_inventory.py` checks source and report
semantics. The architecture regression requires each predicate to use the
canonical inventory, construct its typed evidence owner, and pass the owner's
projection to `Candidate` without reading raw net or pin-function maps.
The focused interface, evidence, marker, source, and behavior selection passed
65 tests. Ruff check/format, Rumdl, and scoped `git diff --check` passed. No
exact native KiCad lane was needed for this in-memory projection boundary.

## Connector footprint-peer coverage assembly route (2026-11-08)

The connector footprint-peer coverage builder previously accepted 22 separate
arguments. They represented four existing owners: the footprint-peer scan, its
netlist digest, `ConnectorPeerPinFindingCounts` derived from emitted connector
candidates, and seven typed named-pin evaluation results. The builder now
accepts one `ConnectorFootprintPeerPinCoverageInput`; its
`ConnectorFootprintNamedCoverageEvaluations` groups the seven named predicate
results by their connector theme.

The route removes scalar unpacking between the candidate/evaluation owners and
coverage assembly. It preserves the coverage status precedence, every report
field and count, and the external report shape. No lint predicate, catalog
owner, module boundary, or report schema changed. The connector architecture
test guards the grouped record fields and single-input builder boundary.

## Published report source evidence enters through typed domain routes

`DesignLintReport.findings_are_catalogued` used to forward twenty values as
separate keyword arguments to source-evidence validation. It now creates a
`SourceBoundEvidenceValidationInput` from the report's typed fields. The input
keeps source identity and finding completeness explicit, and groups netlist
coverage, connector return plus catalog identity, PCB inventory/clearance, and
heuristic coverage by the invariants they satisfy. Mapped-check runs remain a
separate named route.

The validator still checks the same source hashes, report netlist, coverage
rows, finding counts, and completeness conditions. The report schema and JSON
projection do not change. The architecture regression guards the route shape
and the types owned by the validator module. The public validation function is
now a coordinator with an explicit call sequence for authored-map identity,
external protection, netlist/connector coverage, connectivity snapshot, PCB
inventory, heuristic coverage, PCB measurement coverage, and mapped-check
runs. Each validator receives only its relevant typed evidence groups and
shared report identity/completeness context; rule-specific checks stay in the
matching validation function rather than accumulating in the coordinator.

`quality-gates.toml` maps the runtime validator to
`tests/test_design_lint_component_map_schema_evidence.py`, which directly
executes the source-bound path. The new architecture test inspects dispatch
shape and typed group signatures, so it remains a static ownership assertion
and is not counted as runtime source coverage.

`ConnectorCoverageReport.uses_interface_catalog` owns the decision that
catalog-backed project interfaces, entries, or catalog references require an
interface-catalog source. Preparation uses this property when comparing
coverage with the currently captured catalog identity. Aggregate report
validation now receives one `ConnectorCoverageSourceValidationInput` and
requires a non-blocked catalog-backed record to retain both its portable path
and digest. A blocked record may retain a partial catalog identity for
diagnosis; a report with no catalog-backed interfaces remains valid without
catalog identity. This closes the report-construction path that accepted
`COMPLETE` interface coverage with no catalog source while preserving the
serialized schema.

## PCB component inventory uses a typed evaluation request

`scan_pcb_component_inventory` previously flattened the observed netlist,
source digests and paths, six related policy modes, required-reference map,
and captured variant evidence into fifteen evaluator arguments. It now creates
a `PcbComponentInventoryCoverageInput`. The source identity, resolved
`PcbComponentInventoryRuleModes`, authored map, and optional captured
`PcbVariantPopulationCapture` retain their own names and types through the
inventory owner.

The existing `evaluate_native_component_inventory_coverage` function remains
a compatibility adapter for direct consumers and synthetic tests. The main
scanner calls `evaluate_component_inventory_coverage` with one typed request.
The exact source receipt, comparison behavior, and public report fields stay
unchanged.

## Peer coverage report reconciliation

The published report model now packages peer validation inputs in
`PeerCoverageValidationInput`. Its nested records separate the report's
netlist and finding-completeness context, digital-voltage/component-pin rule
coverage, and protocol-specific USB, serial, I2C, SPI, CAN, and RS-485 reference
reports. These remain the protocol owners' concrete types.

The validator still compares each report to the same netlist digest and
findings, and only requires candidate counts to match when findings are
complete. Duplicate rule IDs and an incomplete component rule set continue to
raise the same errors. This route changes no report fields, JSON, or scan
behavior.

## Control candidates preserve prepared netlist identity

The three control candidate source records—unconnected control inputs,
connected inputs without visible rail bias, and open-output bias gaps—now
retain the identical observed `NetlistContract` and the digest passed through
`ControlCandidateInputs`. Candidate preparation checks that the theme digest
matches the top-level candidate source digest before scanning. This keeps the
source identity attached to each typed record without copying the netlist or
adding it to the public `Candidate.evidence` mapping. The new context fields
are excluded from repr and equality, preserving the existing projection and
fingerprint behavior.

The focused control/evidence, candidate scanner/catalog parity, and
evaluation/parity selections passed 72 tests.
Ruff check/format passed, and Pyright reported zero diagnostics. The ten
configured Alphus v0.0.2 profiles retained their previous severity totals and
finding identities. The existing v0.0.3 `test-layout` concern remains deferred;
this route adds no Python path or source/test mapping contract. No report
schema, CLI/MCP surface, or module boundary changed, and no native KiCad lane
was needed.

## Open-output candidates reuse exact native pin assignments

`open_output_bias_gaps` previously rebuilt pin-to-net and net-to-pin maps,
lowercasing native net names while doing so. Case-distinct native nets could
therefore be merged and create a phantom open-output candidate. The check now
uses the canonical `NetlistPinNetIndex` and shared unique case-fold lookup for
source net names. Pins are accepted only when the shared index confirms one
exact native assignment; duplicate case-folded net names are omitted from
candidate evaluation. Candidate evidence and report fields are unchanged.

## Positive power-family lookup is a typed derived view (2026-11-09)

`positive_power_net_families` now returns the named, read-only
`PositivePowerNetFamiliesByNativeNet` mapping. Its keys preserve exact native
net names and its values use the closed `PowerFunctionKey` category type. The
only production consumer currently uses lookup to compare I²C pull-up rail
families.

This index is derived from `NetlistContract`; it does not replace or duplicate
the captured netlist evidence. The focused resistor-path, I²C family, and
architecture selection passed 11 tests. Ruff and targeted Pyright passed. No
candidate/report fields, CLI/MCP surface, or native KiCad behavior changed.

## Generated artifact projections use a named read-only path map (2026-11-09)

`expected_outputs_from_repository` is consumed by the generation coordinator
and the release preparation service. Both read the projected repository paths
and serialized bytes; neither mutates the returned map. The projection now
returns `ExpectedGeneratedFilesByRepositoryPath`, a read-only mapping from
`RepositoryPath` to bytes, backed by `MappingProxyType`.

The public `generation.expected_outputs` adapter still returns a mutable
`dict[str, bytes]` for compatibility. Generation still captures
`GenerationOutputInputs` and rechecks the captured sources before returning or
writing artifacts. Release preparation continues to pass its already captured
`ProductRepository`; generated files remain projections, not source evidence.
No output path, byte content, release report, or CLI/MCP behavior changed.

## Embedded schematic symbols use a named read-only span index (2026-11-09)

`schematic_library_symbols` returns embedded symbol names mapped to spans in
the same schematic source text. The scan coordinator passes this index to the
symbol body and pin geometry checks, and both consumers only read it. The
return contract is now `SchematicLibrarySymbolSpansByName`, backed by
`MappingProxyType`.

This is transient parse data, not independent source evidence. The scan still
owns the source text, path, and fingerprint, and duplicate embedded symbol
names still fail during parsing. The focused parser, symbol-body,
pin-proximity, candidate, and architecture selection passed 30 tests. Ruff
and targeted Pyright passed. All ten Alphus v0.0.2 profiles retained their
prior severity totals and reported no findings in the changed route files.
No report fields, CLI/MCP surface, or native KiCad behavior changed.

## Connector peer observed pin inventory (2026-11-10)

PART_ID peer scanning, all-open generic connector peer review, and peer-pin
coverage used the same source projection: group case-folded pin numbers by
case-folded reference across native pin-function entries, assigned nets, and
unconnected nets. That projection is now owned by
`netlist_observed_pin_numbers_by_reference` in `netlist_pin_assignments.py`,
with a read-only typed mapping contract. Each consumer still owns its peer
selection, pin-inventory comparison, and candidate/report behavior.

The projection records native presence only. It does not merge assigned and
unconnected states into one assignment value, and it does not include
electrical-type-only evidence. USB-C continues to use its dedicated view,
which retains exact assigned-net names and explicit unconnected-net labels.

The focused netlist, connector peer, and ownership selection passed 82 tests;
Ruff, formatting, and targeted Pyright passed. All ten pinned Alphus v0.0.2
profiles ran over a stable 2,908-file Python inventory. The route removed the
all-open peer complexity advisory; peer coverage retains its existing
complexity advisory. No report fields,
serialized output, CLI/MCP surface, or native KiCad behavior changed.

## Peer-reference checks share native pin-function lookup

CAN, I²C, SPI, serial, and shared return-pin review all need native pin-function
text keyed by case-folded pin name. The read-only `NetlistPinFunctionIndex`
projection in `netlist_pin_assignments.py` now owns that view. The protocol
scans pass the same projection into return-pin evidence instead of rebuilding
it for each endpoint; standalone USB peer evidence uses the same owner when it
does not receive a prebuilt view.

The view preserves the existing native function text and case-fold collision
overwrite behavior. It carries no assignment or electrical-type meaning, and
does not change source evidence, peer eligibility, findings, or report fields.

## Peer-reference checks share electrical-type lookup

The native pin electrical-type mapping already carried by
`NetlistPinEvidenceIndex` is now built by `netlist_pin_electrical_type_index`,
which returns the named, read-only `NetlistPinElectricalTypeIndex`. CAN, I²C,
SPI, and serial peer scans pass the captured view into shared return-pin
evidence instead of rebuilding it for each endpoint. The serial peer snapshot
declares the same type; standalone USB return-pin evidence uses the canonical
builder as its fallback.

Keys and native type values keep the existing case-folding and collision
overwrite behavior. Pin-function evidence remains a separate view, and no
assignment state or electrical-type provenance is inferred from this index.

The focused netlist, protocol peer-reference, and architecture selection
passed 116 tests. Ruff, formatting, targeted Pyright, Rumdl, and scoped diff
checks passed. No exact native KiCad lane was needed for this source-view route.

## Protocol same-net checks share electrical-type lookup (2026-11-10)

CAN, I²C, I3C, RS-485, serial-role, SPI, and USB same-net checks independently
reconstructed the same normalized pin-to-electrical-type map. Their candidate
functions now consume `netlist_pin_electrical_type_index` and its read-only
`NetlistPinElectricalTypeIndex` contract. This extends the existing owner used
by pin evidence and peer-reference evaluation; it does not add another map
builder or move protocol decisions out of their domain modules.

The projection keeps case-folded pin keys and electrical-type values, with the
existing last-value-wins behavior for case-folded key collisions. Native type
values are already trimmed by `NetlistContract`. Pin functions, net
assignments, provenance, and protocol-specific role decisions remain separate.
The architecture regression lists all eleven consumers and rejects another
local comprehension over `pin_electrical_types`.

The focused behavior selection passed 129 tests with two cases deselected;
Ruff, formatting, and targeted Pyright passed. All ten pinned Alphus v0.0.2
profiles were rerun on the unchanged 2,910-path inventory. Severity totals
and rule/path/line/severity identities matched the prior run; source-family
parser-budget messages were refreshed in the Alphus quality-gate scan record.
No new selector was enabled.

## Peer-pin scanners reuse native pin-function lookup (2026-11-10)

Component peer-pin analysis, connector PART_ID peer comparison, and connector
all-open peer review each built the same case-folded map of native pin-function
text. They now use the read-only `NetlistPinFunctionIndex` from
`netlist_pin_function_index`. The shared view preserves raw function text and
the prior last-value-wins behavior for case-folded key collisions.

This projection carries only native function text. Inventory completeness,
electrical-type normalization, assignment grouping, peer eligibility, and
candidate/report construction remain with their current owners. Architecture
coverage lists the three scanners alongside the existing peer-reference
consumers and rejects rebuilding a local pin-function map.

The focused peer and architecture selection passed 138 tests with two skipped;
Ruff, formatting, and targeted Pyright passed. No module split or report,
CLI/MCP, or native KiCad behavior change was made.

## Component peer scans retain candidate source identity (2026-11-10)

Prepared design-lint inputs could carry component peer-pin scans computed for
one netlist alongside a different candidate netlist. The scan collection now
retains its optional netlist digest, and both the peer evidence coordinator and
the candidate scanner's fallback path pass the active digest when creating the
scans. `DesignLintCandidateInputs` rejects a precomputed scan bundle whose
digest differs from its own; callers without a source fingerprint retain the
existing digest-free direct-scan path.

The source identity regression covers both a stale digest rejection and a
matching digest admission. This route only binds derived scan output to the
source used by prepared evaluation; it does not change scan predicates,
candidate fields, report serialization, or electrical review meaning.

The compatibility candidate adapter's `LegacyCandidateArguments` TypedDict
also now declares the optional `pcb_thermal_via_map` keyword with the
PCB-owned `PcbThermalViaMap` type. The adapter already transferred that value
into `PcbThermalViaCandidateInputs`; the correction makes the declared input
contract match the consumed route and keeps the adapter statically checkable.

The focused peer-input, candidate-parity, component-peer, and peer-coverage
selection passed 38 tests. Ruff check/format and targeted Pyright passed; all
changed production and test files report zero Pyright diagnostics. The
v0.0.2 re-scan kept every severity total.

## Peer-protocol scans retain candidate source identity (2026-11-10)

`prepare_evaluation` copies the active netlist digest into
`PeerCandidateInputs` before producing the cached digital-voltage,
USB-reference, and serial-reference scans. `PeerCandidateScanInputs` passes
that identity to direct scan coordination. The scan request and the complete
candidate bundle both reject a peer scan group whose digest differs from the
candidate netlist. The legacy adapter supplies the same digest when it builds
the group. Digest-free direct use remains available when the caller has no
source fingerprint and both sides omit it.

The focused regressions cover stale digest rejection at both admission
boundaries. Eight focused peer, candidate-parity, component-peer,
peer-coverage, USB-peer, and schematic suites passed 60 tests. The production route is
strictly typed. No peer predicate, finding payload, or report serialization
changed, and the route stays within its current domain owner.

## Schematic geometry scan issues are immutable after capture (2026-11-10)

`SchematicGeometryScan.unsupported_by_rule` is a rule-ID-to-issue-text mapping
on a frozen scan record that also carries the source path and digest. The
mapping was still caller-owned and mutable, so later edits could change the
scan's per-rule unsupported evidence after capture. The geometry-types owner
now names this contract `SchematicGeometryUnsupportedByRule`, copies its issue
tuples, and freezes the mapping when a scan is constructed. The helper that
marks every rule unsupported returns the same read-only route.

This is derived scan status bound to the existing source identity; it does not
change the source evidence, unsupported-rule selection, coverage conversion,
or report JSON. Hierarchical aggregation can continue building local mutable
accumulators and hands a stable mapping to each completed scan. Regressions
cover caller-map isolation, rejected mutation, and independent empty defaults.
No facade, module boundary, or size threshold changed.

The schematic hierarchy, coverage, MCP parity, and architecture selection
passed 21 tests with the separate clean public template checkout configured.
Ruff, formatting, production Pyright, Rumdl, and `git diff --check` passed. All
ten pinned Alphus profiles and plans retained their prior severity totals; no
finding appeared on either changed Python file. No exact native KiCad lane ran.

## Evaluation policy indexes retain typed keys and snapshot ownership (2026-11-10)

Preparation previously stringified `DesignLintRuleId` keys when it built the
override index. The frozen `DesignLintEvaluationPreparation` then held mutable
dicts for rule overrides, exact-fingerprint ignores, default modes, and source
hashes. Peer coverage received that override map, while mapped-topology
coverage rebuilt another map from policy rules.

The policy route now defines `DesignLintRuleMode`, `DesignLintRuleModes`,
`DesignLintRuleOverrides`, and `DesignLintIgnoreIndex` at their domain owners.
Preparation builds the rule-override index once with `DesignLintRuleId` keys;
it keeps ignore keys as `Digest` values. `DesignLintEvaluationPreparation`
copies and freezes all four mapping fields at construction. Peer and
mapped-topology coverage consume the same prepared override index, so all
coverage decisions use the same policy snapshot.

This changes no project-policy format, candidate ordering, coverage status,
fingerprint, report field, or public adapter. Regression tests cover copied
snapshot isolation, rejected mutation, and mapped-coverage override
propagation. The change extends SA-01's explicit evidence/policy routing and
SA-04's reviewable disposition semantics; it does not split or move modules.

## One policy index spans inspection and evaluation (2026-11-10)

`inspect_design_lint_request` creates one `DesignLintPolicyIndexes` value from
the loaded `DesignLintPolicy` and passes it through schematic capture, PCB
capture, STM32 and mechanical-edge checks, and `DesignLintEvaluationRequest`.
PCB inventory mode resolution and both PCB coverage normalizers consume that
same value. Evaluation preparation verifies that it belongs to the request's
policy before using its typed rule and ignore indexes.

`mode_for(rule_id, default)` is the shared rule-mode decision. Direct helper
calls may omit the index and receive one derived from their policy argument;
passing a different policy/index pair raises `ValueError`. Report assembly
still serializes the authored override tuple. This index expresses policy
selection only: source hashes and native evidence keep their existing
independent freshness checks.

## Mapped candidate reports retain netlist identity

The mapped-coverage candidate group carries reports produced by external
protection, crystal-network, regulator-feedback, signal-divider, and RC-filter
coverage resolvers. Each configured report records the normalized netlist
digest it evaluated. The group carries the digest for the candidate netlist,
and `DesignLintCandidateInputs` requires that group digest to equal the
top-level candidate digest, matching the admission checks already applied to
bus, control, peer, component-peer, and STM32 inputs. Actionable mapped reports
with a different digest are rejected. A stale report normalized to `BLOCKED`
remains attached with its original digest so the evaluation report can explain
the evidence gap without allowing its rows to act as current coverage.

The evaluation-preparation path supplies the digest from the admitted native
coach. The compatibility adapter forwards its existing digest when present.
Reports without a source digest remain representable as unconfigured or
blocked evidence; they cannot establish positive coverage. Legacy inputs may
omit the group and parent digest, while prepared evaluation supplies the
admitted coach digest. This keeps current-source identity on the typed group
while preserving blocked stale-report provenance. Candidate predicates and
serialized evidence stay unchanged.

## Connector coverage retains its native netlist identity

`connector_coverage_from_project` receives the admitted coach's netlist digest
and stores it on `ConnectorCoverageReport`, alongside the existing
interface-catalog digest. Evaluation preparation checks that identity before
the report reaches return-distribution evaluation or connector candidate
services. When a source-bound report names another or unavailable netlist, the
resolver returns `BLOCKED`, preserves the report's original digest and
catalog context, and removes the stale pin rows. The request, candidate input,
and final report use that normalized report.

Candidate-bundle and final-report validation require every active connector
report to carry the enclosing netlist digest. Evaluation blocks an unbound
legacy connector report when the current digest is known and clears its source
rows; digest-free direct use remains compatible only when both report and
caller lack a source identity. The project-inspection producer always supplies
the captured digest.

## Complementary alias resolution source and policy identity

`ComplementaryPinFunctionAliasResolution` now carries the native netlist and
its optional digest, plus the digest of the validated authored alias map. Its
symbol index is copied into a read-only mapping at construction. Candidate bus
inputs reject a resolved alias set whose captured netlist differs from their
current source. Prepared evaluation also checks the resolution against the
active policy map and requires the candidate scan and report-preparation paths
to use the same resolved value.

Direct compatibility calls can remain unbound when no digest is available;
when a resolution retains the observed netlist, its normalized source must still
match. No predicate, finding field, report schema, CLI/MCP output, or module
ownership changed. The source-binding regression is in
`test_design_lint_complementary_alias_source_binding.py`.

The scoped regression selection passed 46 tests. Pyright, Ruff, format,
Rumdl, and the scoped diff check passed. All ten configured Alphus v0.0.2
profile plans also passed; current results and the upstream ref comparison are
recorded in [ALPHUS_QUALITY_GATES.md](ALPHUS_QUALITY_GATES.md).

## PCB decoupling coverage binds its map and native sources

`PcbDecouplingCoverageReport` retains the map digest, netlist digest, board
path/digest, and native snapshot/tool provenance captured by its producer.
Preparation now compares active coverage with the current
`DesignLintPolicy.pcb_decoupling_map`, the admitted coach netlist digest, and
the current board entry in `SourceHashInventory` before it reaches candidate
evaluation or report assembly.

A map, netlist, or board mismatch becomes `BLOCKED`; the blocked result carries
the current authored-map digest and issue text, and removes stale measurement
entries and source fields. When a configured map has no measurement report,
the `BLOCKED` report carries that same current map digest. Rule mode `off`
produces `DISABLED`. Missing-native-evidence reporting consumes the already
normalized report so the regular and blocked paths use the same identity
decision.

The source-current path remains unchanged: a matching report can still supply
its measurements to the existing decoupling candidate predicate. The route
adds no threshold or electrical interpretation and changes no report schema.
Synthetic regressions cover changed-map/unchanged-netlist, changed netlist,
changed board, absent evidence, and the existing valid mapped cases; the
existing hash-seed probe remains stable.

## Track-width coverage binds map, netlist, and board source

`PcbTrackWidthCoverageReport` already carries the authored map digest, board
path and digest, and native netlist digest. Before this route, evaluation
passed the optional report directly to measurement candidate translation, so
stale coverage could be interpreted against a different track-width map or
native source.

The policy owner now normalizes track-width evidence with the other mapped PCB
coverage. It compares the report with the active policy map, coach netlist,
and board source inventory before candidate translation. Stale evidence is
`BLOCKED` and its measurements are cleared. A configured map without a report
is blocked with the current map digest; an active report without a current map
is blocked. When a current report is supplied with rule mode `off`, it still
reaches disposition as `RULE_OFF`, preserving the existing review receipt.

The route changes no width threshold, finding evidence, report schema, or
module boundary. Regressions cover changed map, netlist and board identities,
missing map/report states, valid measurements, and the mode-off disposition.

## Mapped PCB geometry reports bind the current netlist

Switching-loop, reference-plane, and protection-path coverage already records
the native netlist digest in its source-bound report. Their evaluation
normalization checked the authored-map and board digests, however, without
comparing that netlist digest with the admitted coach. A schematic/netlist
change with an unchanged board could therefore leave prior pad and net
measurements available to candidate translation.

The shared PCB source-binding owner now defines the typed identity contract
for mapped coverage: board path, board digest, and native netlist digest. Its
source check reports the first stale input with a typed reason. Switching-loop,
reference-plane, protection-path, track-width, keepout, RF-antenna,
touch-pad-clearance, and thermal-via coverage all use this check against the
current coach and board inventory. Decoupling coverage now uses the same
owner as well. The separate differential-pair and signal-path DRC routes keep
their source-inventory comparison because their evidence includes native DRC
and project files beyond the netlist and board pair.

A map or source mismatch becomes `BLOCKED`, retains the current map digest and
a route-specific explanation, and clears measured entries before candidates
or report assembly consume the coverage. Synthetic regressions change only the
coach netlist while preserving map and board identity, then verify blocked
status and removed entries across the affected geometry routes. This adds no
geometry predicate, map schema, report field, or module split.

The final design-lint report also requires comparable PCB coverage records to
name one portable board path, one board digest, and one exact KiCad version and
image pair. Equal board bytes at a different project path do not merge two
source identities into one report.

Scanned `COMPLETE` and `INCOMPLETE` PCB coverage must also match the board
digest recorded for that path in the report's source inventory. Missing or
different inventory entries reject report construction. Explicitly
source-identity-blocked component-inventory diagnostics remain blocked evidence
and are not treated as measurements of the current board.

## Required-fitted PCB coverage binds the active policy map

The native component-inventory scan records the required-fitted map digest in
its nested coverage report. Evaluation can also receive a previously produced
`PcbComponentInventoryCoverageReport`; it previously forwarded that report to
candidate translation without comparing the nested digest with the current
policy map. Reusing a report after editing the map could therefore preserve
mismatch rows evaluated against the old requirement.

`design_lint_pcb_component_inventory_policy.py` now binds that nested coverage
to the current map and resolved rule mode before candidate translation. A map
mismatch or missing active coverage becomes `BLOCKED` with mismatch rows
cleared; rule mode `off` produces `DISABLED`. Other inventory findings and
their source receipt stay intact. The route adds no predicate, map schema,
report field, public adapter, or line-driven split.

Ruff check and formatting passed; project-wide Pyright reported zero
diagnostics. No test suite or native KiCad lane was run for this route. The
fresh Alphus scan is recorded in the
[quality-gate guide](ALPHUS_QUALITY_GATES.md).

## PCB inventory binds the current board and netlist before candidate translation

Evaluation also accepts a previously prepared
`PcbComponentInventoryCoverageReport`. The fitted-reference map binding did
not verify the outer report's native netlist and PCB source against the
current `ContractCoachReport`; a same-netlist report from an edited board
could therefore preserve old placement, DNP, value, pad-net, board-only, or
required-fitted candidates.

`bind_component_inventory_source_identity` now checks the report's netlist
digest and requires the coach to provide a current source-hash inventory whose
board path and digest match the report. An empty inventory, missing board
entry, or changed digest changes the report to `BLOCKED` and clears comparison
rows. Complete nested
variant, board-only, value, pad-net, and required-fitted results are also
blocked before candidate translation. Cross-report PCB identity validation
does not treat a report blocked for this source mismatch as active evidence.
The existing fitted-reference map check still binds nested requirements to
the current policy.

Direct compatibility evaluation with no source-hash inventory now blocks a
supplied complete PCB inventory report because it cannot prove that the board
receipt is current. Canonical project inspection supplies the source
inventory used for the board check. Other evidence routes remain independent.

Regressions cover matching board identity, an empty source-hash inventory, a
changed board digest, a missing board entry, a changed netlist, and CLI/MCP
parity with source-matched synthetic evidence, plus cross-process hash-seed
determinism for the shared fixtures. No report schema, rule predicate, or
module boundary was changed.

## Electrical-contract heuristic coverage binds the active source

Control-bias and I2C pull-up coverage each retained the electrical-contract
path and digest, but evaluation compared only their native-netlist digest.
Their candidate adapters could also honor `COVERED` rows without a current
contract identity. A same-netlist report produced from an earlier contract
could therefore suppress a review prompt after the contract changed.

Canonical project inspection now creates one typed
`ElectricalContractSourceIdentity` from the configured contract's
repository-relative path and current digest. Evaluation routes it through
`DesignLintEvaluationRequest`; the control and I2C admission owners compare
both path and digest before accepting covered rows, while retaining their
existing native-netlist check. `electrical_contract_source_binding.py` owns the
shared identity comparison. Direct evaluation without the current identity
blocks positive coverage, and direct candidate scans without it leave the
control or pull-up prompt open. Stale covered I2C voltage rows are surfaced as
open review prompts in those candidate-only routes.

The regressions cover exact identity, missing identity, changed path, changed
digest, and the low-level candidate adapters for both coverage themes. No
coverage or report schema changed, and the route does not require a module
split.

The source-binding, project-inspection, and theme regression group passed 127
tests; the focused I2C and control CLI/MCP parity group passed six with the
separate public template checkout configured. Ruff and formatting passed for
the touched Python files, project-wide Pyright reported zero diagnostics, and
the updated routing docs passed Rumdl.

## External-protection coverage binds reused contract dispositions

External-protection coverage may include `HANDLED_BY_EXISTING_CONTRACT` rows
for pins whose USB-C protection disposition belongs to the electrical
contract. The report also retains that contract's path and digest. Admission
previously checked the native netlist and external-protection map, but did not
compare the retained contract identity with the current evaluation identity.

The external-protection resolver now receives the current
`ElectricalContractSourceIdentity` already carried by
`DesignLintEvaluationRequest`. If a report carries an electrical-contract
identity, or any row claims contract disposition, both path and digest must
match the current source. A missing, stale, or path-mismatched identity blocks
the report and clears its entries before candidate generation. Coverage with no
contract identity and no contract-derived rows remains independent of the
electrical contract. This changes no report schema or protection predicate.

Regressions cover matching identity, stale digest, changed path, missing
current identity, and contract-independent coverage. The route remains inside
the existing source-binding owner and external-protection admission service;
no module split was needed.

## Connector coverage binds its interface catalog identity

`ConnectorCoverageReport` already retained an interface-catalog path and
digest, but evaluation only required its native-netlist digest. A cached
catalog-backed report could therefore retain active connector rows after the
catalog changed when the netlist stayed the same.

`InterfaceCatalogSourceIdentity` now names the current catalog path and digest.
`DesignLintEvaluationRequest` carries it separately, and the connector
coverage binding owner compares both source identities before passing rows to
candidate evaluation. A missing current identity or a changed catalog path or
digest blocks catalog-backed coverage, clears its derived entries, and keeps
the original catalog receipt for diagnosis. Connector inventory coverage that
does not use an authored interface catalog remains valid without this binding.

Canonical project inspection supplies the identity from the catalog captured
for connector coverage and retains its final on-disk freshness recheck. The
public typed `design_lint.evaluate_request` route accepts the
`DesignLintEvaluationRequest` with that identity. The legacy `evaluate`
adapter remains source-compatible and cannot accept current catalog identity;
catalog-backed coverage passed through it stays blocked. Callers that need to
evaluate catalog-backed coverage use the typed request route. The report
schema, finding predicates, CLI/MCP surfaces, and public serialization remain
unchanged.

The component-coverage routing, map-identity, project-source-freshness, and
connector CLI/MCP parity selection passed 42 tests. Ruff check and formatting
passed, and project-configured Pyright reported zero diagnostics. The stable
Alphus v0.0.2 scan completed all ten profile plans over 2,942 Python paths;
source content and path inventory remained unchanged during the scan. No
module split or line-count threshold change was made. Full CI and the exact
native KiCad lane were not run.

The public design-lint facade now exports `DesignLintEvaluationRequest` and
`evaluate_request`, so typed callers can supply the current interface-catalog
identity without extending the compatibility adapter's positional signature.
Generic CAN, debug, Ethernet, I2C, I3C, RS-485, UART, and SPI controls now bind
their synthetic coverage to both the current netlist digest and an independent
catalog fixture path/digest. Explicit not-applicable controls also carry the
current netlist digest. The generic connector and coverage-routing selection
passed 71 tests; Ruff, formatting, and targeted Pyright passed. No coverage
binding was weakened and no module was split.

The legacy evaluator's keyword tail is described by
`LegacyDesignLintEvaluationArguments`. It includes the
`electrical_contract_source_identity` keyword that the adapter already forwards,
alongside its retained PCB candidate keywords. The current STM32 IOC source
hash inventory and current interface-catalog identity remain available only on
`DesignLintEvaluationRequest`; legacy calls supplying STM32 or catalog-backed
coverage without those current identities stay blocked. Use
`design_lint.evaluate_request` when those source identities are available.

## Schematic geometry requires current native source hashes

`SchematicGeometryScan` carries a self-consistent source-tree digest and
per-file bindings. Evaluation compared those bindings with the native
source-hash inventory only when that inventory was non-empty. An active scan
could therefore be treated as current by a direct evaluator request that had
no current native source identity to compare against.

The schematic coverage owner now blocks active scanned coverage when current
native source hashes are missing. It still verifies the scan's internal tree
digest, then compares every bound source path and digest with the current
inventory. Disabled geometry remains disabled without requiring source
identity. Project inspection already supplies the native source hashes; direct
evaluation callers must supply them when they provide an active schematic
geometry scan. No candidate predicate or report schema changed.

The schematic connectivity, coverage, readability, text, and candidate-scanner
parity selection passed 41 tests. The schematic-hierarchy CLI/MCP parity case
passed against the separate public template checkout. Ruff and formatting
passed, and targeted Pyright reported zero diagnostics for the production
owner. Full CI and the exact native KiCad lane were not run.

## Component-role resolution binds the current netlist and role map

`ComponentRoleResolution` previously retained an unguarded mapping from
references to role bindings. A prepared evaluation could reuse that mapping
after the observed netlist or authored component-role map changed, because the
preparation record did not revalidate its source identity.

The resolution now snapshots its mapping as read-only and retains the exact
observed netlist contract, native-netlist digest, and authored role-map digest.
Evaluation preparation requires those identities to match its current coach
observation, policy map, and netlist digest before role bindings are used; it
also rejects a manually constructed resolution that lacks its observed
netlist. The unconfigured-map route still records the current netlist identity,
while an absent role map remains valid. No finding predicate, report schema,
or tool surface changed, and the change required no module split.

Focused source-binding, component-rule, preparation-identity, and architecture
regressions passed 74 tests; a second selection covering battery, crystal,
decoupling, and IC-decoupling routes passed 52 tests. Ruff, formatting, and
project-configured Pyright passed for the changed Python files. A post-fix
Alphus v0.0.2 re-sniff found no new or removed finding identities. Full CI and
the exact native KiCad lane were not run.

## Design-lint requests snapshot PCB DRC candidate sequences

`DesignLintEvaluationRequest` is a frozen dataclass, but its PCB custom-DRC and
native-DRC candidate fields were only annotated as tuples. A caller could pass
lists at runtime, then mutate those lists after request creation while
preparation retained the same collections.

The request now snapshots both sequences to tuples in `__post_init__`, at the
typed evaluation boundary. Candidate order and contents are unchanged, and
this does not claim that caller-supplied DRC candidates themselves have been
revalidated against a current project checkout. It closes the mutable-container
handoff without changing DRC predicates, finding/report fields, or tool
surfaces; no module split was needed.

The immutability regression plus the PCB candidate-input, custom-rule, and DRC
policy selection passed 48 tests. Ruff, formatting, and project-configured
Pyright passed for the changed production module. The post-change Alphus
v0.0.2 re-sniff retained all ten profile finding identities; the separate
quality-gate guide records its counts and gate review.

## Contract-coach project provenance and netlist content identity

Evaluation preparation blocks a `ContractCoachReport` whose project ID differs
from the requested project when project-bound source hashes or a native-summary
path are present. `netlist_sha256` identifies netlist content, but does not by
itself establish which project produced it. A digest-only synthetic coach
therefore remains unbound and can proceed through lower-level preparation;
cross-project source hashes and native-summary evidence remain blocked. A
regression covers both sides of this boundary.

SPI, serial, RS-485, and digital-peer project contexts now store their
electrical-contract provenance in the typed `ElectricalContractSourceIdentity`
record. Their `source_path` and `source_sha256` compatibility properties remain
read-only. The source identity is used for admission and inspection freshness
checks without changing lint predicates or CLI/MCP payloads.

## Direct PCB DRC candidate admission

The inspection route attaches a `PcbDrcCandidateSourceIdentity` built from the
selected project's ID, kind, exact KiCad version, and the source hashes already
captured by contract-coach inspection. `DesignLintEvaluationRequest` snapshots
that identity and the authored-rule and native-DRC candidate tuples. Preparation
checks the identity against the requested project and coach inventory, then
checks each typed candidate's retained source paths, digests, project kind, and
KiCad version before translating any PCB candidates.

`design_lint_pcb_drc_candidate_binding.py` owns this admission check and the
source-input projections for custom-rule, global-severity, exclusion, and
mechanical-edge candidates. Missing, unrecognized, or stale DRC provenance
returns a blocked report. Other legacy candidate tuples continue through their
own catalog and disposition checks. Direct evaluation does not reopen source
files; full project inspection remains responsible for capturing and checking
the current files before it builds this identity. This route does not rerun
native DRC or establish electrical approval.

## Resolved coverage stays grouped through report input

Preparation already emits `DesignLintResolvedCoverage`, a typed group for the
normalized schematic, component, connector, heuristic, STM32, and PCB coverage
records. The report-input adapter had been unpacking that group into a set of
independent coverage fields before calling the final report assembler. This
duplicated the route inventory and made each new coverage member require a
parallel edit at the stage boundary.

`DesignLintEvaluationReportInput` now carries `coverage` as
`DesignLintResolvedCoverage`. `evaluation_report_input` passes the prepared
record intact; `assemble_design_lint_report` reads its members and flattens
them only when projecting the stable public `DesignLintReport`. The blocked
disposition projector already reads the same prepared group. Thus internal
coverage ownership stays grouped through report preparation while public JSON,
field names, fingerprints, statuses, and CLI/MCP behavior remain unchanged.

An architecture regression guards the typed field and the intact handoff. The
evaluation identity, peer-context source binding, report-model, and CLI/MCP
parity selection passed 27 tests against the separate public template
checkout. Ruff, formatting, project-configured Pyright, and `git diff --check`
passed. No module split or public report schema change was needed.

## Finding disposition stays grouped through report input

Finding-mode resolution returns `DesignLintFindingDisposition`, which carries
the seen fingerprints, final findings, and an optional issue that blocks
normal report assembly. The evaluator handles a blocked disposition before
it builds a normal report input, but the report-input adapter had split the
successful record into separate `seen` and `findings` fields.

`DesignLintEvaluationReportInput` now retains `disposition` as the typed
record. The adapter rejects a disposition containing a blocking issue, and
the report assembler reads its seen fingerprints and findings from that
record. The public report still receives the same flattened fields at its
projection boundary. The existing evaluator branch continues to assemble a
blocked report with the issue and its next actions.

## Peer binding and policy outputs remain grouped through report input

Electrical-contract peer-context admission returns
`ElectricalContractPeerContextBinding`, which owns both the admitted
protocol-specific contexts and any stale-source issues. Preparation now
retains that result and asserts its admitted rosters and scan inputs are the
ones used to build candidates. Peer scan evidence no longer duplicates the
binding issue tuple. `DesignLintEvaluationReportInput` carries the binding
record intact; the public report projection reads its issues to retain the
existing blocking status and next action.

Finding disposition now owns the stale-ignore records derived from the frozen
ignore index and observed finding fingerprints. The report input no longer
receives the complete project policy. It carries the prepared typed rule
override index instead, and the report assembler preserves policy order when
projecting that index to the existing public tuple. This keeps peer-source
admission, ignore freshness, and rule overrides tied to their stage owners
without changing report JSON or CLI/MCP behavior.

## Source identity and connector coverage stay grouped through report input

The resolved-coverage record owns connector coverage through preparation and
report assembly. Preparation asserts that connector candidate inputs retain
the same coverage object bound to the request. This prevents a report from
combining an otherwise valid connector candidate with coverage resolved from
a different request.

`DesignLintEvaluationReportInput` now carries `ReportSourceIdentityEvidence`
as a typed record containing the selected project identity, immutable source
inventory, and coach netlist digest. The evidence record copies and freezes
its source-hash mapping through the canonical path-digest freezer, so the
report boundary does not retain a caller-owned mutable identity map. Native
summary and status remain explicit native-evidence inputs because they have
separate provenance and availability semantics. Normal and blocked report
assembly read connector coverage from the resolved-coverage group and flatten
it only at the public report projection. Public report fields, JSON, statuses,
and CLI/MCP behavior are unchanged.

The focused report-route and connector-coverage selection passed 70 tests;
Ruff, formatting, project-configured Pyright, and `git diff --check` passed.
No module was split. Full CI and the exact native KiCad lane were not run.

## Preparation outcome is exclusive

Preparation can either return a fully prepared evaluation context or stop with
an early blocked report. `DesignLintEvaluationPreparationResult` represented
both branches as independent optional fields, so callers could receive an
empty result or conflicting prepared and report values even though production
constructors use exactly one branch.

The result record now rejects both invalid combinations. Source-binding,
coverage-binding, and missing-evidence paths retain their early report; a
successful preparation retains its context. This makes the stage boundary
unambiguous without changing the report's public schema or status semantics.

The focused result-state suite passed three tests, and the producer, source
binding, coverage, and report-input selection passed 72 tests. Ruff,
formatting, project-configured Pyright, and `git diff --check` passed. No
module was split.

## Heuristic coverage absence is normalized at preparation

Legacy evaluation requests may omit control-input bias and I2C pull-up
coverage. Preparation previously kept those absences as `None` in
`DesignLintResolvedCoverage`; theme adapters converted them to
`NOT_CONFIGURED`, and report assembly repeated that conversion. A prepared
route could therefore carry a different state from its theme input.

Preparation now normalizes each missing input once to its explicit
`NOT_CONFIGURED` model. The resolved-coverage record requires both models,
the candidate inputs retain the same instances, and report assembly reads the
records without another absence fallback. Stale or otherwise supplied coverage
continues through its existing source-binding checks. This changes only the
internal prepared-state contract for normal reports. Blocked-disposition
reports now also retain supplied heuristic coverage instead of emitting the
default `NOT_CONFIGURED` values.

The focused preparation and report-route selection passed 48 tests, including
missing and pending coverage on normal and blocked paths. Ruff, formatting,
targeted Pyright, Rumdl, and `git diff --check` passed. Full CI and the exact
native KiCad lane were not run.

## Native PCB probe request boundary

Three source-bound measurements cross a JSON boundary into the isolated native
KiCad probe: access surfaces, touch-pad clearance, and thermal-via pad copper.
`pcb_return_path_capture.py` serializes their typed request sets, records the
exact request-file digests, and passes the files to the probe. The native
readers validate the exact object keys and value types before constructing
their internal request records. Their raw `TypedDict` shapes and guards live
beside the corresponding reader in `native_pcb_probe_access.py.in`,
`native_pcb_probe_touch_clearance.py.in`, or
`native_pcb_probe_thermal_vias.py.in`.

| Request route          | Native admission contract                                                                                                                                                              | Empty/absent meaning                                                                           |
| ---------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| Access surface         | Exact envelope and row keys; non-empty endpoint, net, and side; endpoint has one reference/pad separator; only `front` or `back`; endpoint/surface pairs are case-insensitively unique | No file means no access measurement; a supplied empty request set is invalid                   |
| Touch-pad clearance    | Exact envelope and row keys; non-empty string fields; positive integer minimum clearance, with booleans rejected; request IDs are case-insensitively unique                            | No file means no touch measurement; the reader preserves acceptance of a serialized empty list |
| Thermal-via pad copper | Exact envelope, request, and span keys; non-empty identities; positive integer center limit; non-empty, distinct, unique layer spans; request IDs are case-insensitively unique        | No file means no thermal-via measurement; a supplied empty request set is invalid              |

The readers hash the exact input bytes. The native snapshot returns that digest
for each request family; capture checks the returned digest against the file
it serialized and checks the board source digest before accepting the snapshot.
Thus each observation is tied to the exact request document and authoritative
board used by that native run. Missing request files remain distinct from
empty or invalid supplied documents according to the route-specific rules
above. Public snapshot and report fields are unchanged by this parser work.

## Project policy identity survives early blocked reports

Project inspection places `ProjectPolicySourceIdentity` on the typed evaluation
request after successfully reading the project manifest and lint policy. Some
preparation failures return a blocked report before normal report-input
assembly, and inspection can also block after capture when a source changes
during the run. Those exits must still identify the manifest and policy whose
contents were observed when the request started.

The evaluator now projects the request identity at its single report-return
boundary, covering prepared reports, missing-evidence reports, disposition
blocks, and assembled reports. Project-inspection exceptions use the same
report-model projection with the captured identity. The projection preserves
an identical identity, rejects a conflicting one, and revalidates when it adds
the identity; partial manifest/policy triples remain invalid. If manifest or policy bytes
cannot be read and hashed, no identity is claimed. The existing flattened
fields and JSON schema remain unchanged.

## Aggregate report policy semantics

The aggregate `DesignLintReport` retains findings alongside rule overrides and
stale ignores. Preparation resolves these records coherently, but a directly
constructed or restored report could previously bypass that relationship. A
reproduction accepted a `RULE_OFF` finding in review mode, a finding mode that
disagreed with the catalog, a stale ignore that matched a reported finding,
and duplicate policy records.

Report validation now delegates those checks to
`validate_report_policy_semantics` with one frozen, slotted
`ReportPolicySemanticsValidationInput`. Finding modes must agree with a known
override or catalog default; `off` mode and `RULE_OFF` disposition must agree;
ignored findings retain a reason; rule-off reasons match their override; and
stale ignores are unique and do not overlap current finding fingerprints.
The validator builds an immutable `DesignLintReportPolicyIndex` from only the
catalog, overrides, and stale ignores retained by that report. Its named
lookups resolve an override before a catalog default; if the serialized catalog
is absent, the index has no default mode for any rule, while an explicit
serialized override still applies. This index describes the restored report's
policy evidence and does not stand in for live `DesignLintPolicyIndexes`.
Duplicate records, stale-ignore overlap, finding dispositions, and reasons
remain checked at the report boundary. Public fields and serialized report
schema are unchanged.

The focused policy, evaluation, reconciliation, and report-architecture
selection passed 68 tests. Targeted Pyright, Ruff, and Ruff formatting passed.
The broader non-native design-lint run completed with unrelated existing
fixture/source-identity and environment failures; it is not reported as a
clean full-suite result. See the architecture backlog entry for exact counts
and limits.

## Aggregate status cannot understate open findings

The evaluator classifies any open finding as at least `REVIEW`, and an open
blocking finding as `FAIL` unless blocked evidence takes precedence. A direct
construction reproduction nevertheless accepted `status="PASS"` with an open
blocking finding. The report now delegates finding/status checks to
`validate_report_finding_status` through a frozen, slotted
`ReportFindingStatusValidationInput`.

The report boundary rejects open findings under `PASS`, open blocking findings
under `REVIEW`, and `FAIL` without an open blocking finding. `BLOCKED` retains
its existing precedence and may contain open findings. This check covers the
finding-derived minimum status; coverage-driven and source-preparation status
resolution remains owned by evaluation and is not recomputed by this validator.
The report schema and serialized fields are unchanged.

## Aggregate report status survives serialization

The report evaluator resolves `BLOCKED > FAIL > REVIEW > PASS` from typed
evaluation groups in `design_lint_report_status_resolution.py`. Schema-v13
reports persist coverage states, mapped runs, findings, and a typed status
basis for blocker causes that cannot be reconstructed from those fields. The
basis links cause codes to display issue indexes; the validator never parses
issue prose. Versions 1–12 have no typed cause basis and retain their legacy
finding-derived minimum-status validation.

### Status-bearing routes

| Route                                                                   | Persisted status evidence                                                                                                                            | Remaining limit                                                                                                           |
| ----------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------- |
| Normal evaluation (`design_lint_evaluation_report.py`)                  | Findings, stale ignores, coverage, mapped runs, and cause codes for peer context, component roles, and aliases                                       | Cause codes retain blocker attribution and issue links, not the full resolution records                                   |
| Coach project mismatch (`design_lint_evaluation_preparation.py`)        | Requested and observed IDs; observed project kind, source hashes, netlist digest, native summary/status, and captured summary/netlist/command hashes | Observed-project hashes stay nested in the mismatch cause; the requested report root keeps its own empty source inventory |
| PCB DRC source binding (`design_lint_evaluation_preparation.py`)        | Typed requested/current identities, candidates, and failures                                                                                         | Native artifact receipt is outside this source comparison                                                                 |
| Control-input and I2C pull-up binding                                   | Serialized heuristic coverage status plus optional cause and issue indexes                                                                           | The coverage classifier is authoritative for status; the cause is a display link                                          |
| Blocked finding disposition (`design_lint_evaluation_report_inputs.py`) | Retained findings, `finding_disposition_blocked` cause, and any peer-context cause                                                                   | The cause identifies the stop category; detailed blocked-disposition inputs are not separately serialized                 |
| Missing source evidence (`design_lint_missing_evidence.py`)             | `netlist_evidence_unavailable` cause, optional role/alias causes, and any coverage/source identity fields captured                                   | Defaulted coverage can lack the project-authored map/source details that could not be inspected                           |
| Project inspection exception (`design_lint_project_inspection.py`)      | `project_inspection_aborted` cause with bounded stage and exception kind, linked to the display issue                                                | The stage names the preflight capture that stopped; early failures have no project-policy or source identity              |

Coverage statuses and mapped-run statuses already serialized on the report remain
the source for those blockers. This includes the control-input and I2C pull-up
heuristic coverage records; their typed cause codes link the issue to its
binding category but are not the sole evidence for `BLOCKED`. Finding
dispositions and stale ignores remain the source for finding-derived `FAIL`
and `REVIEW`. The typed basis preserves other blocker inputs not independently
derivable from persisted report fields. Each cause references issue indexes,
not copied messages, so the report keeps one user-facing explanation and does
not parse display text.

The cause records provide bounded attribution, not full resolution models.
The PCB DRC route now retains the requested project and coach source hashes,
the current board identity and source inventory, each candidate's source
snapshot, and ordered failure codes with candidate/path context. The report
validator checks requested project and source hashes against the report root,
and failure records align with the linked issue indexes. The message-returning
source binder remains a compatibility adapter over the typed assessment.

Project inspection's staged boundary also covers native-evidence and Contract
Coach preflight capture. Failures raised at those points retain the requested
native-summary path and a typed stage/exception cause. Project manifest, policy,
and source identities are intentionally absent when capture failed before
those sources were read. A native-evidence `OSError` still follows its prior
unavailable-evidence path and allows Contract Coach assessment to continue.

The coach-mismatch route retains both project IDs plus the observed coach
project kind, source-hash inventory, netlist digest, native-summary path/status,
and captured summary/netlist/command hashes when that artifact identity is
available. Report validation checks that the requested ID matches the report
and differs from the observed ID. Observed-project hashes remain nested in the
mismatch cause; they are not attributed to the requested report root. Older
schema-v13 mismatch payloads with only the two IDs still deserialize. The
project-inspection abort also carries its stage and bounded exception kind as
typed context. New cause projections require their matching typed context.

### Shared classification and version migration

`design_lint_report_status_policy.py` now owns the dependency-light
`ReportStatusFacts` record (`blocked_evidence`, `open_blocking_finding`, and
`review_evidence`) and the single precedence function. The current evaluator
adapter in `design_lint_report_status_resolution.py` projects its typed
evaluation groups into those facts. The v13 report adapter projects serialized
coverage, mapped runs, findings, stale ignores, and the explicit cause basis
into the same facts. All eight production report constructors now set cause
codes where their typed blocker is known. Cause indexes are validated against
the serialized `issues` tuple; the report validator does not parse display
text. V1–v12 retain their finding-derived minimum check and do not acquire
causes from legacy issue strings. The public issue text, status literals, and
engineering meaning are unchanged.

Both adapters now use `DesignLintStatusEvidence` and
`classify_design_lint_status_evidence` from
`design_lint_report_status_evidence.py`. That owner contains the canonical
`DesignLintResolvedCoverage` record and classifies every serialized coverage
status, mapped-check status, and connector-peer inventory state. The evaluator
and restored-report validator therefore share the same coverage rules; only
their remaining route-specific blocker inputs are projected separately.
`design_lint_evaluation_types.py` re-exports the coverage type by importing it
from this owner, while the former validation-module coverage name remains a
compatibility alias.

## Accepted native netlist artifact identity reaches the aggregate report

Project inspection captures the native summary, netlist, and command hashes.
The evaluation request already retained those hashes, but normal report
assembly previously dropped them after the coach accepted the selected
project. The accepted route now projects them through
`NativeNetlistReportEvidence`, owned by
`design_lint_report_native_evidence_models.py`, and
`ReportSourceIdentityEvidence` into `DesignLintReport.native_netlist_evidence`.
The report root retains the project ID, native summary path/status, and the
three artifact hashes as one typed record.

The route only creates that root record when the coach project matches the
requested project and the captured netlist hash matches the coach netlist
digest. Schema v14 is selected when the record is present; v13 remains the
current contract when it is absent. Report validation requires the native
record on v14 and checks its project, summary path/status, and netlist digest
against the corresponding root fields. Normal evaluation and post-acceptance
blocked reports use the same grouped source identity. A coach-project
mismatch continues to place observed hashes under its mismatch cause, never
under the requested project's report root. Preflight aborts and unavailable
source evidence do not claim an accepted root identity.

The serialized report preserves source artifact identity, not authenticity,
electrical approval, or manufacturing readiness. The command hash identifies
the captured invocation; this report-level binding does not independently
replay it.

## USB-C external-protection scope reaches evaluation as typed data

The project-bound USB-C protection scan previously returned connector-pin
assignments and electrical-contract provenance as an anonymous
`(mapping, path, digest)` tuple. It now returns
`ExistingProtectionContractScope`, which owns immutable pin/net records and an
optional `ElectricalContractSourceIdentity`. The source identity stays with
the scope even when the contract contributes no pin assignments.

`external_protection_coverage_from_project` passes that scope through
`ExternalProtectionEvaluationRequest` to `evaluate_request`. The established
`evaluate(..., handled_by_existing_contract=..., electrical_contract_path=...,
electrical_contract_sha256=...)` call remains as a compatibility adapter and
converts its arguments into the typed scope. The mapping returned by
`mapped_usb_c_protection_pins` also retains its existing adapter shape.
Case-insensitive pin handling and last-assignment behavior remain unchanged;
coverage JSON, status, finding order, and fingerprints are preserved.

The focused external-protection and architecture selection passed 43 tests,
and the MCP parity case passed. Ruff, formatting, and targeted Pyright passed.
The legacy design-lint keyword adapter now also forwards the accepted
electrical-contract source identity into the typed evaluation request. The
post-route Alphus scan completed all eleven plans and runs over 3,033 paths;
profile counts and direct runtime-types diagnostics were unchanged. No module
was split. See the latest Alphus profile record in
`docs/ALPHUS_QUALITY_GATES.md`.

## SA-01 follow-up — name the PCB geometry scan result

`scan_pcb_geometry` coordinates eleven coverage reports that are consumed by
project inspection and by direct geometry regressions. It now returns the
frozen, slotted `PcbGeometryCoverageReports` from
`design_lint_pcb_geometry_scan_result.py`. Project inspection reads each
coverage by theme name; tests use `component_inventory` instead of remembering
that it is the penultimate tuple value. The internal scan service imports its
result type directly, and the compatibility model registry stays unchanged.

The result is an envelope, not a coverage normalizer. The no-map path keeps
empty reports and marks component inventory `NOT_APPLICABLE` for a schematic.
The all-disabled path keeps per-map `DISABLED` states. The successful path
keeps the captured board, netlist, map, and native receipt identities in their
own reports. The fail-closed path keeps `BLOCKED` status and the current
source-bound issue on each active report. No new path turns missing evidence
into coverage.

Synthetic scan adapters, including CLI/MCP parity fixtures, now return this
same named contract. The expanded geometry, source-consistency, inventory,
antenna, clearance, thermal-via, and phase-contract selection passed 88 tests;
it caught and repaired four test stubs that still returned the former tuple
shape.

The focused PCB architecture tests check the scan result and both phase
service contracts: field names, module owners, immutable records, and function
annotations. The result types stay internal to their phase owners and are not
re-exported through the compatibility model registry.

`measurement_coverage_reports` and `layout_coverage_reports` no longer use a
string-keyed mode map or positional tuple. The scan resolves policy modes once
through `DesignLintPolicyIndexes` and passes `PcbMeasurementCoverageModes` or
`PcbLayoutCoverageModes`. The phase helpers return named
`PcbMeasurementCoverageReports` and `PcbLayoutCoverageReports`. Each coverage
report remains the owner of its map digest, board/netlist identity, native
receipts, and `DISABLED`, `BLOCKED`, or complete status; the envelopes do not
duplicate source evidence.

## Resolve design-lint rule modes as one evaluation input

Evaluation preparation derives catalog defaults and project overrides from
their existing owners: `DesignLintRuleCatalog` and
`DesignLintPolicyIndexes`. `DesignLintRuleModeIndex` keeps both owners
together, exposes one `mode_for` lookup, and retains the immutable project
override index for downstream report provenance. Candidate and coverage
services receive that named index instead of parallel default-mode and
override dictionaries. Schematic capture and report validation also derive a
`SchematicGeometryRuleModeSelection` from that index. It keeps catalog-resolved
modes beside the explicit-opt-in decision, so omitted rules retain catalog
defaults while scanning still requires a project override. The established
`SchematicGeometryCoverage.rule_modes` mapping remains the serialized report
shape.

`DesignLintEvaluationPreparation` checks that its mode index belongs to the
same catalog and policy snapshot as the request. If the request supplied
`policy_indexes`, the prepared index must retain that same index object. This
guards the handoff against mixing equal-looking but separately captured
request maps. The focused architecture regression covers the typed service
signatures, immutable lookup data, and request-index identity.

Restored-report validation remains a separate route. It accepts an optional
serialized catalog plus report override records, so it cannot always use the
live catalog-and-project-policy index. Its local lookup still checks an
override first and consults a catalog default only when the report contains a
catalog. The same validator builds short-lived typed-key maps for duplicate
override and stale-ignore checks; those maps do not cross the service boundary.
Keep that behavior explicit when revisiting this route.

## Missing native netlist routes all configured component maps

The early blocked report used to construct blocked RC-filter and
return-distribution coverage directly, while other configured component maps
could remain `NOT_REQUESTED`. It now asks `resolve_component_map_coverage` to
resolve one typed `ComponentMapCoverage` bundle with no observed netlist
contract or current netlist digest. Every configured map therefore returns
`BLOCKED` with its authored-map digest and an unavailable-evidence issue;
unconfigured maps remain `NOT_REQUESTED`. Supplied stale coverage keeps the
identity of the map it inspected while the resolver blocks it.

The same resolver owns this early route and normal evaluation. It does not scan
against an empty synthetic netlist or introduce a second component-map
normalizer. The existing report fields and schema version are unchanged.

## Thermal-via span counts share one typed assessment

The authored `PcbThermalViaLayerRequirement` and the exact
`PcbThermalViaCoverageEntry.measurements` now meet in
`assess_pcb_thermal_via_layer_span`, owned by `pcb_thermal_via_checks.py`. It
returns a frozen `PcbThermalViaLayerSpanAssessment` keyed by the requirement ID
and pad and carries the span's qualifying-via, center-inside, full-containment,
and edge-margin counts plus explicit flags for unmeasured geometry.

`pcb_thermal_vias.py` uses those counts to decide coverage issues;
`PcbThermalViaCoverageEntry` uses them to validate `COMPLETE` entries; and
`design_lint_pcb_thermal_via_report.py` uses them to display the same evidence.
Layer matching, connectivity, radius, multiplicity, and authored via-size
criteria therefore have one calculation owner. The PCB report composer
delegates this section rather than recomputing via predicates. The assessment
is a transient projection of the source-bound entry and project-authored span;
it is not serialized, and report schema, finding identity, text, and CLI/MCP
payloads remain unchanged. Via coverage continues to describe geometry and
connectivity only; it does not establish thermal adequacy.

The focused thermal-via behavior, architecture, and CLI/MCP parity selection
passed 41 tests. Ruff check and formatting passed, and targeted strict Pyright
reported zero diagnostics for the changed production modules. The clean
revision-bound mapped run is recorded in the architecture execution plan before
the source/test profile is considered for any rollout change.

## PCB coverage text report composition

`text_report` remains the public text surface and delegates PCB output through
`design_lint_pcb_report.pcb_coverage_report_lines`. That function is a section
coordinator: it passes the existing typed coverage records to
`design_lint_pcb_measurement_report`, `design_lint_pcb_layout_report`, and
`design_lint_pcb_component_inventory_report`. DRC receives its differential-
pair and signal-path records directly, and thermal-via coverage continues to
use its feature-owned renderer.

Each renderer receives only its named coverage record. They do not accept the
aggregate `DesignLintReport`, read policy maps, reconstruct source identities,
or decide finding status. The coordinator preserves the existing order of
measurement, DRC, layout, thermal-via, and inventory sections. JSON reports
and CLI/MCP result contracts are unchanged.

## Prepared candidate bundle source admission

`DesignLintEvaluationPreparation` admits candidate inputs only when they use
the same observed native netlist, netlist digest, and electrical-contract
source identity as the evaluation request. Its power candidate role map must
also equal the request's source-validated policy map. This prevents a prepared
evaluation from pairing a current `ComponentRoleResolution` with candidates
prepared from a detached netlist, contract, or role map. The checks run before
candidate translation and report assembly; stale bundles raise a clear input
error. The focused regression covers each detached identity. No public report
or CLI/MCP shape changed.

## Prepared peer projection parity

Before candidate translation, `DesignLintEvaluationPreparation` derives the
expected `PeerCandidateInputs` from the admitted request contexts, current
netlist digest, and peer-evidence scans. It checks the prepared bundle's peer
projection against that expected value. Component peer scans must agree with
the peer evidence; reviewed connector scope must match; and bus peer scans and
rosters must match the admitted peer records. Reusing the current netlist
digest does not make a substituted peer roster current.

The regression replaces the prepared serial-peer roster with a pending roster
while retaining the same digest and verifies that preparation rejects the
detached projection. Report fields, finding identity, and CLI/MCP shapes are
unchanged.

## Prepared PCB candidate projection parity

PCB candidate translation has a theme-owned preparation service that normalizes
input and mapped coverage, binds component inventory, and builds the typed
measurement and requirement groups. The outer prepared evaluation now checks
that its PCB candidate group still equals those normalized states and the
resolved coverage retained for the report. It also checks the request's
thermal-via map, project-kind scope, and direct DRU/native DRC candidate tuples.
The independent DRC source-binding check still runs before PCB preparation;
this parity check prevents a prepared group from being substituted afterward
while keeping the same netlist digest.

Regressions replace the PCB project-scope flag, add a direct DRC candidate that
was not admitted by the request, and detach a normalized coverage record. Each
replacement is rejected before candidate translation. The architecture suite
now follows the actual owners: shared input assembly, PCB preparation, then the
prepared scanner handoff. No finding or report surface changed.

## Prepared authored-policy projection parity

Policy-owned candidate maps remain bound to the admitted request after
preparation: the power group checks all power maps, the bus group checks I2C
address and PCB differential-pair maps, the connector group checks its
stateful-contact map, and the USB group checks its authored path map. Component
and connector power-output review flags are checked against the resolved rule
modes. Each check is implemented by the theme input group that owns the value;
`DesignLintEvaluationPreparation` only coordinates those checks. Regressions
replace authored maps and mode switches while preserving the rest of the
prepared evaluation, and confirm rejection before candidate scanning.

## Prepared resolved coverage projection parity

The control, mapped, I2C, connector, and STM32 candidate inputs must retain the
normalized report records admitted into `DesignLintResolvedCoverage`. Each
capability owner checks its own projection; the candidate-input group
coordinates those checks, and `DesignLintEvaluationPreparation` invokes the
group once before scanning. Connector coverage keeps the same admitted object;
return-distribution, control, mapped, I2C, and STM32 reports must have the same
values as the normalized coverage. Source digests alone are not enough because
two different reports can refer to the same netlist. The report schema and
CLI/MCP surfaces are unchanged.

## Prepared schematic geometry and no-connect markers

The request's `schematic_geometry` scan now remains the candidate scan input.
`DesignLintCandidateInputs.require_resolved_coverage` compares that value with
the request and reuses `source_bound_schematic_no_connect_markers` to derive
the only admitted connector marker projection from the same scan and
`coverage.geometry`. A detached scan or marker tuple is rejected before
candidate translation. The extraction logic remains in the canonical
connector-evidence service; no second parser or marker normalizer was added.

The restored-report boundary also reconciles `SchematicGeometryCoverage`'s
aggregate `finding_count` with the number of serialized findings whose IDs are
in the closed schematic-geometry rule set. This check applies to
`COMPLETE`, `PARTIAL`, and `UNSUPPORTED` scans, where coverage counts the
observations translated into candidates. It skips `DISABLED` coverage because
that state intentionally reports zero localized candidates while the report
can still retain visible `RULE_OFF` findings. Source-tree and netlist identity
checks remain in the same schematic report-evidence owner. The regression
rejects either a changed count or a removed geometry finding without changing
the report schema.

## Prepared peer evidence source parity

`scan_peer_design_lint_evidence` owns construction of digital, USB, serial,
I2C, SPI, CAN, RS485, and component-peer scans for one admitted netlist. Its
`PeerDesignLintEvidence` records that netlist digest. During preparation,
`require_current_source` reconstructs the bundle from the coach's observed
netlist, current connector coverage and peer contexts, the admitted USB map,
and active rule modes. It checks each coverage projection and then compares
every scan and scope value. This catches a detached scan or report even when
the replacement retains the original digest. Preparation runs this check
before translating peer candidate inputs. Finding-level evidence continuity
is now checked at report assembly: the finding's rule, subject, and retained
evidence must still produce its exact ignore fingerprint.

## Finding evidence and ignore identity parity

`design_lint_finding_identity.py` owns the canonical SHA-256 identity over a
candidate or finding's rule ID, subject, and canonicalized evidence. Candidate
creation and disposition use this owner. The historical
`design_lint_candidate_aggregation.fingerprint` import remains as a thin
compatibility wrapper for existing callers.

At restored report validation, `design_lint_report_policy_validation.py`
recomputes that identity from every finding and rejects a mismatch before it
reconciles ignores and rule dispositions. A regression changes peer-style pin
evidence while retaining its old fingerprint and confirms the report is
rejected. This closes the route from admitted peer scans through emitted
finding evidence and exact-ignore identity without changing the hash format,
serialized report schema, or CLI/MCP surfaces.

## Peer coverage remains bound through report assembly

Prepared peer evidence was source-checked before candidate scanning, but the
report-input builder then accepted the candidate-stage coverage summaries by
value. A caller could therefore substitute a locally valid digital-peer
summary, keep the same netlist digest and candidate count, and have it enter a
report. `require_prepared_peer_coverage` now rebuilds peer coverage from the
admitted scans, active rule modes, and typed peer candidate identities before
normal or blocked report assembly. This covers digital voltage, connector and
component peer pins, USB, serial, I2C, SPI, CAN, and RS-485. A focused
regression substitutes a status-consistent digital summary with the original
digest and verifies report assembly rejects it.

`DesignLintEvaluationCandidates` retains the typed peer-candidate subset from
the scanner and checks that it is the exact subset represented in `items`.
Coverage assembly uses that record directly, so peer identity is explicit at
the handoff and does not depend on a runtime subclass probe.

This check runs while the prepared scans are available. Restored-report
validation still checks each serialized coverage model's internal evidence,
netlist identity, and finding counts; it cannot recreate native scans that the
report schema does not retain. No report field, serialized schema, rule mode,
or CLI/MCP surface changed.

## Serialized report consumers and presentation

Both CLI and MCP call the same typed inspection workflow and receive a
DesignLintReport containing findings and theme-owned coverage models. CLI JSON
serializes that model directly; MCP returns it as structured content. The
parity harness validates both payloads as DesignLintReport and compares their
complete semantic JSON, normalizing only per-run PCB geometry output paths.
The normalizer does not remove finding, policy, or coverage values.

CLI text is a human-readable rendering of the same model, not a replacement
for the JSON contract. It presents coverage status and scope, then renders each
finding's disposition, rule ID, mode, subject, fingerprint, message, evidence,
and reason. The route review found that mode had been omitted from each text
finding line; the renderer now prints it beside the disposition. The existing
CLI/MCP parity regression exercises this display using the same typed report.
The tool-surface catalog records the JSON and MCP typed contract and the CLI
text mode display; quality-gates.toml maps the regression to the renderer.

## Saved-report input and reconciliation

The CLI baseline path is relative to the selected project root and passes
through `repo_path`, which rejects linked paths and escapes. CLI and MCP then
use one typed baseline parser with a shared 10 MiB byte limit. The CLI reads at
most one byte beyond that limit, and both adapters reject an oversized report
before starting current native inspection. The reconciliation adapter and
shared parser are now explicitly mapped to their regression tests.

Restoration re-runs the `DesignLintReport` model validators over retained
source hashes, finding fingerprints, policy, status, and typed coverage
records. It can check the serialized evidence's internal bindings, but it
cannot recreate native peer scans that were not included in the report. The
reconciliation result retains report hashes, source identities, findings,
policy context, typed connectivity changes, and schema-v4 `evidence_changes`.
Each evidence change names a literal report field and provides baseline/current
SHA-256 values for that field. The PCB component-inventory digest applies the
same per-run receipt-path normalization as the comparison. The report-wide
hashes still bind each complete serialized input.

The field digests identify changed records without duplicating potentially
large coverage payloads. Consumers that need the current values can opt into
the reconciliation readback, which returns the exact typed report from the
same inspection and validates the current report hash, source and policy
identities, and changed-field digests. The CLI uses
`--include-current-report --format json`; MCP exposes
`reconcile_design_lint_with_current_report`. The compact response remains the
default. No generic digest-index service is needed unless another report
consumer establishes a separate domain use.

## Digital peer-voltage candidate source rows

`digital_peer_voltage_models.py` owns immutable source records for each
SPI/serial voltage-domain review candidate. Each record retains the exact
endpoint pins and functions, observed voltage-label clues, net names, and
authored map identity used to form the candidate. The candidate projector
builds current and report-restored candidates from this same typed record.

`design_lint_report_digital_peer_voltage_validation.py` reconstructs the
complete candidate set from persisted coverage and compares each finding's
rule, fingerprint, subject, message, and evidence. Schema 17 requires these
source rows and validates their netlist identity; schema 16 remains readable
through its prior count-only compatibility check. This closes report-level
candidate substitution while keeping policy mode and disposition in their
existing policy owner. The route is review evidence and does not claim
electrical approval.

## Named footprint-alias divergence report rows

The named signal, power-input, power-output, passive, and passive-supply
footprint-alias rules retain one `ConnectorFootprintNamedDivergenceCandidateSource`
per finding. Each source row keeps the native peer identities, full shared pin
inventory, pin function and electrical type, one exact assignment per peer,
distinct symbols, common anchors, and any source-reviewed peer-assignment
basis. The explicit rule ID distinguishes named passive contacts from passive
supply contacts even though the coverage report combines their finding count.

`connector_footprint_named_divergence_report_models.py` owns the typed peer and
candidate source records. `connector_footprint_named_divergence_report_candidates.py`
captures those rows from a validated scan candidate and rebuilds the candidate
from persisted rows. `design_lint_connector_footprint_named_divergence_evidence.py`
provides the shared subject and rule-specific message used by both live
candidates and report restoration. The report validator reconciles the rebuilt
rule, fingerprint, subject, message, and complete evidence. Schema 29 requires
these source rows; schema 28 remains readable through its count-compatible
path.

This route preserves the facts behind the review after serialization. It does
not change any predicate, default mode, policy disposition, or electrical
meaning; matching footprint metadata does not establish that peer nets should
be joined.

## Serial peer-reference candidate source rows

`serial_peer_reference_models.py` retains each reportable serial review's
endpoint references, named reference nets and pin assignments, native TX/RX
links, and exact channel-label links. The report's existing map state, map
path, map digest, netlist digest, and link inventory remain the shared source
context. `design_lint_serial_peer_candidates.py` reconstructs the candidate
through the same projector used during a live scan.

`design_lint_report_serial_peer_reference_validation.py` checks the complete
finding projection: rule, fingerprint, subject, message, and evidence.
`DesignLintReport` schema 18 requires retained serial candidate rows when that
coverage is present. Schema 17 remains readable with its previous count-only
serial peer-reference check. The candidate asks for a review of interface
reference intent; it does not claim copper continuity, off-board wiring, or
electrical approval.

## CAN peer-reference candidate source rows

`can_peer_reference_models.py` retains each reportable shared CANH/CANL bus
with its fitted endpoint references, native CANH/CANL pin assignments, explicit
reference-pin functions and electrical types, reference-net assignments, and
incomplete endpoint state. These rows are emitted only for candidates that
survive duplicate coverage by component-peer review. The typed source rows
must agree with the corresponding CAN coverage entry, including its line pair,
participants, reference nets, and complete or partial split disposition.

`design_lint_can_candidates.py` reconstructs a report candidate from those
same retained rows and uses the live scan's stable projection. The focused CAN
report validator compares each finding's rule, fingerprint, subject, message,
and complete evidence map. Schema 19 requires candidate sources when CAN
coverage is present; schema 18 remains readable with its previous count-only
CAN route. Rule mode and disposition remain policy-owned, and this review does
not establish an approved grounding policy or physical continuity.

## RS-485 peer-reference candidate source rows

`rs485_peer_reference_models.py` retains each candidate's exact bus and line
nets, endpoint identifiers and references, endpoint pin/net assignments,
authored expected nets, resolved reference pins and nets, incomplete-reference
issues, and split disposition. `rs485_peer_reference_coverage.py` records
whether a split pair was already covered by component-peer review, so a
suppressed duplicate does not reappear as a candidate when the report is
restored. The typed suppression count balances the source candidates against
the report's split-pair inventory.

`design_lint_rs485_candidates.py` rebuilds candidates from those retained rows
through the live projector. The focused report validator compares each
finding's rule, fingerprint, subject, message, and complete evidence map.
Schema 20 requires RS-485 source rows when RS-485 coverage is present; schema
19 remains readable with its previous count-only RS-485 route. Policy still
owns the review disposition, and this source-bound review does not establish
electrical approval or physical continuity.

## I2C and SPI peer-reference candidate source rows

`i2c_peer_reference_models.py` and `spi_peer_reference_models.py` retain the
source assignments for reportable split-reference candidates. I2C rows keep
the shared SDA/SCL nets, endpoint references, exact SDA/SCL pins and
assignments, resolved reference pins with function and electrical type,
incomplete endpoint state, and the candidate disposition. SPI rows retain the
shared clock net, exact clock pin and electrical type, reference-pin
assignments, incomplete endpoint state, and disposition. Component-peer
covered splits stay in coverage but do not become duplicate candidates.

The I2C and SPI coverage services retain these rows only for candidates that
survive that suppression. The report candidate builders reconstruct native
scan inputs and use the same candidate projection as live scans. Each protocol
validator compares the complete finding identity and evidence against those
reconstructed candidates, and verifies that source rows match their coverage
entry. Report schema 21 requires both sets of candidate rows; schema 20 remains
readable with the previous count-only I2C/SPI route. These records support
review and do not establish electrical approval or physical continuity.

## USB peer-reference candidate source rows

`usb_peer_reference_candidate_models.py` retains a candidate path key, the
authored USB reference-policy state, and exact observations for non-endpoint
components with pins on both endpoint reference nets. The existing USB path
coverage row continues to own connector-to-PHY endpoint pins, data nets,
series or inline components, shunts, and signal-family topology. The candidate
source key binds the supplemental observations to that path without copying
the whole path a second time.

`usb_peer_reference_coverage.py` builds these rows from the same scan and
authored map that produced the live candidates. The report projector restores
the typed path and supplemental source, then uses the shared finding renderer
to compare each complete finding projection: rule, fingerprint, subject,
message, and evidence. A changed path, map state, policy state, observation, or
finding field cannot pass by preserving only the candidate count.

Schema 22 requires USB candidate sources whenever USB peer-reference
coverage is present. Schema 21 remains readable with its prior count-based
compatibility check. The prompt remains a review of reference intent and does
not establish electrical approval, PCB continuity, or off-board wiring.

## Connector generic all-open peer-pin candidate source rows

`connector_peer_pin_report_source_models.py` retains one typed source row per
`connector.generic_peer_pin_all_open` candidate. Each open-contact row keeps
its native pin assignment, function and electrical type, component symbol,
PART_ID, value, footprint, complete pin inventory, observed pin numbers, DNP
state, and reviewed connector role. The candidate row keeps the peer identity
basis, identity and pin number, all open contacts, exact shared-net anchors,
and any source-matched peer-assignment group and basis. The enclosing
`ConnectorPeerPinHeuristicCoverage` binds those rows to the native netlist
digest and finding count.

`connector_peer_pin_report_candidates.py` projects report-retained rows through
the same evidence projector and renderer as a live scan. The dedicated report
validator compares the complete candidate projection: rule, fingerprint,
subject, message, and evidence. Schema 23 requires source rows when this
coverage is present; schema 22 remains readable with the previous count-only
check. The rule remains default-off and its policy disposition stays with the
design-lint policy owner. These rows preserve the review prompt's source and
identity; they do not establish a required connection, electrical approval,
PCB continuity, or off-board wiring.

## Connector peer-pin assignment outlier source rows

`connector_peer_pin_report_source_models.py` retains typed assignment rows for
each `connector.peer_pin_assignment_outlier` finding, including the pin
number, minority/open contacts, exact-symbol or PART_ID peer identity, common
anchor pin numbers, and any source-reviewed peer-assignment scope.
`connector_peer_pin_report_candidates.py` projects those rows through the same
evidence projector and shared subject/message functions as the live scan.

`ConnectorPeerPinHeuristicCoverage` binds the rows to the native netlist digest
and outlier count. The report validator rebuilds each candidate and checks its
fingerprint, rule, subject, message, and complete evidence. Schema 24 requires
these outlier rows and continues to require generic all-open rows; schema 23
retains its count-based outlier compatibility while preserving its earlier
all-open source-row contract. The rule remains a review prompt: retained
assignment differences do not establish that peer nets should match or that
an open/outlier contact is electrically incorrect.

## Connector numeric peer-open candidate source rows

`ConnectorNumericPeerOpenCandidateSource` retains one source-bound record for
each `connector.generic_peer_pin_open_outlier` candidate. Its assignment rows
preserve the exact connector pin, assigned net or open state, native numeric
function and electrical type, and peer component identity. The candidate row
keeps the peer identity basis, shared anchor pins/nets, any reviewed
peer-assignment group, and authored comparison basis. Captured schematic
no-connect markers retain their KiCad source path and SHA-256, sheet instance,
marker identity, pin, and coordinates.

`connector_numeric_peer_open_report_projection.py` owns the stable evidence
projection, subject, and message shared by live candidates and report
restoration. Coverage binds the retained rows to the report's native netlist
hash and source counts. The report validator rebuilds candidates and checks
their complete finding identity and evidence; preserving only a count cannot
hide a changed source row or projection. Schema 25 requires these rows, while
schema 24 remains readable through the previous count-only compatibility
path.

The rule's policy disposition remains `REVIEW`. The comparison asks a reviewer
to consult an approved pinout; numeric functions and shared-net anchors do not
identify the contact's electrical role or establish that it must connect.
No-connect evidence records the authored marker only and does not make the
review disposition.

## Generic component-peer assignment outlier rows

The generic component-peer assignment route retains one typed report row per
candidate. Each row carries the exact peer identity basis, component symbols
and metadata, matching pin number and function, every assigned pin/net,
strict-majority net, outlier pins, and source pins/nets for shared anchors.
For PART_ID groups, the finding projection also carries peer references,
values, and footprints because those native fields are required to compare
symbols under one part identity.

`component_peer_pin_report_candidates.py` converts between scan records and
serialized source rows. Live scans and report validation call the same
candidate evidence and wording owner. The report validator checks the complete
candidate/finding projection and report netlist digest. Schema 26 requires
source rows; schema 25 remains readable through its count-only path. The rule
remains default-off review context and does not infer shared-net intent from
the majority or anchor.

## Repeated connector-function report source rows

`connector.repeated_pin_function` now retains one
`ConnectorRepeatedPinCandidateSource` per finding. The row preserves the
original repeated-function group and its pin assignments, the native symbol
function observed for each grouped pin, and the source-reviewed subset of pins
whose mapped connector role is `return`. This keeps the exact context that
distinguished a reviewed return from a generic repeated function available
after report serialization.

`connector_peer_candidate_evidence.py` owns the source capture and stable
evidence projection. `connector_peer_pin_report_candidates.py` converts
between live candidates and report rows, and both live scans and report
restoration use the same evidence and message owners. The connector report
validator checks that the reconstructed finding set matches the persisted
rule, fingerprint, subject, message, and complete evidence. Schema 27 requires
these rows; schema 26 remains readable through the previous count-only
compatibility path for this route.

This change makes the review context and report route explicit. It does not
change candidate detection, connector-role policy, rule disposition, or the
CLI/MCP operation. A repeated pin function or reviewed return classification
does not prove that pins must connect, establish electrical approval, or
replace the project's authored electrical requirements.

## Connector passive-return assignment divergence report rows

`connector.footprint_passive_return_assignment_divergence` now retains one
`ConnectorFootprintPassiveReturnCandidateSource` per finding. Its peer rows
preserve connector symbols and native identity fields, pin inventory, passive
return role, and assigned nets; the finding row also keeps common anchor pins
and the reviewed peer-assignment basis when present. This preserves the source
facts that make a split passive return reviewable after report serialization.

`connector_peer_pin_candidate_results.py` captures these rows from the
connector scan, and `connector_peer_pin_report_candidates.py` owns conversion
between source rows and candidates. Live scans and report restoration use the
same candidate and evidence projection. The connector peer-pin report
validator checks the reconstructed finding against its persisted rule,
subject, message, and full evidence. Schema 28 requires the source rows; schema
27 remains readable through the prior count-compatible path.

The route retains context for human review. It does not change the rule's
default-off review disposition or infer that separated return nets are a
design defect. A shared connector footprint and passive pin role do not
establish that the project intends the returns to connect or constitute
electrical approval.

## Named connector footprint all-open report route

The four named footprint-alias all-open rules now retain one typed source row
per finding: named power input, named power output, signal, and passive supply.
Each row carries the exact peer pin identities, native symbols, part identity,
value and footprint, pin functions and electrical types, full native pin
inventory, observed pins, fitted/DNP state, and the empty assignments that
triggered the review. Shared anchors retain each peer's exact anchor pin and
the common native net; scoped comparisons keep their reviewed group and basis.

`connector_footprint_all_open_report_candidates.py` captures source rows and
owns the subject, rule-specific prompt, and evidence projection used by live
candidate creation and report restoration. The report validator reconstructs
each candidate and checks the complete finding projection. Schema 30 requires
these rows; schema 29 retains the count-compatible read path for this route.
The four rule evaluators still own their predicates and rule IDs.

The route preserves the existing review behavior. Similar connector symbols,
a shared anchor, and an unassigned contact do not establish that the contact
must connect or that the circuit is approved.

## Generic connector peer-assignment divergence report route

`connector.peer_pin_assignment_divergence` now retains one typed source row per
finding. The row contains the complete assigned peer pins, which native
functions are absent or generic, comparison-scope evidence, and the identity
basis. PART_ID comparisons also retain their peer symbols and any exact
common-anchor pin numbers used for numeric-only functions.

`connector_peer_pin_divergence_report_candidates.py` converts between scan
evidence and report rows. `connector_peer_candidate_evidence.py` owns the
subject, prompt, and evidence projection used by both live candidate creation
and report restoration. Connector coverage carries those rows into
`design_lint_report_connector_peer_pin_validation.py`, which reconstructs each
candidate and checks the complete finding projection, as well as matching the
PART_ID source-row count to its coverage count. The source/test map and
connector/evidence marker registries include the route.

Schema 31 requires these rows. Schema 30 remains readable through the previous
count-compatible path. The rule remains a review prompt: different assigned
nets, a shared PART_ID, or a numeric-only contact do not establish that peers
must connect or constitute electrical approval. No predicate, default
disposition, or CLI/MCP surface changed.

## Generic component power-input divergence report route

`component.peer_power_input_assignment_divergence` now retains one typed
`GenericPowerInputDivergenceSource` per finding. Each row binds the exact peer
symbol identity and references to the assigned generic power-input pins,
their native nets, and each observed pin function. The function can be absent
in an admitted native contract; the established finding projection still
renders that value as an empty string.

`component_peer_pin_candidate_types.py` captures the typed scan source,
`component_peer_pin_coverage.py` routes it only to the matching rule's
coverage row, and `component_peer_pin_report_candidates.py` restores it through
the same renderer used for live candidates. Report validation compares the
reconstructed rule, subject, message, and complete evidence map with the
serialized finding. Schema 32 requires the source rows; schema 31 remains
readable through count-only compatibility.

This preserves the evidence needed to review whether different supply
domains are intentional after report serialization. It does not assert that
the rails must connect, change the rule's disposition, or establish electrical
approval.

## Same-voltage component power-input split report rows

`component.same_voltage_power_inputs_split` now retains the native pin
functions that distinguish separate power-input domains. The scan record
`SplitPowerInputDomains` carries pin-to-net assignments, exact native
functions, and canonical `function_keys`; the shared candidate projector
includes those function facts in the finding evidence when available. A
changed native function therefore changes the candidate fingerprint instead
of leaving identical pin/net evidence behind.

`SameVoltagePowerInputSplitSource` retains one report row per finding. Its
assignments bind the native pin, exact function text, canonical function key,
and assigned net, alongside the component reference and symbol, nominal voltage,
and captured native-netlist digest. The source-row adapter restores candidates
through the same power candidate projector as live evaluation. The report
validator reconstructs the complete finding projection, including its
evidence, and requires the source rows for current-schema reports.

Schema 33 requires these rows; schema 32 remains readable with its existing
generic peer power-input rows and compatibility rules. This is review context
for distinct supply inputs assigned to different nets with the same recognized
voltage. Intentional filtering, ferrite-bead isolation, and split supply
domains remain valid. Detection does not determine that the nets should join,
change the rule policy, or establish electrical approval.

## Schematic geometry source rows

The schema-34 `schematic_geometry_source` field retains the scan identity,
native netlist digest, hierarchical source bindings, and typed source facts for
each of the eleven schematic geometry candidate families. The source model is
owned by `schematic_geometry_report_source_models.py`; capture and restore live
in `schematic_geometry_report_source_projection.py`. Each restored scan is
projected through `schematic_geometry_candidates`, so report validation checks
the exact rule, subject, message, evidence map, and fingerprint against the
existing candidate owners.

This route retains scan observations even when a rule is off and its finding is
visible with `RULE_OFF`. The coverage `finding_count` remains the count of
localized candidates for active rules, so it is still distinct from the number
of visible rule-off findings. Schema 33 reports remain readable without the
new source field. Reconciliation includes `schematic_geometry_source` as
decision-bearing report evidence.

## I2C pull-up candidate source rows

The schema-35 `i2c_pullup_candidate_scan` field retains typed source rows for
the four heuristic/evidence families that can produce I2C pull-up findings:
missing pull-ups, low equivalent resistance, multiple pull-up rail families,
and uncovered endpoint input limits. The discriminated source models live in
`i2c_pullup_report_source_models.py`; capture and restore use
`design_lint_i2c_pullup_report_source_projection.py`. The canonical candidate
renderer remains owned by `design_lint_i2c_pullup_candidate_evidence.py` and is
shared with live evaluation.

Each scan retains the native netlist digest plus the electrical contract's
source path and digest. `design_lint_report_i2c_pullup_validation.py` verifies
those identities and reprojects complete reports through the live candidate
renderer, comparing rule, subject, message, evidence, and fingerprint. Schema
35 requires scan rows when a complete report has I2C pull-up findings or
coverage; schema 34 reports remain readable. Normal and blocked report
assembly retain the scan, and reconciliation includes
`i2c_pullup_candidate_scan` as decision-bearing evidence.

This route preserves the existing review prompts. It does not alter the four
rule predicates, electrical limits, policy dispositions, or approval meaning.

## Control-input candidate source rows

The schema-36 `control_candidate_source_scan` retains the three typed source
families that produce the four control-input and open-output bias findings:
unconnected recognized controls, connected controls without a visible rail
resistor path, and native open-output/input pairs without a visible bias
resistor. The compact rows preserve the exact pin, net, function, electrical
type, bias direction, output/input peers, and visible resistor references used
by the prompt. The scan binds these candidates to the native-netlist digest and
the electrical contract path and digest. It does not embed the complete
`NetlistContract` in every finding row.

Live evaluation and restored reports use
`control_candidate_from_source_evidence` in
`design_lint_control_candidate_evidence.py`. Capture and restore are owned by
`control_candidate_report_source_projection.py`; strict discriminated rows are
owned by `control_candidate_report_source_models.py`. The focused report
validator checks scan identity and reprojects the full rule, subject, message,
evidence, and fingerprint through the same renderer used during live scanning.
Report reconciliation includes `control_candidate_source_scan` as evidence.

Coverage suppression remains owned by the live control scanner. It suppresses
a covered net only when the coverage contract path and digest match the
currently inspected electrical contract. The saved report validates the
post-suppression candidates it retained; it does not try to infer freshness
from a `COVERED` status alone. This preserves the stale-source behavior while
still binding the saved scan to the coverage identity. Schema 35 reports remain
readable; schema 36 requires these rows when a complete report contains control
findings or control-input coverage.

The route preserves the existing review prompts, rule predicates, dispositions,
and approval meaning. The selected route, report-model, and architecture tests
pass; Ruff formatting/checks pass and scoped project Pyright reports zero
diagnostics. Full consumer CI and native KiCad were not run.

## Mapped power-path mismatch source rows

Schema 37 adds `power_path_candidate_source_scan` for configured mapped
power-path checks. The typed scan retains each mismatch's authored path ID,
basis, endpoint pins and nets, path elements, and issue observations. It binds
those rows to the exact map digest, native-netlist digest, and authored
requirement count. Source candidates are restored through the same
`power_path_candidate_from_source_evidence` projector used during live
evaluation, and `design_lint_report_power_path_validation.py` checks both run
identities, counts, and the complete finding projection.

The owners are `power_path_report_source_models.py` for the source contract,
`design_lint_power_path_report_sources.py` for capture and restore,
`design_lint_power_path_candidates.py` for candidate projection, and
`design_lint_report_power_path_validation.py` for validation. The report
reconciliation model includes the source scan, so source drift is
decision-bearing report evidence.

Configured scans retain an empty source scan when there are no mismatches;
`NOT_CONFIGURED` retains no scan. A configured but blocked, unbound run retains
its authored scope and an empty candidate list with no netlist digest. Existing
`RULE_OFF`, blocked, and finding disposition semantics remain in force. Schema
36 reports remain readable. The route does not change the mapped rule,
electrical conclusion, or approval meaning, and it does not move modules to
satisfy a size advisory.

The focused route and architecture selection passed 54 tests. Ruff check and
format passed, and project-configured strict Pyright passed with zero
diagnostics using the project interpreter. Full consumer CI and exact native
KiCad were not run.

**Next:** inventory remaining report families where a serialized aggregate
cannot reconstruct a reviewer decision. Rank by facts lost, source identity
available, policy owner, and actual CLI/MCP consumer; select the next route
before considering structural movement.

## Connector return-distribution finding replay

Connector return-distribution reports already retain the authored entry,
role-specific pin assignments, map digest, netlist digest, interface-catalog
digest, and the exact evidence projector input. The report validator previously
checked the projected evidence fields by profile ID, but left the finding's
subject, message, and fingerprint outside that source replay.

`design_lint_report_return_distribution_validation.py` now rebuilds the
expected candidates through `return_distribution_candidates`, the same owner
used by live evaluation, then calls `validate_report_candidate_projection`.
Saved reports must match the full rule, subject, message, evidence, and
fingerprint projection. Unique profile IDs remain required. The finding's
policy mode and disposition continue through the report policy owner.

The report wire shape and schema version remain unchanged. Tests cover altered
evidence, subject, message, fingerprint, omitted findings, and blocked
coverage. The route and architecture selection passed 69 tests; Ruff passed;
project-configured strict Pyright passed with zero diagnostics. No module was
moved or split to address an architectural boundary.

**Next:** continue ranking report families by decision facts that cannot be
replayed, source identity, policy owner, and actual consumers.

## Component-peer unconnected-pin finding replay

Schema 38 retains a typed `ComponentPeerUnconnectedPinSource` for each finding
from the four comparable-peer unconnected-pin rules: power output, signal
output, signal input, and bidirectional. The source row records the identity
basis and group, exact component metadata, target pin and native function,
electrical type, each peer's zero-or-one net assignment, shared-anchor
observations, and scanner majority/outlier facts. The enclosing coverage row
binds the observations to the report's exact netlist digest.

Live scanning and report restoration now share
`unconnected_peer_pin_candidate_from_evidence` in
`component_peer_pin_report_candidates.py`. A restored report replays each row
through that owner and compares the complete rule, subject, message, evidence,
and fingerprint. Suppressed candidate counts remain owned by component-peer
coverage; report policy continues to own `mode` and `disposition`, including
`RULE_OFF` findings.

Complete schema-38 reports require typed rows for these four coverage entries,
including an empty tuple when a scan produced no findings. Incomplete blocked
reports do not invent scan rows. Schema 37 and earlier retain their existing
count-validation compatibility path. This route does not change pin
classification, peer eligibility, suppression policy, or approval meaning.

Synthetic regressions cover all four rule types, exact-symbol and PART_ID peer
identity, changed source rows and findings, empty scans, legacy schema 37, and
policy-off disposition. No native KiCad invocation is part of this report
replay.

## STM32/CubeMX report finding replay

Schema 39 replays the saved `mcu.stm32_cubemx_pin_map` findings from the typed
`Stm32PinMapCoverageReport`. The coverage record already retains IOC, authored
map, native-netlist, mismatch, and unmapped-device observations. The report
first checks those source identities against its source inventory and netlist,
then `validate_stm32_pin_map_findings` rebuilds expected candidates through
`stm32_candidates` and compares the complete rule, subject, message, evidence,
and fingerprint projection.

`Stm32ReportEvidenceValidationInput` carries coverage, report source hashes,
netlist identity, findings, completeness, and whether the schema requires
candidate replay. Complete schema-39 reports must match retained observations
one-to-one. BLOCKED reports keep the existing completeness rule: an empty
partial finding set skips full projection; a non-empty set is checked as
complete. Schema 38 and earlier continue to use the prior source-identity
validation without the new projection requirement.

The change does not alter candidate predicates, project policy, rule
disposition, firmware configuration claims, electrical approval, or native
tool evidence. The focused report and architecture selection passed 226 tests;
Ruff and project-configured strict Pyright passed. Full consumer CI and native
KiCad were not run.

Next: continue the report-route audit from reviewer facts lost across
serialization, available source identities, policy owners, and actual
consumers. Do not split modules by line count.

## Mapped power-sequence report source rows (schema 40)

The live power-sequence candidate owner already retains a typed authored
`PowerSequenceMap` beside each observed mismatch or output-to-enable cycle.
Before schema 40, report serialization kept only the mapped-check status,
finding count, and projected findings. A saved report could therefore keep a
plausible count while losing the source facts needed to reconstruct the
reviewer-facing subject, message, evidence, and fingerprint.

Schema 40 adds `power_sequence_candidate_source_scan`. The report captures the
selected typed map once, its canonical map digest, the exact netlist digest,
the authored stage/dependency count, and a discriminated tuple of mismatch or
cycle observations. The scan owner checks the retained map against its digest
and scope. Report validation then checks the map, netlist, requirement, and
candidate identities against the `power.mapped_sequence_dependency_mismatch`
execution record, restores each source observation, and sends it through the
same `power_sequence_candidate_from_source_evidence` projector used by live
evaluation. The shared report validator compares rule, subject, message,
complete evidence, and fingerprint.

Configured scans retain an empty candidate tuple when there are no findings;
an unconfigured rule has no scan. BLOCKED reports retain the established
partial-result behavior and may omit a power-sequence route that was never
run; complete schema-40-and-later reports require its execution entry and
configured source rows. Schema 39 and earlier remain readable through their
count-based compatibility path. Policy mode, `RULE_OFF` visibility,
disposition, candidate predicates, and the heuristic-only approval boundary
are unchanged. The project policy path/hash and native-netlist identity remain
separate source identities; the saved map digest identifies the exact parsed
map used by this rule.

Ownership follows the route: `design_lint_power_sequence_candidate_evidence.py`
owns finding facts and their stable evidence projection;
`design_lint_power_sequence_candidates.py` assembles the live candidate;
`power_sequence_report_source_models.py` owns saved source rows;
`design_lint_power_sequence_report_sources.py` captures and restores them;
`design_lint_report_power_sequence_validation.py` validates this rule; and
`design_lint_report_power_validation.py` coordinates power-owned report
checks. The generic source-bound evidence dispatcher delegates the grouped
route rather than owning the power predicates.

`power_sequence_candidate_source_scan` is included in report reconciliation's
typed changed-field inventory. The focused functional and architecture suites
are mapped to the capture, model, replay, validation, and coordinator owners in
`quality-gates.toml`. `DesignLintReport` is now 578 lines and its recorded
no-growth ceiling moved from 576 to 578 for this required report field; the
evidence dispatcher is 502 lines and has a 502-line no-growth ceiling because
it carries the typed route into the new power coordinator. Neither file was
split to meet a line target.

## PCB inventory saved-report reconciliation (schema 44)

PCB inventory coverage already retains the exact typed comparison rows and
native receipt used by the live candidate builders. Before schema 44, saved
reports checked counts for inventory, DNP, value, board-only, and required-
fitted findings; pad-net findings had no report-level replay check. Equal
counts could preserve a stale subject, message, evidence projection, or
fingerprint.

Schema 44 sends the source-bound `PcbComponentInventoryCoverageReport` through
`scan_pcb_inventory_candidates` and compares findings one-to-one across
`pcb.schematic_component_inventory`, `pcb.schematic_pcb_dnp_mismatch`,
`pcb.schematic_pcb_value_mismatch`, `pcb.schematic_pcb_pad_net_mismatch`,
`pcb.board_only_footprint`, and `pcb.required_fitted_reference`. The shared
projection validator checks rule, subject, message, complete evidence, and
fingerprint. Source/netlist identity remains a separate prior check; report
mode and disposition remain policy facts validated by their own route.

`design_lint_report_pcb_inventory_validation.py` owns this schema-aware replay
and the legacy reconciliation. Schema 43 and earlier retain their prior
count-check behavior. Incomplete finding collections still skip exact replay;
complete blocked coverage replays the blocked candidates emitted by the live
builders. The change adds no serialized field and changes no electrical
predicate, finding wording, disposition, or approval meaning.

## RF antenna saved-report reconciliation (schema 45)

RF module antenna coverage retains each authored module requirement beside the
source-bound schematic and PCB comparison row. Live evaluation already turns
every incomplete row into a finding through
`pcb_requirement_coverage_candidates`; saved reports previously checked only
the coverage netlist identity, so an altered finding could survive when its
count remained unchanged.

Schema 45 replays the retained report through that same candidate builder and
the shared one-to-one projection validator. It checks rule, subject, message,
complete evidence, and fingerprint for `pcb.rf_module_antenna_keepout_coverage`.
Complete reports require no finding for this rule; incomplete rows recreate the
live findings; blocked, disabled, and unrequested reports have no projected
findings. A report with an incomplete finding collection still skips replay.
Schema 44 and earlier keep their existing source-identity checks without the
new projection requirement. No serialized field, electrical predicate,
finding wording, policy disposition, or approval meaning changed.

`design_lint_report_pcb_rf_antenna_validation.py` owns the schema-aware
reconciliation. The source-bound evidence coordinator retains its hash checks
and passes a typed report context to the owner. The rule catalog and
`quality-gates.toml` identify the new route and its focused regression suite.
No module was moved or split for a line-count target.

## Generic connector footprint-peer replay (schema 46)

The footprint-peer coverage record now retains typed pin assignments and peer
identity rows for the generic `connector.footprint_peer_pin_assignment_divergence`
and `connector.footprint_peer_pin_all_open` finding families. These rows are
captured from the live candidate's native source evidence and carry the same
netlist-bound coverage record as the aggregate counts.

Schema 46 reconstructs those two candidate families through the shared
footprint-peer projector and checks the saved rule, subject, message, evidence,
and fingerprint against the finding collection. Schema 45 and earlier retain
their prior count and source-identity behavior; incomplete finding collections
continue to skip exact replay. Generic open-outlier counts and named footprint
families remain outside this route and are not claimed as source-replayed.

`connector_footprint_peer_coverage_models.py` owns the footprint coverage and
source models. `connector_footprint_peer_pin_report_candidates.py` adapts the
retained rows back through the live projector, while
`design_lint_report_connector_peer_pin_validation.py` owns report replay. The
compatibility model registry and existing peer coverage service continue to
re-export or assemble the typed owner. No electrical predicate, finding
wording, policy disposition, or approval meaning changed, and no module was
moved for a line-count target.

## Generic connector footprint-peer open-outlier replay (schema 47)

Schema 46 retained and replayed generic footprint-peer divergence and all-open
findings, while generic open-outlier findings remained covered only by the
aggregate open-outlier count. That aggregate also includes named rule families,
so it could not serve as an exact source count for the generic family.

Schema 47 adds `generic_open_outlier_finding_count` and includes
`connector.footprint_peer_pin_open_outlier` in the typed footprint-peer source
rows. Each row retains the exact peer assignments, symbols, shared anchors,
reviewed scope basis, pin metadata, and native electrical type. Saved complete
reports reconstruct this source through the existing live candidate projector
and compare rule, subject, message, evidence, and fingerprint against findings.
The schema-aware validator enables this replay at v47; schema 46 continues to
replay divergence and all-open while retaining count-only open-outlier
compatibility.

The footprint-owned coverage model validates source-row counts for all three
generic families and ensures the new generic count cannot exceed the unchanged
aggregate count. The legacy `hwrepo.models` export remains as a compatibility
alias, and `quality-gates.toml` maps that boundary to the architecture test.
The focused report and architecture selection passed 56 tests. No predicate,
finding disposition, electrical approval meaning, or native capture behavior
changed. Named open-outlier families remain separate routes; no file movement
was driven by a line target.

## Named connector footprint open-outlier replay (schema 48)

The seven named footprint open-outlier rules had typed live evidence, but their
saved reports reconciled only the shared aggregate count. Schema 48 adds a
separate typed source collection, preserving each candidate's rule id, native
peer identities, fitted and PART_ID-free status, complete pin inventories and
metadata, exact target assignments, exact common-anchor net assignments, and
reviewed peer-scope basis.

`connector_footprint_named_open_report_models.py` owns the serialized source
contract. `connector_footprint_named_open_report_candidates.py` captures live
typed evidence and reconstructs candidates through the shared named-open
projection and message builders. The footprint coverage model validates the
named-plus-generic source counts against the aggregate; the report validator
compares complete candidate projections for all seven named rules. Schema 47
remains readable without named source rows, while schema 48 requires them.

Regression coverage exercises all seven rules, same-count source tampering,
current-schema row requirements, and schema 47 compatibility. The source/test
map records the new owner route. Predicates, policy dispositions, and
electrical approval meanings are unchanged. No module was split for line
count.

The focused schema-48 report and owner selection passed 26 tests. The exact
schema-48 owner checks pass; two unrelated legacy-model architecture assertions
remain failing when run directly (one missing compatibility export and one
existing 519-line source-model module). The final Alphus resniff adds no runtime
type or Python-style diagnostic identity and no new source-family family. See
the architecture execution plan for the complete gate and live-tag comparison.

## Named component power-input report replay (schema 49)

The three named component power-input rules already produced typed live
candidates, but saved reports retained only their finding counts. Schema 49
adds a typed source row for named assignment divergence, mixed open assignment,
and all-open assignment. Each row retains the peer identity basis and members,
component identity metadata, native `power_in` type, each pin's original
function text, and its exact zero-or-one net assignment.

`component_named_power_input_report_models.py` owns the row contract and
validates peer identity, complete PART_ID matching facts, function agreement,
assignment cardinality, and the selected rule's assignment state.
`component_named_power_input_candidates.py` owns the established candidate
wording and projection for both the live and saved routes.
`component_named_power_input_report_candidates.py` captures and restores rows;
`design_lint_report_component_named_power_input_validation.py` requires the
rows at schema 49 and replays each rule against the complete saved findings.
Schema 48 remains readable without the new rows.

Every schema-49 complete report retains an empty tuple for each named rule even
when that rule finds no candidate. Regression cases exercise all three rules,
per-peer function text, PART_ID identity, same-count source edits, forged
finding fingerprints, empty-row requirements, and schema-48 compatibility.
Predicates, candidate wording, policy dispositions, and electrical approval
meaning remain unchanged. No module was split for line count.

## Connector PART_ID peer coverage replay (schema 50)

Schema 50 retains each connector PART_ID peer candidate's source facts instead
of preserving only aggregate counts. The typed rows include native identity,
member references, symbol/value/footprint metadata, pin inventories and
observed pin numbers, pin function/electrical type, exact assignments, and the
reviewed partition scope. Coverage replay uses the same summary builder as the
live scan, and saved-report validation rebuilds the source rows and compares
the resulting candidates. Schema 49 and earlier remain readable without the
new field; schema 50 requires it.

The owners are `connector_part_id_peer_report_models.py`,
`connector_part_id_peer_report_sources.py`,
`connector_part_id_peer_coverage.py`, and
`design_lint_report_connector_part_id_peer_validation.py`, with source capture
in `connector_peer_pin_scan.py` and shared summary construction in
`connector_peer_pin_coverage.py`. Regression cases cover eligible and
ineligible metadata, same-count source tampering, current-schema source-row
requirements, and schema-49 compatibility. Predicates, wording, dispositions,
and electrical approval meaning did not change. No module was split to meet a
line target.

## Generic component-peer all-open and mixed-open replay (schema 51)

The two generic component-peer open rules previously kept only finding counts
in saved reports. That removed the facts needed to explain or replay a finding:
peer identity basis and member symbols, complete component identity metadata,
the target pin and electrical type, each member's original pin function and
exact zero-or-one net assignment, and the separate shared-anchor pins and net.

The route now follows explicit owners:

- `component_peer_pin_types.py` owns the generic-open rule ID and electrical
  type policies.
- `component_peer_pin_open_report_models.py` owns strict typed rows and checks
  identity, assignment pattern, generic function/type, and anchor consistency.
- `component_peer_pin_open_report_candidates.py` captures live source rows and
  rebuilds candidates through the canonical live prompt/evidence projection.
- `component_peer_pin_coverage.py` attaches rule-specific rows to report
  coverage, and `design_lint_report_component_peer_open_validation.py` replays
  them against the complete finding set.

Schema 51 requires source collections for both rules, including empty
collections when no findings exist. Schema 50 remains readable. Regression
coverage rejects anchor edits that preserve counts, invalid all-open
assignments, missing current-schema collections, and changed candidate facts.
The default-off policy, predicates, wording, and electrical approval meaning
did not change. The work did not split a module to satisfy a line threshold.

## Mapped oscillator output-path report replay (schema 52)

The oscillator output-path candidate already retains its authored map,
source-bound mismatch observation, and netlist digest. Before schema 52, the
saved report carried only the mapped execution's map digest and finding count.
The new `oscillator_output_path_candidate_source_scan` retains the authored map
once, its exact digest and requirement count, the report netlist identity, and
one typed mismatch row per finding. Configured empty scans retain an empty row
tuple; unconfigured checks retain no scan. Blocked scans with no netlist digest
still retain the authored map and any observed mismatches.

`oscillator_output_path_report_source_models.py` owns the strict row contract
and map/scope checks. `design_lint_oscillator_output_path_report_sources.py`
captures and restores the source facts through the same live candidate
projection. `design_lint_report_oscillator_output_path_validation.py` checks
the mapped run identities, finding count, and complete finding projection.
Schema 51 remains readable through the earlier count-based path. The authored
requirement, mismatch predicate, candidate wording, policy disposition, and
electrical approval meaning did not change. The typed source-test map and
architecture suite cover the report route; the report model stays within its
existing no-growth ceiling.

## Mapped LED current report replay (schema 53)

The LED current candidate already retained a project-authored map and a copied
`NetlistContract`, then emitted a flattened string projection. The report kept
the mapped run's map digest, netlist digest, requirement count, and finding
count, but discarded the exact inputs used by the evaluator. Schema 53 adds
`led_current_range_candidate_source_scan` with the authored map, normalized
netlist, both source identities, and requirement count. Saved reports replay
through `led_current_range_candidates` and compare complete findings with the
live projection.

`led_current_range_report_source_models.py` owns the typed serialized source
route; `design_lint_led_current_report_sources.py` captures it and invokes the
canonical candidate service; `design_lint_report_led_current_validation.py`
binds it to the mapped execution and report netlist. Schema 52 remains readable.
Configured empty checks retain the map and netlist, unconfigured checks retain
no scan, and blocked checks preserve available observations. The rule remains a
review heuristic; no predicate, wording, disposition, or approval meaning
changed.

This first route retains the complete normalized netlist so saved evaluation
can rerun the existing predicate without a second implementation. That can
increase report size. Revisit a smaller typed observation slice only after its
fields can be shown to cover every LED rule input and preserve the same replay;
do not replace it with a count or an assumed projection. No module was split by
line count.

## Mapped USB data-path report replay (schema 54)

The mapped USB data-path run previously serialized its map and netlist digests,
requirement count, and finding count, while dropping the inputs required to
replay the comparison. Schema 54 stores a typed
`usb_data_path_candidate_source_scan` on that rule's mapped execution row. It
retains the authored `UsbDataPathMap`, normalized `NetlistContract`, both
identities, and the authored requirement count. Validation invokes the canonical
USB candidate service and compares the complete finding projection.

`usb_data_path_report_source_models.py` owns the strict input contract;
`design_lint_usb_data_path_report_sources.py` captures and replays the canonical
service; `design_lint_report_usb_data_path_validation.py` reconciles the retained
route; and `design_lint_report_mapped_check_validation.py` owns generic mapped-run
identity checks and rule dispatch. The shared evidence validator remains a
dispatcher. Configured empty runs retain their map and observation, unconfigured
runs carry no source scan, and blocked runs preserve available observations.
Schema 53 remains readable. No predicate, wording, rule mode, or electrical
approval meaning changed. The source/test map and architecture checks cover each
owner; the dispatcher is below 500 lines after extracting this behavior owner.

## PCB measurement saved-report replay (schema 55)

Schema 55 binds saved findings for decoupling proximity, protection entry path,
minimum track width, reference-plane coverage, and thermal-via coverage to their
typed retained coverage reports. `design_lint_report_pcb_measurement_validation.py`
reuses `pcb_measurement_coverage_candidates()` and the shared one-to-one
projection validator, so restored findings must match the live candidate's rule,
fingerprint, subject, message, and evidence. Schema 54 and earlier retain their
existing compatibility behavior. The route does not change a predicate, rule
mode, evidence meaning, report status, or electrical approval boundary.

### Connector return-scope singleton report replay (schema 56)

Schema 56 retains the normalized `NetlistContract` used to evaluate
`connector.return_supply_scope_singleton` in
`connector_scope_singleton_source_scan`. The report already retained connector
coverage, but that coverage alone could not reproduce the candidate without
the exact observed netlist. The typed source row binds that observation to the
report netlist digest.

`connector_scope_singleton_report_source_models.py` owns the saved source
contract; `design_lint_connector_scope_singleton_report_sources.py` captures
and replays through the canonical `connector_scope_singleton_candidates`
owner; and
`design_lint_report_connector_scope_singleton_validation.py` compares the
replayed complete finding projection. Capture retains an empty scan when
connector coverage is present but the rule has no candidate, so configured
coverage and an unconfigured route remain distinct. Schema 55 and earlier
remain readable without this source row.

The current interface-catalog identity must still match retained connector
coverage before it can produce source-matched findings. The report route does
not change the rule predicate, policy disposition, wording, or electrical
approval meaning. The typed source/test map and architecture owners cover the
route; no module was split for line-count reasons.

### Serial peer-reference review route

The project context loader captures the electrical-contract path and digest
before reading `SerialPeerAnalysis`, checks the digest again after parsing, and
stores the `ElectricalContractSourceIdentity` with the authored roster. During
evaluation, `bind_electrical_contract_peer_contexts` withholds an authored map
whose identity does not match the current contract, retaining a pending state
and a source-binding issue.

The observed `NetlistContract` remains a separate input. The serial peer scan
recognizes either directionally clear native UART TX/RX links or a bounded
numbered UART/USART label pair between the same two endpoints. It derives each
endpoint's explicit reference-pin assignments from the observed pin inventory.
An authored direct map suppresses a review only when its source identity,
endpoint identities, signal pins and nets, reference assignments, and policy
match the scan.

`SerialPeerReferenceCoverageReport` retains the authored map state and source
identity, the authored-map digest, the observed-netlist digest, link
dispositions, and typed candidate source rows. Report validation replays the
canonical serial candidate projection from those rows and compares complete
findings. The active catalog owner is
`serial_peer_reference_scan.py#unmapped_serial_peer_reference_reviews`; its
guard maps the owner to all nine distinct fault, valid-control, and
metamorphic fixture modules plus the guard itself.

This is a bounded REVIEW heuristic. It does not determine whether distinct
references should be common, bonded, or isolated, and it does not establish
conduction, PCB continuity, or electrical approval. The route-map change does
not alter the predicate or report schema.

### I3C capability owner and source-test routes

The I3C capability reads native pin functions, component/pin inventories, DNP
state, and net assignments from the normalized `NetlistContract`. The protocol
role parser supplies SDA/SCL and channel clues only. Rule disposition stays in
the existing project policy/evaluation route. These are bounded REVIEW checks;
they do not establish protocol implementation, bus intent, PCB copper,
continuity, electrical approval, or manufacturing readiness.

#### `bus.i3c_unconnected_pin`

- Owner: `i3c_unconnected_pins.py`.
- Candidate evidence: `UnconnectedI3cSignalPin` retains the open pin,
  role/channel, paired pin/function, and assigned peer net.
- Boundary: the candidate projection validates against that typed record; it
  does not retain the full observed netlist in the record.

#### `bus.i3c_generic_connector_pair_review`

- Owner: `i3c_generic_connector_candidates.py`.
- Candidate evidence: `I3cGenericConnectorPair` retains generic connector
  contacts and recognized endpoint pin/net pairs.
- Boundary: the scan also consumes optional connector coverage for map
  suppression, but candidate evidence retains the pair rather than the full
  netlist and map source identity.

#### `bus.i3c_signal_on_named_rail`

- Owner: `i3c_signal_named_rail.py`.
- Candidate evidence: `I3cSignalNamedRailEvidence` wraps `NamedRailPinSource`,
  which retains and validates against the observed netlist.
- Boundary: named-rail role and I3C pin function remain review clues; no
  voltage or intended-use inference is made.

#### `bus.i3c_sda_scl_same_net`

- Owner: `i3c_same_net.py`.
- Candidate evidence: `I3cSameNetEvidence` retains the observed netlist,
  endpoint, channel, pin roles, and exact assignment.
- Boundary: the existing native-output exclusion remains delegated to ERC.

The source/test map now routes all four owners to the active catalog's fixture
modules and to `test_design_lint_i3c_source_test_map_architecture.py`. That
architecture guard checks declarations and owner/fixture reachability. It is
not execution coverage or source freshness evidence. The saved-report route is
now specified separately below; candidate evidence projections remain owned by
their original rule modules.

### Protocol saved-report candidate replay (schemas 57 and 58)

Schema 58 retains `protocol_candidate_source_scan`, containing the normalized
observed `NetlistContract` and its report netlist digest. The scan carries
predicate inputs that candidate-specific evidence projections do not retain;
connector context remains in the report's existing `connector_coverage`
field. Schema 57 remains readable through the legacy
`i3c_candidate_source_scan` JSON field, and its replay contract remains scoped
to the four I3C rule IDs. The model accepts that old field as an input alias
while current reports serialize the protocol field.

`protocol_candidate_report_source_models.py` owns the typed scan record.
`design_lint_protocol_report_sources.py` captures and replays through the
canonical live coordinators: I3C uses `two_wire_signal_candidates`, Ethernet
uses `ethernet_candidates` with typed `EthernetCandidateInputs`, and Ethernet
plus USB named-rail candidates use `bus_named_rail_candidates`. It filters to
the active rule IDs instead of copying their predicates.
`ConnectorCoverageReport` supplies the same reviewed-reference projection to
live peer evaluation and saved report replay.
`design_lint_report_protocol_candidate_validation.py` binds the scan digest
to the report, checks connector-coverage identity when available, and requires
the saved finding projection to match replayed candidates.

The route covers four I3C IDs, seven Ethernet IDs, and four USB IDs:
`bus.usb_signal_on_named_rail`, `bus.usb_data_polarity_label_mismatch`,
`bus.usb_dp_dm_same_net`, and `bus.usb_unconnected_data_pin`. The USB 2.0 data
checks share the focused `design_lint_usb_netlist_candidates.py` coordinator
between live bus scanning and saved-report replay. The route invokes that
canonical coordinator; it does not copy the three predicate implementations.
These checks depend only on the normalized netlist already stored in schema 58,
so the serialized report shape and schema version remain unchanged.

The USB peer-data route is separate from these netlist-only checks. It also
consumes the authored USB data-path map and reviewed connector scope retained
through existing schema-54 and connector-coverage sources. The combined peer
replay contract is described in the following USB peer section.

A complete schema-58 report with a netlist identity requires the scan. An
incomplete blocked report may omit it. Schema-57 reports replay only I3C
findings, preserving the older contract; Ethernet and USB findings remain
readable there without replay. Schema 56 and earlier remain readable without
protocol source rows, and rows are rejected on those earlier schemas.

The source/test completeness guard now covers 15 rule IDs across 14 predicate
owners, including each newly routed USB rule's fault, control, metamorphic, and
saved-report suites. Function and net-label names remain review clues: they do
not establish bus membership, required connectivity, physical polarity,
copper, or continuity.

This route does not change a predicate, rule mode, policy disposition, finding
wording, electrical approval boundary, or native-tool requirement. Its
owner/fixture completeness guard and report route are declared in the Alphus
source/test map. Dirty-checkout source/test coverage remains freshness
metadata, not revision-matched execution proof.

### Open-output bias replay from the retained netlist (2026-12-09)

The generic open-collector/open-emitter heuristic consumed only the normalized
netlist, but it had been bundled into `scan_control_candidates`. Its saved
control source rows retained only emitted candidate facts, so they could
reproject existing rows but could not rerun the predicate or detect a missing
finding.

`design_lint_open_output_bias_candidates.py` now owns the typed open-output
candidate input and scan. `design_lint_candidate_aggregation.py` calls it as a
separate capability; the control-input scan contains only control rules.
`design_lint_open_output_candidate_evidence.py` owns the signal finding
projection while `open_drain_heuristics.py#open_output_bias_gaps` remains the
catalogued predicate owner. The saved-report validator reruns this same
capability against the normalized `NetlistContract` retained in the existing
schema-58 `protocol_candidate_source_scan` and compares both open-collector
and open-emitter finding projections. It also binds that source scan's netlist
digest to the report digest.

No report field or schema bump was needed. Current control source rows omit
open-output candidates because the signal capability now has its own replay
route. Older schema-36 through schema-57 control source rows with an
`open_output_bias_gap` record remain readable and use the prior typed
projection. Schema 58 replays signal candidates from the retained netlist,
including empty scans.

The focused control, open-output, report, and architecture slice passed 35
tests. Ruff passed for touched Python files and full strict Pyright reported
zero diagnostics. The source/test map now has 556 owners, 1,865 edges, and 695
unique test files. No predicate, finding wording, default disposition, or
electrical approval meaning changed; no module was split by line count.

The schema-58 USB peer route now binds the authored data-path map and retained
connector scope alongside the normalized netlist; see the following section.

### USB peer saved-report replay with authored map and reviewed scope (schema 58)

The four USB peer finding families need more than the normalized netlist:
`bus.usb_peer_reference_review`, `bus.usb_peer_data_pair_crossed`,
`bus.usb_generic_connector_phy_pair_review`, and
`bus.usb_unmapped_multi_pin_topology`. Replay now composes the existing
`protocol_candidate_source_scan`, the existing mapped USB data-path execution
and `usb_data_path_candidate_source_scan`, and the reviewed connector list in
`connector_coverage`. No new report field or schema version was required.

`design_lint_usb_peer_report_replay.py` composes the typed inputs and delegates
to the canonical `scan_usb_peer_reference_reviews` and
`usb_peer_group_candidates` services. A configured USB map source must match
the mapped-run digest, report netlist digest, and exact normalized netlist
retained by the protocol scan. A not-configured map stays distinct from an
authored map. Reviewed connector references come from the same coverage row
used by live peer evaluation.

`design_lint_report_usb_peer_group_validation.py` rebuilds
`UsbPeerReferenceCoverageReport` from the retained netlist, map, and connector
scope, then requires exact equality with saved coverage. It also compares the
complete finding projection for all four rule IDs, including empty scans, so
omitted findings are detected. Older schema-57 reports retain their existing
I3C-only replay contract; current schema-58 output remains backward compatible
without a schema bump.

The route validates source identity and review projection. It does not change
the predicates, rule modes, reviewer decisions, electrical approval boundary,
or native-tool requirements. Its direct predicate owners remain in their
existing theme modules; the replay service is an input-composition and
validation owner.

### Return theme fixture routing and report-replay boundary

The active `returns` rule catalog currently has eight rules across six direct
predicate owners. Its source/test map now connects each owner to the
catalogued fault, valid-control, and metamorphic fixture modules. The new
catalog-derived architecture guard resolves fixture references through
`tests.design_lint_fixture_reachability`, checks unique source rows, and
fails if a future return rule lacks a source/test route.

The `connector.return_distribution` owner also maps
`test_design_lint_component_coverage_finding_consistency.py`. That saved-report
test exercises `design_lint_report_return_distribution_validation.py`, which
rebuilds candidates from the retained authored coverage entry and checks the
full finding projection. The model retains the authored return map, connector
and interface identities, and the report's netlist binding.

### Return saved-report replay from the retained netlist (schema 59)

The seven active return rules whose predicates consume normalized netlist
evidence now replay from the report's existing netlist candidate source scan
and source-matched connector coverage. The route does not serialize a second
return-specific copy of the netlist.

`netlist_candidate_report_source_models.py` owns the typed retained scan with
its netlist digest and observed netlist. The historical
`protocol_candidate_source_scan` JSON field remains compatible; internal
report evaluation uses its `netlist_candidate_source_scan` property. The old
protocol model name is a compatibility alias to the generic netlist scan.

`design_lint_return_report_sources.py` reuses the canonical component and
connector candidate services, then selects the return cohort:
`component.repeated_return_pin_function`,
`component.unconnected_return_pin`, `connector.no_connected_return`,
`connector.return_pin_on_positive_rail`, `connector.unconnected_return_pin`,
`net.numbered_returns`, and `net.return_labels_without_pin_roles`.
`design_lint_report_return_domain_validation.py` binds replay to the retained
netlist digest and source-matched connector coverage, then compares the full
candidate projection with the saved findings, including empty scans.

`connector.return_distribution` remains on its existing authored-coverage
replay route through `design_lint_report_return_distribution_validation.py`.
Schema-59 validation replays the new return cohort; older reports retain their
prior contract and do not attempt schema-59 return replay. The route adds no
new source field and changes no predicate, disposition, electrical-approval
meaning, or native-tool requirement.

### Global PCB DRC severity settings: source-bound saved-report replay (schema 63)

Eight active rules review KiCad project-wide DRC severities:
`pcb.core_drc_check_ignored`, `pcb.core_drc_check_warning`,
`pcb.dfm_drc_check_ignored`, `pcb.dfm_drc_check_warning`,
`pcb.signal_integrity_drc_check_downgraded`,
`pcb.electrical_drc_check_downgraded`,
`pcb.miscellaneous_drc_check_downgraded`, and
`pcb.warning_default_drc_check_ignored`. The project decision is whether an
Error-default native check was intentionally suppressed or downgraded.

The live owner `pcb_drc_global_severity_review.py` reads the authored
`.kicad_pro` through `_source_bound_drc_settings`. It requires the path in the
current source-hash inventory, checks the digest before and after parsing, and
retains path, digest, project kind, exact KiCad version, and parsed severities
in `SourceBoundPcbDrcSettings`. Each candidate retains that typed evidence.
Missing project settings, unsupported project kinds or versions, and
source-identity mismatches have distinct live outcomes.

`DesignLintReport.pcb_drc_global_severity_source_scan` now retains the typed
settings scan and source identity. The capture owner
`pcb_drc_global_severity_capture.py` preserves path, project kind, exact KiCad
version, captured and observed digests, and category-specific severity records.
Its states distinguish out-of-scope project kinds, unsupported versions,
absent settings, a source-bound settings file (including authored-empty
overrides), a file missing from the source inventory, changed source, invalid
path, and malformed or unreadable content.

The candidate owner `pcb_drc_global_severity_candidates.py` reconstructs the
same eight rule projections from retained settings. Schema 63 binds that scan
to the report's source-hash inventory and, for complete findings, compares the
full candidate projection including an empty result. Failed source captures
require a blocked report. Reports without this scan keep the generic schema 60
route; schemas 62 and earlier retain their existing compatibility behavior.
The DRC route uses schema 63 because schema 60 already protects existing
source-replay contracts, including switching-loop findings.
No electrical predicate, finding disposition, or approval meaning changed.
These review findings do not establish electrical approval or native DRC
results.

### Custom PCB DRC rule scan and replay (schema 64)

The custom `.kicad_dru` route now retains one typed source scan, projects all
seven existing candidate families from its declaration inventory, and replays
those projections through the saved report. Project inspection captures the
scan once and carries it through evaluation and report assembly. Failed capture
blocks a complete report while preserving the partial typed scan for review.
The fixture route for the existing rule owners remains recorded in
`quality-gates.toml`; source/test map completeness remains separate from report
replay and test-execution evidence.

`native_rule_declarations` retains each direct severity clause in source order.
The seven candidate owners consume those retained declarations during normal
inspection; legacy string-based parser entry points project from the same
helpers. The scan records selected project identity, exact KiCad version,
`.kicad_dru` identity and digest, ordered declaration facts, and text-variable
names. For supported text-variable findings it also binds the paired
`.kicad_pro` and `.kicad_pcb` sources. It retains no raw rule-file contents or
resolved KiCad values.

`PcbDruRuleReportSourceScan` and
`capture_pcb_dru_rule_report_source_scan` own the retained scan. It records the
selected project path and kind, exact KiCad version, `.kicad_dru` path,
expected and observed SHA-256 digests, and one ordered tuple of parsed rule
declarations. Each declaration retains its exact name and ordinal, direct
constraint count, unambiguous direct condition when present, and every direct
severity clause as parsed atoms. The scan also retains the sorted unique
text-variable names found in the source. Stable no-follow file readers bind
captured bytes to the inventory; the model stores no raw rule-file contents
and does not resolve KiCad expressions.

The capture states are `OUT_OF_SCOPE_PROJECT_KIND`,
`UNSUPPORTED_KICAD_VERSION`, `ABSENT`, `SOURCE_BOUND`,
`MISSING_FROM_SOURCE_INVENTORY`, `SOURCE_CHANGED`, `INVALID_PATH`, and
`MALFORMED`. `ABSENT` is valid only when the `.kicad_dru` file and its expected
source digest are both absent. A source-bound authored-empty file has its own
digest and an empty declaration tuple. Unsupported versions remain explicit;
the candidate owner preserves each existing rule's version gate, including
the version-independent ignored-severity review, rather than broadening which
rules are considered eligible. Failed source capture requires a blocked
complete report.

The seven candidate projections remain with their existing predicate owner:
ignored severity, exclusion severity, unresolved text-variable substitution,
zero direct constraints, duplicate exact names, case-folded name collisions,
and conflicting direct severities. The shared parser produces one typed
declaration inventory, and this owner projects the existing candidates from
that inventory. For a supported-version text-variable finding, capture also
retains the exact source identities for the paired `.kicad_pro` and
`.kicad_pcb`; it does not retain resolved values. Reports compare all seven
rule families against the retained scan, including empty results, and bind
the `.kicad_dru` plus any paired sources to report `source_hashes`.

Schema 64 carries and replays the scan alongside the schema-63 global-severity
scan; schema 63 and earlier retain their existing report compatibility
contracts. The regressions cover absent,
authored-empty, unsupported-version, malformed, and changed inputs, text
variables with paired-source identity, stable-read failures, exact replay of
all seven candidate projections, and blocked status for failed capture. No
finding predicate, disposition, source eligibility, electrical approval
meaning, or native-tool requirement changes in this route.

### PCB DRC exclusion report replay (schema 65)

The active `pcb.drc_exclusion_present` rule asks whether each saved
per-violation exclusion is still intentional.
An exclusion may suppress a specific native DRC violation; its saved comment
does not constitute approval. The rule does not rerun DRC or infer that the
excluded violation is still present.

The live predicate owner remains `source_bound_pcb_drc_exclusion_candidates`
in `pcb_drc_exclusion_review.py`. Inspection now captures project settings
once through `pcb_drc_exclusion_report_source_service.py` and builds candidates
from that retained scan. The legacy owner entry point adapts the same capture
service for existing callers.

Schema 65 retains one typed exclusion scan from the exact selected
project-settings bytes. It distinguishes out-of-scope project kinds,
unsupported KiCad versions, an absent exclusion list, an authored empty list,
source-bound exclusions, missing source inventory, changed sources, invalid
paths, and malformed settings. The scan retains ordered unique marker/comment
records and exact project path, configured KiCad version, and expected and
observed digests; it retains neither raw JSON nor a claim about current board
violations.

Complete schema-65 reports bind the project digest and replay
`pcb.drc_exclusion_present` against every retained marker, including the empty
projection. Failed capture blocks a complete report. Schema 65 carries the
preceding schema-63 global-severity and schema-64 custom-rule scans as well.
The source/test map now connects the direct predicate owner
to its catalogued fault, control, and metamorphic fixtures; an architecture
guard checks the owner map and scan-to-evaluation/freshness route. The route
does not add a rule, change the predicate or disposition, require native
KiCad, or establish electrical or manufacturing approval.

### PCB differential-pair and signal-path DRC finding replay (schema 60)

The saved report already retains typed, source-bound coverage for authored
differential-pair and signal-path DRC requirements. The report validator now
passes those records as `PcbDrcRuleCoverageEvidence` to
`design_lint_report_pcb_drc_rule_coverage_validation.py`. That owner rebuilds
the pair and signal-path candidates through the shared
`pcb_requirement_coverage_candidates()` translator used by evaluation and
requires complete schema-60-or-newer findings to match the retained
projection, including empty coverage. Replay compares rule ID, subject,
message, evidence, and fingerprint.

This adds no duplicate candidate or source fields. Existing report source
identity checks continue to bind both coverage records to the captured project
and native DRC inputs. Schema 59 and earlier retain their previous replay
contract, and incomplete reports keep their partial-result behavior. The
existing predicates, requirement status meanings, dispositions, and electrical
approval semantics are unchanged; a replayed finding is review evidence, not
proof of electrical approval or manufacturing readiness.

The catalog-derived route guard maps the two active predicate owners, their
fixtures, candidate translation, typed report evidence, validation, and report
projection to the source/test map. The focused behavior and architecture slice
is `tests/test_design_lint_report_pcb_drc_rule_coverage_replay.py` plus the
owner-map guard. The map describes intended regressions and is not evidence
that those tests ran.

### PCB measurement owner source/test route (schema 55)

The schema-55 measurement report route binds decoupling proximity, protection
entry path, minimum track width, reference-plane coverage, and thermal-via
coverage findings to their typed retained coverage reports. The shared
`pcb_measurement_coverage_candidates()` translator is used by both live
evaluation and `design_lint_report_pcb_measurement_validation.py`; complete
schema-55 reports must preserve the exact finding projection.

The source/test map now links all five direct predicate owners to their
catalogued fault, valid-control, and metamorphic fixture modules, as well as
the schema-55 replay suite. The thermal-via owner already had a source row, but
that row did not include all catalogued fixture modules or the replay suite.
`tests/test_design_lint_pcb_measurement_source_test_map_architecture.py`
derives these expectations from the active catalog and verifies the policy
relationships, so later fixture or owner changes cannot silently lose their
map route.

This map declares the intended regression routes. Alphus currently marks these
relationships unverified because the checkout is dirty; the focused local test
run is separate execution evidence. No measurement, finding, report schema,
rule mode, disposition, or approval meaning changed. The remaining active PCB
owners without direct source/test rows are audited by decision impact in the
[architecture execution plan](ARCHITECTURE_EXECUTION_PLAN.md).

### PCB inventory source/test map and saved-report replay (schema 44)

The schema-44 report contract replays
pcb.schematic_component_inventory,
pcb.schematic_pcb_dnp_mismatch,
pcb.schematic_pcb_value_mismatch,
pcb.schematic_pcb_pad_net_mismatch,
pcb.board_only_footprint, and
pcb.required_fitted_reference from the retained, source-bound
PcbComponentInventoryCoverageReport. The catalog-derived source/test map now
connects each predicate owner to every catalogued fault, valid-control, and
metamorphic fixture module and to
design_lint_report_pcb_inventory_validation.py, which owns saved-report
replay. tests/test_design_lint_pcb_inventory_source_test_map_architecture.py
checks those relationships against the active catalog and the source-map
declarations.

The MCP parity fixture now binds its variant evidence to the selected
inventory board and includes the schema-required variant-presence snapshot.
This repairs the synthetic fixture's source identity. It does not change the
live candidate builder, report projection, rule policy, or any approval
semantics. The source/test map declares intended regression routes; Alphus
coverage on a dirty checkout still marks them unverified and is not evidence
that those tests executed on a clean revision.

### Thermal-pad scope report-source route (schema 66)

The schema-66 `pcb.explicit_thermal_pad_scope_unreviewed` route retains the
project kind, project-manifest digest, authored thermal-via map, and canonical
map digest in typed report-source context. Replay reads netlist candidates
from the report's existing shared netlist source scan, then verifies retained
project/map identity against the saved thermal-via coverage. It does not copy
the raw netlist into a second report field.

Capture and replay use the same `pcb_thermal_pad_scope_candidates()` owner as
live evaluation. Only PCB and PCB-only source kinds produce candidates. A
complete schema-66 report must preserve the exact finding projection,
including an empty result; blocked or partial report dispositions keep their
existing semantics. Schemas through 65 remain on their existing validation
paths. Tampering with the manifest, shared netlist identity, authored map, or
map digest invalidates the retained-source contract.

This adds saved-report data lineage and replay coverage. It does not change the
predicate, source policy, rule mode, finding meaning, or electrical and
manufacturing approval semantics.
