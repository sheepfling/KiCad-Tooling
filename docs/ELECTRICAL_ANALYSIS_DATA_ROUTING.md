# Electrical analysis data-routing decision

This decision defines the electrical analysis handoffs before any runner
reorganization. It keeps report schema `1` and receipt locations stable while
allowing a requirement family to add an explicit completeness check. Retained
replay fails closed when a saved receipt omits a newly required check. The goal
is to make source authority, intent, evidence, and absence states visible at
each stage; reducing file size is not an acceptance criterion.

Hosted simulator discovery, exact-version evidence, and the digest-pinned
source-build fallback are specified separately in
[simulator setup data routing](SIMULATOR_SETUP_DATA_ROUTING.md).

## Current route

| Stage                    | Current owner and record                                                                                                                                                                                                                                                                                                                                                                                                | Data passed forward                                                                                                                                                                                         | Absence and freshness meaning                                                                                                                                                                                                                                                                                                                                                   |
| ------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Request                  | CLI `electrical.py`, MCP `mcp_electrical.py`, verification, release, or scope adapter; `ElectricalAnalysisRequest`                                                                                                                                                                                                                                                                                                      | Project ID, output location, optional saved native summary, CLI names, and runner mode; checkout root remains a separate explicit argument                                                                  | The runner mode is used only when this operation must capture a netlist. A supplied summary selects retained-evidence inspection instead.                                                                                                                                                                                                                                       |
| Project intent           | `electrical.selected_config`, `electrical.load_analysis`; `ProjectConfig` and `ElectricalAnalysisContract`                                                                                                                                                                                                                                                                                                              | Authoritative project kind, KiCad version/image, source roots, requirements, models, and simulation cases                                                                                                   | No electrical contract is `NOT_CONFIGURED`. Within a contract, an omitted optional section (`None`), `AnalysisPending`, `AnalysisNotApplicable`, and a concrete requirement remain distinct.                                                                                                                                                                                    |
| Source binding           | `electrical.bind_electrical_inputs`; project source hashes and requirement/model digests                                                                                                                                                                                                                                                                                                                                | Source and authored-input path-to-digest inventory                                                                                                                                                          | Missing or stale declared inputs fail the run. Inputs and project configuration are checked again after evaluation, along with the repository source state.                                                                                                                                                                                                                     |
| Netlist observation      | `contract_coach.capture` or `inspect_summary`; `ContractCoachReport`                                                                                                                                                                                                                                                                                                                                                    | Source hashes, native command, summary identity, optional observed `NetlistContract`, and review-only status                                                                                                | Capture is conditional on a requirement needing a netlist. A blocked report or missing observation cannot satisfy a configured requirement.                                                                                                                                                                                                                                     |
| PCB observation          | `NativePcbConnectivityCapture`; `ElectricalPcbEvidence`                                                                                                                                                                                                                                                                                                                                                                 | `NOT_REQUESTED`, `UNAVAILABLE` with its command/reason, or `OBSERVED` with command, project ID, and typed snapshot                                                                                          | Capture is conditional on return-path or probe-envelope requirements. A wrong project kind remains a source failure; missing or failed native evidence remains `NOT_RUN`.                                                                                                                                                                                                       |
| Simulation               | `electrical_simulation_cases.simulation_cases` projects authored contracts in report order; `spice.execute_case` returns `SimulationCaseExecution`; `electrical_simulation_evaluation.evaluate_electrical_simulations` assembles `SimulationCaseResult`                                                                                                                                                                 | Project ID, expected design hashes, exact authored case/model, generated case directory/deck/command/waveform paths, command receipt, and case-scoped checks                                                | No cases is `NOT_REQUESTED`. An unavailable exact version leaves each case `NOT_RUN`; preparation/execution errors are case-scoped `FAIL`. Failed version commands remain hashed artifacts, while the public `commands` index retains a version entry only after an exact match.                                                                                                |
| Evaluation               | `electrical_bus_evaluation.evaluate_electrical_bus_requirements`; `electrical_pcb_evaluation` for return paths and test access; `electrical_netlist_contract_replay` for retained netlist checks                                                                                                                                                                                                                        | Narrow typed requirement requests plus admitted netlist/PCB evidence or simulation measurement                                                                                                              | Pending, not-applicable, absent evidence, and failed checks produce separate check states. A passing check is limited to the declared contract and observed evidence.                                                                                                                                                                                                           |
| Receipt                  | `electrical_runner.analyze_request`; `ElectricalAnalysisReport`                                                                                                                                                                                                                                                                                                                                                         | Source state, input/artifact hashes, command evidence, and ordered `ElectricalCheck` records                                                                                                                | Reports record schema `2` when a project-configuration identity was captured; failures before capture may retain schema `1`. Report limits explicitly exclude electrical approval, physical verification, and manufacturing acceptance.                                                                                                                                         |
| Retained replay          | `electrical_evidence_admission.admit_retained_electrical_evidence`, `electrical_evidence.verify_electrical`, `electrical_evidence_contract_checks`, `electrical_pcb_retained_replay.replay_retained_pcb_evidence`, `electrical_evidence_closeout.verify_retained_electrical_evidence_closeout`; `ElectricalEvidenceAdmission`, `RetainedElectricalContractReplay`, `LoadedReportReceipt`, and `PcbRetainedReplayResult` | The release-referenced report receipt, current project configuration and reviewed contract, captured report artifacts, current project PCB bytes when needed, and optional retained native-netlist identity | Admission returns the selected report, current configuration capture, and typed contract together. Replay passes named checks, PCB-connectivity need, and native identity. Closeout rechecks report, configuration, required native identity, input bindings, and artifact inventory after replay; current PCB bytes are shared by PCB replay and later test-access evaluation. |
| Current PCB source       | `electrical_pcb_retained_replay.capture_current_board_source` calls `pcb_test_access_board.capture_pcb_test_access_board`; `PcbTestAccessBoardCapture` and parsed `PcbTestAccessBoardSource`                                                                                                                                                                                                                            | Project board path, stable source bytes and digest; parsed footprint records only when test-access checks need them                                                                                         | Return-path and probe freshness checks use the digest from captured bytes. Test-access evaluation parses those same bytes. An unavailable source fails its check or blocks retained replay.                                                                                                                                                                                     |
| Retained artifact access | `electrical_artifact_access.read_electrical_artifact`, `verify_electrical_artifact_inventory`, and `report_receipt_access`; `ElectricalArtifactBytes` and parsed model records                                                                                                                                                                                                                                          | Expected digest, exact captured bytes, and parsed value for requirements, netlist evidence, waveform, and report inputs                                                                                     | Individual reads verify and parse the same captured byte buffer. The report-listed inventory is checked before replay and again during closeout; a mismatch fails before the consumer uses the artifact.                                                                                                                                                                        |

The retained simulator stage is owned by
`electrical_simulation_replay.replay_retained_simulation_evidence`. After the
verifier admits the exact command inventory, this owner checks the retained
simulator-version receipt, each case command, each generated deck against its
reviewed case, and waveform checks from the same digest-bound bytes. It returns
ordered checks in `RetainedSimulationReplay`; the verifier appends those after
the retained contract and PCB checks. The report schema and public surfaces do
not change.

The retained-artifact owner reads each selected input once, computes the expected digest from those
captured bytes, and parses that same buffer. `waveform_data.parse_waveform_bytes` keeps the waveform
samples and recorded SHA-256 tied to one input. Consumers may recheck the current path before
publishing, but they do not reopen a different copy for parsing.

The chart-suite path reads each project report through `read_report_receipt`, compares that captured
model with the suite entry, and passes the same loaded receipt to chart assembly. A second report
read cannot replace the validated project report between comparison and rendering. The final
path-digest check still rejects a source report that changes while charts are produced.

Retained electrical replay uses the same report receipt and compares its
captured digest with the release reference. It captures and verifies the saved
requirements, ngspice command receipts, generated decks, and waveform bytes
through `electrical_artifact_access`; model parsing and waveform checks consume
those verified bytes. The focused
`electrical_pcb_retained_replay.replay_retained_pcb_evidence` owner captures
the PCB snapshot, access-probe requests, native command receipt, and probe
source through that same digest-bound reader. When return-path and access-probe
requirements both apply, their checks share one captured snapshot and command
instead of reopening the same report artifacts. Probe provenance compares the
captured source digest with both the expected probe and snapshot.
`pcb_test_access_board.capture_pcb_test_access_board` captures the current
project board once. Return-path and probe provenance use that capture's digest,
and test-access parsing consumes the same captured bytes. Return-only or
probe-only checks do not parse footprint records. No report schema or surface
behavior changes.

Live capture and retained replay use
`ElectricalAnalysisContract.requires_schematic_netlist` as the shared policy
for deciding whether authored requirements need a schematic netlist. Retained
replay emits grounding checks, PCB return checks, protocol checks, electrical
limits, RS-485, control inputs, power connectivity, test-access, high-frequency,
and power-budget checks in report order. The protocol stage owns pin
connectivity, I2C pull-ups, CAN termination, USB-C, SPI, and serial peers. The
electrical-limit stage owns digital-peer voltages, component voltage and power
ratings, connector contacts, and MOSFET stress. RS-485, control-input, and
power-connectivity requirements have separate stages.

When `PowerConnectivityAnalysis.connector_supply_scope` is enabled, the power
stage also calls `power_connectivity_coverage.py` against the captured native
netlist, connector inventory, interface catalog, and project manifest. It emits
`power-connectivity/connector-supply-coverage` and requires each reviewed
supply-role connector pin to appear in the authored source/load endpoints with
the exact rail net, or to have a reasoned native-open disposition outside the
power map. Live and retained replay use the same source-bound service. Older
contracts omit this row unless they opt in.

For each replayed typed contract field, active requirements call the canonical
predicate against the captured netlist, not-applicable requirements produce a
not-applicable check, and absent optional requirements are omitted. Policy
validation rejects authored pending requirements before retained replay.
`verify_electrical` requires the replayed check tuple to equal the stored
report tuple, preserving report order and identity.

Required `GroundingAnalysis` also emits `grounding/return-pin-coverage`. It
requires every native pin whose function is recognized by the shared
return-function classifier to appear in an authored ground domain or in the
exact `reviewed_return_pin_exceptions` mapping with a nonempty rationale.
Stale pin exceptions fail. Component-level coverage remains a separate
requirement and accepts a component with a reviewed exact-pin exception.
Pending grounding reports list recognized pin functions and their exported
net assignments as review context. This gate catches incomplete domain scope;
it does not infer that separate domains must join, establish board copper or
bond continuity, or identify return pins missing from native pin-function
metadata. Saved reports from before either grounding coverage check lack the
new row and must be regenerated before they can satisfy exact retained-check
replay.

Required grounding also emits `grounding/return-component-pin-role-evidence`.
When a component has at least one recognized native return function, the check
reviews its connected pins in the exported pin inventory. A connected pin with
absent, blank, or `~` function metadata must be assigned to a ground domain or
have an exact `reviewed_unclassified_pins` rationale. This is metadata
completeness review; it does not classify the pin as a return. Unconnected
pins, components without a recognized return function, and contracts without
pin inventory are outside this check. Generic present labels such as `Pin_9`
remain available as native evidence and are not treated as missing. Pending
grounding includes connected unnamed contacts as review context when the
inventory is available.

When `GroundingAnalysis.connector_return_scope` is set to
`all_reviewed_connector_return_pins`, the grounding stage also emits
`grounding/connector-return-coverage`. It requires a complete source-bound
connector inventory and interface catalog, then checks that every interface
pin explicitly assigned role `return` appears in an authored ground domain or
has a valid exact exception for a native-recognized return pin. The check
reuses the current netlist, project-manifest, and interface-catalog identities
in both live and retained replay. An omitted catalog role remains outside its
scope; it does not infer return intent from symbol names, pin numbers, or net
names. The ordinary grounding domain check remains responsible for verifying
the exact assigned net. Without the opt-in scope, older contracts retain their
existing check rows.

The native capture owner retains `CommandEvidence` beside the optional
`PcbConnectivitySnapshot` in `NativePcbConnectivityCapture` until
`admit_pcb_connectivity_capture` assigns `UNAVAILABLE` or `OBSERVED`.
`electrical_runner` keeps `NOT_REQUESTED` when planning does not request a
capture. The older `capture_native_pcb_connectivity` tuple return and
`admit_pcb_evidence` command/snapshot arguments remain available as
compatibility adapters; internal operations keep the named capture result.

The simulator's internal `execute_case` handoff retains the authored case,
generated file paths, command receipt, and checks in one validated
`SimulationCaseExecution`. The evaluator carries that record into its
`SimulationCaseResult`, and the electrical runner reads the command from the
retained execution. `spice.run_case` remains a tuple compatibility adapter for
existing direct callers; internal evaluation does not unpack a command/check
pair and reconstruct its case association.

Retained native-summary admission is a separate route from Contract Coach
capture. `read_bound_native_netlist` returns `BoundNativeNetlistEvidence`,
keeping the selected project, current source hashes, validated
`ValidationSummary`, observed `NetlistContract`, and exact native artifact
identity together. Electrical replay and connectivity-atlas generation read
named fields from this result; the atlas no longer reparses the same summary.

CLI analysis, MCP analysis, verification, release preparation, and selected
scope checks already construct the same strict request and call
`analyze_request`. `analyze` is a positional compatibility adapter; its
injected runner remains a test seam. Keep those surface and compatibility
boundaries while improving internal handoffs.

## Data decisions

1. **Keep authored intent separate from observations.** The electrical
   contract owns reviewed requirements and model hashes. Netlist and PCB
   records own what the selected native tools observed. A heuristic or native
   result must not be promoted into authored intent.
2. **Do not collapse absence states.** Preserve the difference between an
   absent electrical contract, an omitted optional section, pending review,
   explicit non-applicability, an unrequested capture, a blocked capture, and a
   missing observation. Do not normalize these to `None`, `False`, or an empty
   mapping at a new service boundary.
3. **Keep capture provenance with its observation through evaluation.** The
   netlist producer returns a `ContractCoachReport` containing the project,
   source hashes, netlist digest, native summary/command, status, and optional
   observation. `electrical_netlist_evidence.admit_netlist_evidence` now
   validates project identity, ready status, netlist digest, and exact source
   hashes. Its `OBSERVED` record retains the complete producer report until the
   existing theme predicates receive the typed `NetlistContract`. A blocked,
   incomplete, or stale report remains `UNAVAILABLE`; no requested capture is
   represented separately as `NOT_REQUESTED`.
   PCB capture now has its own `NOT_REQUESTED`, `UNAVAILABLE`, and `OBSERVED`
   union. The unavailable case retains the command when capture returned one
   and the reason when capture failed or produced no snapshot. The observed
   case retains the project, successful command, typed snapshot, and access
   request digest. Existing return-path checks still compare board, KiCad,
   image, and probe provenance and emit their existing findings.
4. **Use evidence-family inputs, not one optional mega-context.** Netlist,
   PCB connectivity, and simulation are different producers with different
   absence rules. Any new intermediate record should belong to its evidence or
   requirement family and contain only the fields that family consumes. Do
   not create a global bag of optional evidence to replace the runner's local
   variables.
5. **Keep useful maps, make their domains explicit.** The report's
   path-to-digest maps and command-ID-to-command map are homogeneous indexes
   with defined value types; they are not opaque object dictionaries. Use the
   existing `RepositoryPath`, `Digest`, and `Identifier` primitives in
   internal annotations too. `SourceHashInventory` in
   `source_state_models.py` names the common `RepositoryPath`-to-`Digest`
   map used by source-bound checks. A new record is justified when it adds a domain
   invariant or groups one producer's evidence, not merely to wrap a map.
6. **Keep orchestration distinct from predicates.** The operation owns project
   selection, evidence planning/capture, freshness rechecks, and receipt
   assembly. Electrical requirement owners keep their domain calculations and
   comparisons. A coordinator may map requirement states to those owners, but
   it must not become a second home for electrical predicates.
7. **Route bus checks through a narrow family request.** I²C pull-up, CAN
   termination, USB-C, and SPI requirements plus admitted netlist evidence now
   enter `ElectricalBusEvaluationRequest`. Its owner validates that configured
   bus requirements requested capture through their `mode` discriminator and
   the netlist evidence `state`, then delegates calculations to the existing
   theme predicates in their established report order. The shared evaluator
   helper is bounded to the four active analysis models. Missing optional
   sections produce no row; pending and not-applicable sections keep their
   authored statuses.
8. **Route PCB requirements by evidence family.**
   `ElectricalPcbReturnEvaluationRequest` carries only the return-path
   requirement, selected project, and PCB evidence. The test-access request
   carries only test-access intent, the matching netlist evidence, and PCB
   evidence for its probe-envelope stage. These owners preserve the established
   report order and delegate to the existing return-path and test-access
   predicates; the runner still owns capture planning, command indexing, and
   receipt writes.
9. **Keep simulator version and case evidence together.** The simulation
   request carries only the selected project cases, current design-source
   hashes, requested ngspice version, and execution paths. The simulation
   owner distinguishes no requested cases, unavailable version evidence, and
   observed version evidence, then retains each authored case beside its
   command and findings. Source hashes must match before invocation; each
   model/deck digest is checked during deck construction. Validated simulation
   cases and evaluation requests copy and freeze their path-to-digest indexes
   through the shared source-state owner. The setup-time input inventory uses
   that same serialized inventory contract, keeping JSON object fields stable
   while preventing later caller mutation from changing retained identity.
   Public report assembly preserves the existing command index and check order.
10. **Keep retained native-netlist provenance beside its observation.** The
    named `BoundNativeNetlistEvidence` result groups the selected project ID,
    source-hash inventory, validated native summary, parsed netlist, and
    summary/netlist/command digests. Its source map is copied and frozen. This
    replaces an order-dependent pair of return values without changing the
    public electrical or connectivity-atlas report schemas.

## Target handoff

```mermaid
flowchart LR
    A[CLI / MCP / verify / release] -->|ElectricalAnalysisRequest| O[Electrical analysis operation]
    O --> I[ProjectConfig + ElectricalAnalysisContract]
    O --> C[Source-bound netlist and PCB capture owners]
    I -->|four typed bus requirements| B[Bus requirement coordinator]
    C -->|admitted netlist evidence| B
    B -->|ordered bus checks| D[Electrical check assembly]
    I -->|bound simulation cases| S[Simulation evaluation]
    S -->|version and per-case outcomes| D
    I --> D
    C -->|PCB and simulation evidence| D
    D -->|ordered ElectricalCheck records| R[ElectricalAnalysisReport]
    O -->|recheck source and authored inputs| R
    R --> S[versioned receipt]
```

The operation should plan captures from typed requirement variants, keep each
capture's producer record available through the matching evaluation boundary,
and assemble checks in the current deterministic order. It should not pass
arbitrary mappings between phases. `input_sha256`, `artifacts_sha256`, and
`commands` remain serialized report indexes; the report schema and fingerprints
must not change as part of this internal routing work.

## Pilot and acceptance

Netlist admission and bus-family evaluation established the first route pilot.
PCB return-path and test-access evaluation now use the same approach, with
separate typed requests for the two requirement families. Keep follow-on
changes within the electrical operation. Simulation now uses a typed request
and result that keeps version provenance and each authored case through
evaluation. Preserve the old positional `analyze` adapter, public report
schema, check order, receipt contents, and each theme predicate. Split code
only when a separate owner follows from this route, not to meet a line
threshold.

The admission tests cover not-requested, blocked, ready, missing-observation,
missing-digest, cross-project, and stale-source evidence. The electrical
CLI/MCP parity suite exercises no electrical contract; omitted, pending, and
not-applicable sections; ready netlist evidence; blocked or stale saved
evidence; stale project input; and a repository change during evaluation. It
preserves ordered checks, report JSON, and the shared operation route.

On 2026-10-31, `.venv/bin/python -I -m pytest tests/test_electrical*.py
tests/test_capability_architecture.py -q` passed with 288 tests and 34
subtests; one exact native KiCad test was skipped because the native lane was
not configured. The focused netlist admission module passed nine tests and the
bus evaluation module passed five. Ruff, focused Pyright, Rumdl, and
`git diff --check` passed. These synthetic and parity checks do not establish
electrical or manufacturing approval.

## Read-only report indexes (2026-11-05)

`ElectricalAnalysisReport.input_sha256`, `artifacts_sha256`, and `commands` are
now copied and frozen when the report is created. The input index comes from
typed `BoundElectricalInputs`; artifact digests are assembled once at report
construction; command evidence is accumulated locally by the runner. Report
consumers in evidence, chart, view, release, and readiness paths only read these
indexes.

The report serializers still emit ordinary JSON objects with the existing
field names and schema version `1`. CLI and MCP continue to use the same
operation and return the same report type. The focused selection passed 34 tests
and 6 subtests; project Pyright reported zero errors, warnings, or
informations. Ruff and `git diff --check` passed. No exact native KiCad lane ran.

## Release and readiness consumers (2026-11-05)

Release preparation selects electrical evidence for exactly the projects whose
reviewed contracts require it. Release checking recomputes that required set,
then verifies each retained report against the current clean source, contract,
bound input digests, native netlist evidence, checks, commands, and artifact
hashes. Readiness capture records the selected manifest and its nested evidence
dependencies, then stores the separate policy result from `release.check`.
The captured readiness result has `build_authorized=false`; a passing check is
not an approval or publication authorization.

The readiness inventory now uses `ReleaseDependencyInventory`. Its
`artifact_enumeration_complete` state means nested evidence reports could be
read to enumerate their artifacts. A path that is known but absent remains in
`declared_files_sha256` with a null digest; that observation is distinct from
being unable to enumerate a report's dependencies. The public receipt still
uses its schema-version-1 mapping fields. Its source, declared-file, and output
hash indexes are immutable in memory and serialize as ordinary JSON objects.

The release manifest also keeps native, export, and electrical evidence keyed
by project, with typed `EvidenceFile` values; its check outcomes use a closed
`PASS`/`NOT_APPLICABLE` vocabulary. Those maps are now read-only after model
construction and retain the same object-shaped manifest JSON. Release checking
keeps the candidate status separate from policy approval: non-review classes
require an approved status, a scoped approval record, role-eligible actors,
retained approval evidence, and an annotated tag bound to the source commit.
Packaging calls that check, builds a source bundle plus the retained evidence,
and restores and rechecks the staged archive before writing the final package.
Restore verifies the archive index and every member before exposing the
checkout; it does not create a new approval.

The focused readiness module passed eight tests, including known-missing and
unreadable-report cases, immutable-map checks, CLI/MCP parity, and history
freshness checks. After freezing the manifest maps, the release, evidence,
history, and surface-parity selection passed 53 tests and 37 subtests. Project
Pyright, Ruff, formatting, Rumdl, and `git diff --check` passed. No native
KiCad lane ran.

## Shared native pin assignments in control-input checks (2026-11-08)

`control_input_checks`, bootstrap-capacitor control recognition, and connected
control-input bias-gap analysis previously rebuilt case-folded pin-to-net
sets. They now consume the read-only `netlist_pin_net_index` from
`netlist_pin_assignments`. The connected-input inventory builds the index
once and passes it into bootstrap recognition. That predicate case-folds the
exact net values at its comparison boundary to preserve the existing topology
match. Its net-to-pin relation and the bias-gap report's peer-pin relation
remain domain-owned because they serve separate control-analysis lookups.

## SA-01 follow-up — analog divider checks share source-specific pin evidence

LED-current, signal-divider, and regulator-feedback checks each rebuilt a
case-folded set from pin functions, electrical types, and assigned net pins to
decide whether a mapped pin had any native pin evidence. The first also built
a separate assignment index; the latter two passed that index alongside the
rebuilt set. All three now use `NetlistPinEvidenceIndex` for both assigned-net
lookups and `observed_pin_evidence_keys`.

The shared view preserves the checks' existing evidence contract: component
pin-number inventory is validated separately and does not satisfy the
“native pin evidence” check by itself. `all_reported_pin_keys` remains the
broader view for consumers that accept any reported source. Electrical
functions, types, exact net spelling, issue text, coverage status, and report
fields remain owned by their existing services. The index is a derived view of
the admitted `NetlistContract`, not a source receipt.

The focused index, LED-current, signal-divider, regulator-feedback, and
architecture selection passed 114 tests with native KiCad tests deselected.
Ruff, project-aware Pyright (zero diagnostics), Rumdl, and scoped diff checks
passed. No exact native KiCad lane ran.

## SA-01 follow-up — CAN midpoint checks select pin evidence sources explicitly

The split-termination midpoint-capacitor check used native pin functions and
net assignments to identify mapped pins, then separately rebuilt the assigned
pin-to-net index. It now reads both from `NetlistPinEvidenceIndex` through the
`function_or_net_assignment_pin_keys` and `net_assignments` fields. Electrical-
type-only pins remain excluded from unexpected mapped-pin findings, while
component pin-number inventory remains an independent exact-two-pin check.
The evidence record is a derived view of the admitted netlist; it does not
replace or broaden the authored midpoint requirement.

The CAN termination behavior, source-index, peer-index, and architecture
selection passed 80 tests, including a type-only pin control; native KiCad
tests were excluded. Ruff check and format, Linux and Windows project Pyright
(zero diagnostics), Rumdl, and scoped `git diff --check` passed. No exact
native KiCad lane was run.

Endpoint, driver, DNP, component identity, bias-path, bootstrap topology, and
candidate reporting rules remain in their current owners. The focused control
input, bootstrap, bias-path, array, hosted-CI, determinism, CLI/MCP parity,
shared-index, and architecture selection passed 74 tests; the separate
CLI/MCP parity test passed as well. Thirteen native or slow cases were
deselected. Ruff check/format and targeted Pyright passed with zero
diagnostics. No exact native KiCad lane ran.

## Shared native pin assignments in power checks (2026-11-08)

`component_power_rating_checks` and `power_connectivity_checks` previously
rebuilt the same case-folded pin-to-exact-net set from `NetlistContract.nets`.
Both now read `netlist_pin_net_index` from the canonical
`netlist_pin_assignments` owner. Their component identity, inventory,
population, endpoint, and expected-net checks remain in their existing power
services. The read-only index preserves exact net spelling and set-valued
ambiguity while removing duplicate source-indexing logic.

Ruff check and formatting passed, and targeted Pyright reported zero
diagnostics. The behavioral test suites were not run in this slice; no native
KiCad lane ran.

## Shared native pin assignments in component voltage ratings (2026-11-08)

`component_voltage_rating_checks` now uses the same case-folded
`netlist_pin_net_index` for native pin-to-net assignment lookup. The source
index also supplies the netlist-derived known-pin keys, while the authored
rating's expected net strings remain exact. Component identity, population,
footprint, part-ID, inventory, voltage-margin, and report decisions stay in
the rating service.

The focused voltage-rating behavior and shared pin-index selection passed 40
tests together with the component peer-power route tests. The separate
component-rating CLI/MCP parity suite passed three tests against public
`KiCAD-Test` revision `ed89536f0dbbcb013145af2994fef41b2250143e`. Targeted
Pyright reported zero diagnostics. No exact native KiCad lane ran.

## Canonical pin assignments in authored membership views (2026-11-08)

`net_pin_membership` previously rebuilt the case-folded pin-to-exact-net set
from `NetlistContract.nets`. It now reads `netlist_pin_net_index` from the
shared `netlist_pin_assignments` owner. This centralizes only assigned pin
identity and exact native net names; the view still reads
`unconnected_nets` separately and discovers undeclared pins from the exact
selected net. Ambiguous assignment, unconnected status, and exact net-name
comparison semantics remain in the membership service. No public report shape
or source-evidence contract changed.

Ruff check and formatting passed, and targeted Pyright reported zero
diagnostics. The behavior test suites were not run in this slice; no exact
native KiCad lane ran.

### Membership-route validation follow-up (2026-11-08)

The authored membership index route was subsequently exercised with its
connectivity, grounding, and power-tree consumers. The combined selection
passed 58 tests, including the exact/case-folded pin-index contract and
selected CLI/MCP parity cases against public `KiCAD-Test` revision
`ed89536f0dbbcb013145af2994fef41b2250143e`. Ruff check/format, project-aware
Pyright, and `git diff --check` passed. No exact native KiCad lane ran. The
older statement above records the initial slice; this follow-up is the current
validation state.

## SA-01 route — USB-C VBUS checks use the canonical pin-net index

The VBUS path and port-side capacitance checks now derive their read-only,
case-folded `NetlistPinNetIndex` from the shared
`netlist_pin_assignments` service rather than building local pin-to-net sets.
Each service keeps its existing source-specific component, pin-inventory,
capacitance, and path decisions. Case variants of the same pin on one exact
net still collapse; assignments to distinct exact nets remain ambiguous.

The regression selection covers both VBUS checks with duplicate case-variant
pin occurrences, and an architecture guard keeps both checks on the typed
index owner. No report shape or public API changed, and no native KiCad lane is
needed for this in-memory projection.

The VBUS behavior, architecture, and canonical pin-assignment selection
passed 27 tests. Ruff check/format, targeted Pyright, Rumdl, and scoped
`git diff --check` passed.

## Shared native known-pin and assignment evidence

Nine component, connector, power, and protocol services repeated the same
case-folded pin-presence projection from component pin numbers, pin functions,
and assigned net pins. `netlist_pin_evidence_index` now owns that projection and
returns it with the existing read-only pin-to-net index in
`NetlistPinEvidenceIndex`. This lets an unconnected inventoried pin, a
function-only pin, and an assigned-only pin retain their prior presence
semantics while consumers share one normalization path.

The record keeps electrical-type keys in the typed
`electrical_types_by_pin_key` map, so the original `known_pin_keys` contract
remains unchanged. Its `all_reported_pin_keys` view combines component pin
inventory, pin functions, electrical types, and assigned net pins for consumers
whose presence contract accepts any of those sources. Control-input and
test-access checks now use this same record for assignments, electrical types,
and presence. Protocol checks that require exact-spelling membership remain
separate. Assignment and electrical-type keys stay case-folded, native net
names stay exact, and service-owned component, function, inventory, and policy
checks remain in place. No report schema or electrical rule changed.

The focused assignment, component-rating, connector-rating, digital-peer,
MOSFET, power, RS-485, serial, and SPI behavior and architecture selection
passed 132 tests. Ruff check and format, targeted Pyright, Rumdl, and scoped
`git diff --check` passed. This projection-only route did not run an exact
native KiCad lane; the full suite was not run.

The follow-up control-input and test-access route passed 71 tests and 15
subtests across the assignment-index, behavior, and architecture selections.
The architecture guard now requires both services to consume the typed
evidence index instead of rebuilding pin presence from raw net maps.

## SA-01 route — exact pin assignment consumers share one index

`complementary_signal_gaps` and `_i2c_bus_pin_assignments` each rebuilt an
exact-spelling pin-to-net set from `NetlistContract.nets`. Both now use
`netlist_exact_pin_net_index`, keeping native pin spelling and exact net names
at the shared source projection. Pair-role grouping, unique-assignment
requirements, DNP handling, and protocol-specific findings remain owned by
their existing services. The read-only shared index also prevents either
consumer from mutating its source projection.

The focused regression selection covers the exact index contract, both
consumer routes, and complementary-pair and I2C behavior. No report shape or
rule semantics change, and no exact native KiCad lane is needed for this
in-memory route. The selection passed 103 tests. Ruff check and format,
project-configured Pyright, Rumdl, and scoped `git diff --check` passed; Pyright
reported zero diagnostics.

## SA-01 route — connector coverage uses the canonical exact pin index

`connector_coverage.evaluate` and
`source_matched_connector_pin_evidence` both rebuilt exact-spelling
pin-to-net sets from the native netlist. They now use
`netlist_exact_pin_net_index` for connector evidence assembly and freshness
comparison. Exact component-pin identity, exact native net names, mapped-pin
equality checks, and ambiguity retention remain intact; authored interface
review, pin inventories, and coverage state decisions stay in the connector
coverage owner.

The focused route selection covers connector inventory and mapped-pin
behavior plus the shared-index architecture guard. No report or schema change
is part of this projection route. The selection passed 119 tests, and the
connector coverage CLI/MCP parity case passed separately. Ruff check/format,
targeted Pyright, Rumdl, and scoped `git diff --check` passed; Pyright reported
zero diagnostics. No exact native KiCad lane was needed.

## SA-01 route — CAN, SPI, and USB polarity checks share exact pin assignments

The CAN, SPI-data, and USB-data label-polarity candidates each rebuilt an
exact-spelling pin-to-net set. They now use `netlist_exact_pin_net_index`,
which retains exact native pin and net names and exposes multi-net ambiguity.
CAN and USB still inspect the native net-to-pin tuple when suppressing a
same-symbol complementary short; neither builds a second reverse set. Pin
function recognition, DNP handling, role matching, typed source evidence, and
candidate reporting remain in their existing protocol owners.

The focused behavior and architecture selection exercises reversed labels,
matching and neutral labels, unassigned and multiply assigned pins, DNP
components, and same-symbol shorts. It requires no native KiCad lane or public
report change. The behavior, typed-evidence, architecture, and canonical-index
selection passed 57 tests; the USB peer crossing selection passed eight more.
Ruff check/format, targeted Pyright, Rumdl, and scoped `git diff --check`
passed. Pyright reported zero diagnostics. No CLI or MCP surface changed.

## SA-01 route — external protection uses shared pin assignments

External-protection review rebuilt a case-folded pin-to-net set directly from
the native netlist. It now uses `netlist_pin_net_index`, retaining case-folded
pin identity, exact native net names, and multi-net ambiguity while keeping
connector/device contract checks and coverage statuses in the protection
service. No report or public surface changed. Focused protection behavior,
contract, canonical-index, and architecture checks passed 54 tests. Ruff
check/format, targeted Pyright (zero diagnostics), Rumdl, and scoped
`git diff --check` passed. No native KiCad lane was needed.

## SA-01 route — Ethernet label checks reuse net membership

The Ethernet data-label and management-label checks each rebuilt a local
net-to-pin set. The data-label check now reads the exact native net entry
directly. Management-label short suppression intentionally groups case-only
net-name variants, so it now uses a read-only
`NetlistCasefoldedNetPinIndex` from `netlist_pin_assignments`. Role recognition,
DNP handling, exact pin-to-net assignments, and typed candidate evidence stay
in their current owners. A regression preserves the case-folded short
suppression behavior. The behavior, architecture, and index selection passed
48 tests; Ruff check/format, targeted Pyright (zero diagnostics), Rumdl, and
scoped `git diff --check` passed. No native KiCad lane or CLI/MCP surface
changed.

## SA-01 route — IC decoupling reuses assigned capacitor nets

IC power-decoupling review already built the shared case-folded pin-to-net
index for uniquely assigned IC power-input pins, then rescanned the native
netlist to collect capacitor nets. Capacitor reference grouping now reuses
that index, preserving case-folded component-pin identity and exact native net
names. Pin-function classification continues to read native net membership
directly. DNP, connector-scope, return recognition, and fitted-capacitor
decisions remain in the decoupling service. A case-variant capacitor-pin
regression protects the route. The behavior, typed-index, and architecture
selection passed 59 tests; Ruff check/format and targeted Pyright (zero
diagnostics) passed. No native KiCad lane or CLI/MCP surface changed.

## SA-01 route — I2C voltage coverage shares one case-folded pin index

I2C pull-up voltage coverage built a local case-folded pin-to-net map, then
called responder classification, which built the same projection again. The
coverage owner now builds `NetlistPinNetIndex` through
`netlist_pin_net_index` and passes it to `unmapped_i2c_responders`. The
responder service keeps its existing two-argument call form and builds the
canonical index itself when no projection is supplied.

The route keeps case-folded pin identity, exact native net strings, and
multi-net assignment visibility. Unique responder assignment checks, exact
voltage-map coverage, source-bound check status, pull-up recognition, and DNP
handling remain in their current owners. A case-folded native endpoint
regression and architecture guards cover the shared route. No report shape,
rule, CLI/MCP surface, or native KiCad behavior changed.

## SA-01 route — I2C voltage compatibility shares one native pin index

`i2c_pullup_checks` now lazily creates the canonical `NetlistPinNetIndex` when
the first voltage-compatibility requirement is present and passes that same
projection to each SDA/SCL compatibility check. This removes the per-line
native netlist rescan while avoiding index construction when the authored
contract has no voltage-compatibility checks. The evaluator still compares
case-folded pin and net identity and retains exact native net spellings for
diagnostics. Requirement checks, dispositions, report fields, and CLI/MCP
surfaces are unchanged.

The focused behavior and architecture selection passed 48 tests, and the I2C
parity suite passed four tests against the separate public template checkout.
Project-configured Pyright reported zero diagnostics; Ruff check/format,
Rumdl, and scoped `git diff --check` passed. No native KiCad lane was needed.

## SA-01 route — I2C capacitance scope shares the native pin index

The I2C capacitance-scope check rebuilt a case-folded pin-to-exact-net map
while the parent contract check also needed that same assignment index for
voltage compatibility. `i2c_pullup_checks` now lazily builds one
`NetlistPinNetIndex` when either authored scope requires it and passes that
same typed projection into the capacitance and voltage-compatibility owners.
The capacitance service still scans native net membership to discover fitted
capacitors on the authored line; it no longer reconstructs pin assignments
while doing so.

Case-folded pin identity, exact native net values, multi-net ambiguity,
capacitor discovery, DNP handling, and source-bound scope decisions stay
unchanged. No report fields, CLI/MCP surfaces, or module ownership changed.

The focused I2C behavior and pin-index architecture selection passed 66 tests.
Project-configured Pyright, Ruff check/format, Rumdl, and scoped
`git diff --check` passed. No native KiCad lane was needed.

## SA-01 follow-up — shared TX-output review uses the canonical pin index

The shared CAN/serial TX-output grouping predicate rebuilt a case-folded
pin-to-net set from `NetlistContract.nets`. It now reads the typed
`NetlistPinNetIndex` from `netlist_pin_net_index`. Pin keys remain
case-insensitive, exact native net names and set-valued ambiguity remain
visible, and duplicate same-net assignments still collapse. Role recognition,
component and DNP eligibility, pin-inventory checks, native electrical-type
handling, and candidate assembly remain in their existing owners.

The focused CAN/serial behavior and canonical-index architecture selection
passed. Ruff, targeted Pyright, Rumdl, and scoped `git diff --check` passed.
No report shape, CLI/MCP surface, module owner, or file layout changed; no
native KiCad lane was required.

## SA-01 follow-up — LED topology uses the canonical pin index

LED topology had a private bidirectional assignment wrapper. Its
case-folded pin-to-exact-net projection now comes from
`netlist_pin_net_index`; reverse membership for rail-function recognition is
read directly from the exact native net in `NetlistContract`. This removes
both the duplicate pin-assignment construction and the copied net-to-pin map.
Pin-key case folding, exact native net names, set-valued ambiguity, and
read-only assignment behavior remain intact. LED role, DNP, output-type,
rail, visible-resistor, and candidate decisions stay in the LED owner.

The LED behavior, canonical-index, and architecture selection passed 48 tests.
Ruff, formatting, targeted Pyright (zero diagnostics), Rumdl, and scoped
`git diff --check` passed. All ten Alphus profile counts match the preceding
scan, with no finding in the changed LED or regression files. No rule, schema,
CLI/MCP surface, or module boundary changed; no native KiCad lane was needed.

## SA-01 follow-up — test-access endpoint lookup uses the shared pin index

`evaluate_test_access_checks` previously rebuilt a case-folded pin-to-exact-net
set for endpoint assignment. It now uses `netlist_pin_net_index`, preserving
case-insensitive pin lookup, exact observed net names, and ambiguous
multi-net assignments. The separate `known_pins` inventory remains in the
test-access owner because it also includes pins present only in
`pin_electrical_types`; that evidence is outside the shared assignment index's
contract. A regression checks case-folded endpoint matching and rejects a pin
assigned to two exact nets. No report, CLI/MCP surface, or module boundary
changed.

## SA-01 follow-up — named-rail evidence uses shared pin assignments

`assigned_named_rail_ic_pins` and
`named_rail_pin_evidence_matches_source` previously built or rescanned local
pin-to-net membership. Both now use `netlist_pin_net_index`. The route keeps
case-folded pin identity, exact native net strings, and set-valued ambiguity,
so a candidate still requires exactly one assignment to its recorded rail.
Fitted-reference, DNP, symbol-function, complete-inventory, and rail-role
revalidation stay in the named-rail evidence owner. The shared service feeds
the existing protocol predicates without changing their report fields or
public surfaces.

## SA-01 follow-up — two-pin candidates share the source assignment index

`two_pin_components_on_same_net` and
`two_pin_component_is_current` now read pin assignments through
`netlist_pin_net_index`, removing the scanner's local pin-to-net set. Each
component pin must still have exactly one assignment, and the two exact native
net names must match. DNP and supported-symbol filtering, complete pin
inventory, authored role binding, retained source identity, and candidate
projection remain in the two-pin component owner.

## SA-01 follow-up — connector no-return coverage uses exact assignments

`connectors_without_connected_return` previously reconstructed a local
exact-spelling pin-to-net-set map while classifying connected connector pins.
It now reads the immutable `NetlistExactPinNetIndex` from
`netlist_exact_pin_net_index` and iterates those exact native pin keys.
Duplicate occurrences on one native net still collapse, assignments to
multiple exact nets remain visible, and the final evidence keeps sorted native
net names. Connector eligibility, DNP state, shield and return recognition,
mapped-role interpretation, and report assembly remain connector-owned.

## SA-01 follow-up — serial participant scans reuse one assignment index

`directly_linked_serial_peers` and `unmapped_serial_peers` now read pin
assignments through the typed `NetlistPinNetIndex`. Case-folded pin lookup,
exact native net values, and set-valued ambiguity remain unchanged. The
serial-reference coordinator passes its existing index into native-link
discovery, avoiding a second projection while channel-label discovery and
reference-domain matching use that same named record. Direct callers can omit
the optional index and retain the default behavior. Label-based discovery still
traverses native nets to identify UART/USART labels and connector membership;
role, channel, DNP, and candidate decisions remain in the serial owners.

The focused serial-reference and pin-index architecture selection passed 65
tests and confirms one index build per coordinator scan while preserving
direct-call behavior. Ruff check/format, targeted Pyright, Rumdl, and scoped
`git diff --check` passed; Pyright reported zero diagnostics. All ten pinned
Alphus v0.0.2 profile severity totals and rule/path/line/severity identity
multisets match the preceding scan, with no finding on a changed Python path.
The profile re-scan used a stable 2,890-file inventory. No report or public
surface changed; no native KiCad lane was needed.

The focused serial behavior and assignment-index architecture selection
passed 63 tests. Ruff check/format, targeted Pyright, and scoped
`git diff --check` passed. All ten pinned Alphus v0.0.2 profile totals and
finding identity multisets match the preceding route. No gate changed, and no
native KiCad lane was needed.

## SA-03 follow-up — netlist source identities are immutable after admission (2026-11-12)

`ContractCoachReport` and the typed electrical netlist admission were frozen
models, but their nested source-hash mappings could still be mutated after
validation. The report now copies and freezes its source inventory and command
index. Both observed and unavailable netlist evidence copy and freeze the
expected source inventory as well. The existing path-inventory serializer
keeps these mappings as ordinary JSON objects with the same fields and values.

This protects the in-memory evidence decision from later mutation of either
the producer's input mapping or the admitted source inventory. It does not act
as a filesystem lock; project inspection still performs the source freshness
checks around native capture and report assembly.

## PCB return and test-access routing

`ElectricalPcbReturnEvaluationRequest` and
`ElectricalTestAccessEvaluationRequest` use explicit discriminated requirement
aliases. Their validators check `mode` and evidence `state` before evaluating
requested work. Pending and not-applicable requirements remain distinct from
required work; required native evidence remains distinct across not-requested,
unavailable, and observed states. The coordinator retains report ordering and
delegates the underlying checks to the return-path and test-access owners.

The test-access route uses the authored `mode` discriminator at each boundary.
An omitted section or `mode="pending"` is reported as pending test-access
review; `mode="not_applicable"` remains explicit and does not request a
netlist. Only `mode="required"` activates schematic checks and its nested PCB
accessibility stage. A pending nested stage is reported separately as
`test_access.pcb_accessibility`, while a not-applicable stage stays distinct
from a required PCB review.

Retained electrical-contract evaluation and native-evidence replay now use
those same top-level and nested discriminators. This keeps run planning,
retained artifact validation, and the pending-section summary aligned without
changing report fields or check ordering. A focused regression covers omitted,
pending, not-applicable, and required states at both levels.

## SA-03 follow-up — retain authored requirements in chart receipts

Chart export verifies the saved `requirements.json` against the analysis
artifact map, then records that exact digest and the grounding and power modes
in `ElectricalChartSourceRequirements`. Only a `required` mode creates its CSV;
pending and not-applicable remain distinct in the saved chart report and CLI
text. The review overview re-reads the stable requirements bytes, matches their
digest to the source analysis receipt, and verifies the recorded modes against
the parsed contract. Old chart receipts without this field remain readable as
legacy records.

Chart and AC-comparison report hashes use the shared
`SerializedPathDigestInventory`. `ElectricalChartsReport.artifacts_sha256`
lists generated chart files and freezes the output map at construction. Each
`AcComparisonRun.input_sha256` carries that run's saved analysis input digests;
the baseline and candidate maps remain separate. `AcComparisonReport`
`artifacts_sha256` lists the comparison CSVs, requirements copies, and page;
the service freezes the replacement map passed through
`model_copy(update=...)`. Existing path-keyed JSON and schema versions stay
unchanged. These inventories identify retained evidence; they do not claim
physical validation.

The state, retained-evidence, and surface-parity selection passed 27 tests and
15 subtests. Ruff, targeted Pyright, Rumdl, and scoped `git diff --check`
passed. The full pinned Alphus profile run found no new runtime-type,
Python-style, or test-quality diagnostics in this route. The focused native
and retained replay checks used synthetic evidence; no exact native KiCad lane
ran.

## Project verification reuses its electrical configuration capture (2026-11-15)

Electrical-depth project verification now passes the already captured
`ProjectConfigurationSources` into `electrical_runner.analyze_request`. The
portable, native, design-lint, and electrical stages therefore use the same
configuration identity; the electrical operation no longer recaptures the
project configuration between stages. Existing currentness checks around the
verification run remain in place.

## SA-03 follow-up — bind retained replay to receipt directory and argv (2026-11-15 23:26 UTC)

`electrical_artifact_access.require_electrical_report_directory` owns the
check that a report's `run_directory` identifies the directory holding its
artifacts. Retained-evidence admission, chart export, AC comparison, and
offline view loading call the shared helper so a hash-valid report cannot
redirect consumers to a different receipt directory.

The typed simulator evidence validates exact command shapes at the fresh and
retained boundaries. A version probe must be `(<executable>, "--version")`;
each case must be `(<same executable>, "-n", "-b", <authored case deck path>)`.
Fresh aggregate validation and retained replay enforce that the probe and all
executed cases use one executable. Replay binds the deck path to the case
directory in the admitted receipt and compares its captured bytes with the
deck derived from current authored inputs. The report schema and case/check
ordering are unchanged.

Regression coverage rejects altered version arguments, altered case flags, a
mismatched case executable, and a report path naming a different receipt. The
focused simulation, artifact-access, admission, chart, and AC suites passed 43
tests using the clean public template checkout at
`ed89536f0dbbcb013145af2994fef41b2250143e`. Ruff check/format, configured
production Pyright, and `git diff --check` passed. Full CI and exact native
KiCad were not run.

The post-change Alphus v0.0.2 scan completed all twelve profiles over a stable
3,099-file inventory. It found no new runtime-type or Python-style diagnostic
identity and no opaque-mapping finding. Counts remain 51 runtime-type errors,
240 Python-style errors, 51 architecture warnings, one input-contract warning,
26 complexity warnings, three module-size warnings, and six informational
source-test-coverage records. No new complaint or gate was opened. Receipts:
`build/alphus-v0.0.2/electrical-replay-invocation-contract-resniff-20261115T2326Z/`.

## SA-03 follow-up — recheck report identity last (2026-11-15 23:39 UTC)

Retained closeout now verifies configuration currency, native netlist identity,
current authored inputs, and report-listed artifact hashes before checking the
release-referenced report digest. This places the report digest recheck after
the work most likely to expose a concurrent report change. The initial report
receipt is still captured and matched to its reference during admission.

A regression mutates the report after closeout's artifact inventory pass and
confirms the final digest check rejects it. The electrical evidence and
closeout architecture selection passed 14 tests. Ruff check/format,
production Pyright, and `git diff --check` passed. The post-change Alphus scan
found no new diagnostic identity. Its stable 3,099-file scope and counts are
recorded at
`build/alphus-v0.0.2/electrical-report-final-closeout-resniff-20261115T2339Z/`.

## SA-03 follow-up — recheck source identities after artifact inventory (2026-11-16 00:02 UTC)

Retained closeout now brackets the report-listed artifact inventory with
`verify_retained_electrical_source_identities`. The typed check covers the
captured project configuration, optional native netlist summary/export, and
current authored electrical input hashes. Closeout then verifies the
release-referenced report digest last. This catches a late source change made
during the artifact sweep while keeping each identity comparison in its
existing source owner.

The regressions mutate the captured toolchain catalog, a native netlist under
a required grounding contract, and the authored startup deck during closeout.
All 17 focused tests passed; Ruff, production Pyright, and diff check passed.
All twelve Alphus profiles ran over a stable 3,099-file inventory without a
new non-architecture diagnostic identity or architecture family. No new gate
or complaint was opened. Receipts are under
`build/alphus-v0.0.2/electrical-source-closeout-final-barrier-resniff-20261115T2358Z/`.

## SA-03 follow-up — make report receipt identity portable across restores (2026-11-16 03:23 UTC)

Electrical reports keep `run_directory` as the capture-time absolute path used
for local navigation and now also record the receipt directory relative to the
project repository. `require_electrical_report_directory` resolves the
repository-relative identity against the active checkout root, then checks it
against the receipt directory requested by the consumer. Reports created
before this field existed retain the legacy absolute-path behavior and fail
closed when restored to a different checkout location.

A regression restores the same report and receipt beneath a second repository
root and confirms the directory identity still matches; a report naming a
different receipt is rejected. The electrical artifact-access and release
selection passed four tests, and the related electrical replay, chart, AC,
model, I2C parity, and artifact-access selection passed 50 tests plus eight
subtests. Ruff check/format, targeted Pyright, and `git diff --check` passed.
Full CI and exact native KiCad were not run.

## SA-01 / SA-03 — share authored schematic-netlist demand (2026-11-16 04:05 UTC)

`ElectricalAnalysisContract.requires_schematic_netlist` owns the decision to
request schematic netlist evidence. Fresh analysis in `electrical_runner` and
retained replay in `electrical_evidence_contract_checks` use this same derived
policy. It is true when an authored netlist-backed section is `required`;
omitted, pending, and not-applicable sections do not request capture. PCB
return-path-only and simulator-only requirements stay on their own evidence
routes and do not trigger a schematic netlist capture.

The targeted architecture/model/state selection passed 19 tests. Electrical
runner, netlist-evidence, and bus-evaluation tests passed 32 tests and six
subtests. Configured production Pyright reported zero diagnostics; Ruff check
and format passed. The v0.0.2 Alphus re-scan retained all finding identities
on a stable 3,100-file inventory; current upstream `main` adds no selector to
the pin. See [Alphus quality gates](ALPHUS_QUALITY_GATES.md) for the corrected
v0.0.3 `test-layout` catalog comparison. Full CI and exact native KiCad were
not run.

## SA-03 — publish electrical views after freshness verification (2026-11-16 13:08 UTC)

Grounding, connectivity, power-tree, and PCB return-path views use the shared
`source_bound_receipt_publication.staged_source_bound_receipt` boundary. The
selected evidence is captured before rendering; all generated HTML and JSON
are written beneath a private staging directory on the final receipt's
filesystem. The typed view model records the final receipt path rather than the
staging path. After render and view-specific source checks, the publication
context re-verifies `ElectricalViewEvidence`, then atomically renames the
staging directory to the final path. If evidence changed or rendering failed,
both staging and the reserved empty receipt are removed.

This closes the prior failure mode where a freshness error could leave
partially rendered output at a path that looked publishable. The schema and
consumer path are unchanged. A regression mutates retained netlist evidence
during HTML generation and proves that publication fails with no leftover
receipt. The focused view and architecture selection passed 45 tests with one
skip; Ruff check/format and project-aware Pyright passed. Full CI and exact
native KiCad were not run.

## SA-03 follow-up — extend source-bound publication to review overview (2026-11-16 13:35 UTC)

Review overview builds `ReviewOverviewFreshnessEvidence` from the captured
`ProjectConfigurationSources`, the frozen source inventory in `ReviewContext`,
and a tuple of selected receipt assessments. The evidence owner verifies the
configuration capture, current project sources, and every selected assessment
before rendering and again after writes. `ReviewOverviewReport` records the
final output directory while HTML and JSON are written under the shared
`StagedReceiptDirectory.staging_directory`. Only a successful final evidence
check triggers the atomic rename. If rendering, serialization, or evidence
verification fails, the shared publisher removes the stage and reserved
receipt path. No serialized field or CLI/MCP surface changed.

## SA-01 / SA-03 — explicit pin-assignment contracts in consistency checks (2026-12-08)

`electrical_contract_consistency.py` now represents exact assignments with
frozen `ExactPinNetAssignment` and `AuthoredPinNetAssignment` records. Optional
power-source alternatives use `OptionalSourceGroupNetAssignment`, keeping the
source group and target net named together. The case-folded indexes returned
to comparison code are read-only mappings. Mutable scratch construction stays
inside the owner, and the rating-index builder consumes an immutable tuple of
source rows before returning its mapping.

This keeps authored grounding, power, component-rating, connector-contact, and
MOSFET requirements distinct while the consistency owner rejects impossible
combinations. It replaces positional tuple access without changing the
contract schema, conflict decisions, or policy meaning. The
`electrical_contract_consistency.py` source/test route now includes the
architecture assertions in `tests/test_electrical_contract_consistency_architecture.py`.

The consistency, adjacent rating, source-map, and gate-catalog selection
passed 154 tests. Ruff check and format passed; project-aware Pyright reported
zero diagnostics across 1,570 files. The implementation remains in its
behavior owner; no file split was made to satisfy a line target.
