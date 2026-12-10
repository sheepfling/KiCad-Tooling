# Product feature backlog

This is the proposed product-facing backlog for KiCad Team Tooling. It covers
engineering workflows, visualization, data exchange, and review; it is separate
from the [design-lint backlog](DESIGN_LINT_BACKLOG.md), which owns individual
electrical rules, and the [architecture backlog](ARCHITECTURE_BACKLOG.md), which
owns the extension path and structural work.

The order below is a recommendation, not a committed schedule or an approval of
any engineering decision. Priorities and scope can change with user feedback.
`P1` is the next useful product increment, `P2` builds on those workflows, and
`P3` needs additional inputs or a narrower user case. `Proposed` means the
listed increment is not implemented. `Partial` means the named foundation exists
but the remaining work is not complete. `Done` means the documented first slice
and done criteria have focused coverage; later enhancements can still be added.
This inventory reflects the working
checkout on 2026-11-11, including uncommitted work; it does not claim a release.

## Ordered opportunities

| ID   | Priority | Status   | Capability                                | First user outcome                                                     |
| ---- | -------- | -------- | ----------------------------------------- | ---------------------------------------------------------------------- |
| F-01 | P1       | Done     | Project review overview                   | Find relevant evidence and see what is missing or stale.               |
| F-02 | P1       | Done     | Schematic and PCB findings explorer       | Locate more findings on the correct drawing and sheet.                 |
| F-03 | P1       | Done     | Measured time-series import and plots     | Inspect a retained measurement alongside its units and provenance.     |
| F-04 | P1       | Done     | BOM-to-design cross-probing               | Select a component and find its supported schematic or board location. |
| F-05 | P2       | Done     | BOM, variant, and revision comparison     | Explain added, removed, changed, and unresolved parts.                 |
| F-06 | P2       | Done     | Interactive 3D board review               | Rotate and inspect a retained board model offline.                     |
| F-07 | P2       | Done     | Mechanical assembly review                | Compare explicitly positioned board and enclosure models.              |
| F-08 | P2       | Done     | Power, grounding, and connectivity views  | Explore authored relationships and observed nets together.             |
| F-09 | P2       | Done     | Product and harness views                 | Explore assemblies, interfaces, and variant-specific connections.      |
| F-10 | P2       | Done     | Verification and release history          | Compare evidence and readiness across revisions.                       |
| F-11 | P2       | Done     | Import and onboarding review              | Resolve dependencies and missing metadata before adoption.             |
| F-12 | P3       | Done     | Thermal, signal, and physical-test review | Review explicit measurements or models against authored limits.        |
| F-13 | P3       | Done     | Review notes and handoff                  | Carry source-bound review observations between collaborators.          |
| F-14 | P3       | Done     | Supplier and cost analysis                | Compare dated, explicitly sourced offers and quantities.               |

## P1 — Connect evidence to the work

### F-01 — Project review overview

**Foundation:** The working checkout now has an offline, explicit-receipt
[overview](REVIEW_OVERVIEW.md) with source and artifact freshness, drawing and
report links, and CLI/MCP parity. New parts receipts now bind their HTML, text,
and CSV outputs to the saved report through a hash manifest; older parts
receipts still show unknown output freshness. New verification receipts with a
captured input inventory bind the saved summary to checkout inputs and top-level
stage files; receipts without the manifest retain unknown freshness.

**First slice:** Generate one local page for a selected project that links to
chosen schematic/PCB, findings, parts, 3D, simulation, and verification
receipts. Show each item's source revision or hashes, status, and whether it is
missing, stale, unavailable, or of unknown freshness. Start with explicit receipt
selection; do not guess that the most recently written artifact is current.

**Done when:** The same typed service backs CLI and MCP, works with configured
project layouts, and tests cover mixed revisions, missing receipts, changed
artifacts, and projects that do not have every evidence type. The overview does
not turn a set of links into a release or electrical approval.

### F-02 — Expand the findings explorer

**Foundation:** The working checkout has an offline
[findings explorer](FINDINGS_VIEW.md) with zoom, filtering, linked findings,
source-bound PCB DRC markers, supported root schematic geometry markers, and
root-sheet ERC markers calibrated on KiCad 10.0.0, 10.0.5, and 10.0.6. KiCad
10.0.6 also supports repeated child-sheet markers with exact source-instance
and SVG title binding. Repeated child sheets on 10.0.0 and 10.0.5, ERC for
other versions, schematic parity, ambiguous sheets, and other unsupported
locations are retained without guessed placement.

**First slice:** Add exact sheet-instance selection and mapping for hierarchical
schematics, then support ERC markers only after the native coordinate conversion
is demonstrated for each selected KiCad version. Preserve every finding when
the sheet, location, or transformation cannot be verified.

**Done when:** Fault/control fixtures include reused child sheets, missing and
ambiguous locations, and exact-version native SVG/report comparisons; CLI and
MCP return equivalent evidence and dispositions. Keep current limitations
visible until each specific mapping is supported.

**Current slice:** ERC items from exact KiCad 10.0.0, 10.0.5, and 10.0.6
reports map to a uniquely verified root-sheet drawing when the source,
coordinate unit, sheet path, drawing frame, and source hash all match. KiCad
10.0.6 additionally maps UUID-bound repeated child sheets. Native fault/control
tests check the 100:1 report-to-SVG conversion; saved-receipt and CLI/MCP tests
retain unmapped wrong-sheet findings.

### F-03 — Measured time-series import and plots

**Foundation:** [Waveform charts](WAVEFORM_CHARTS.md) render retained ngspice
transient and AC data with offline trace selection, linked cursors, zoom, and
an explicit two-run AC comparison. They do not import generic measurements.

**First slice:** Import a bounded local CSV with an explicitly selected time
column, channel columns, units, and source identity; produce an offline plot
and full-precision data receipt. Require the user to specify how time is
interpreted; surface invalid, missing, non-finite, or unordered samples.

**Done when:** A retained source hash, column/unit mapping, and import errors
are reviewable; CLI and MCP use the same service; synthetic timestamp, unit,
large-file, and malformed-input cases are covered. Do not infer acceptance
limits or claim that a simulated trace is a physical measurement. Interactive
overlays and cross-run alignment can follow the single-file slice.

**Current slice:** `measured-series` imports one project-owned CSV into an
ignored `build/measured-series/` receipt. It retains original bytes, the source
hash, explicit mappings, full-precision normalized data, static PNG/SVG plots,
and any validation error. `measured-comparison` now overlays two explicit saved
receipts with absolute or elapsed time alignment, exact unit matching, source
freshness, retained full CSVs, show/hide controls, and hover values from a
bounded extrema-preserving display. Optional V-14 linear interpolation aligns
the union of original sample times inside the common window when the caller
selects a positive maximum bracket gap. It never extrapolates, labels gap-excluded
points, retains both source grids, and writes a separate descriptive difference
plot/CSV; per-run acceptance still checks exact original samples. The optional
voltage-envelope comparison
joins those receipts to exact per-run capture contexts and one shared authored
requirement, applies existing exact-sample checks, and shows results only when
scope, units, and conditions match. Interpolation remains display-only.

### F-04 — Cross-probe BOM and design

**Foundation:** Parts preparation has a searchable checklist, grouped quantities,
findings, and a review BOM. It does not select a matching board location.
Exact source-bound location discovery builds on F-02's drawing review work.

**Current slice:** [BOM cross-probing](CROSS_PROBE.md) joins explicit, matching
parts and findings-view receipts into a searchable offline component table with
reversible front-board and verified sheet-instance markers. It retains exact source
coordinates for multi-unit and hierarchical symbols and keeps duplicate, DNP,
excluded, unplaced, unsupported, and back-side cases visible. The selected
receipts have no common variant identity, so variant parity remains unknown.
When a findings view includes complete named variant evidence, the cross-probe
can also select an authored variant and show retained schematic and PCB
population beside the parts plan. It suppresses board markers for references
not fitted in that selected variant, reports population differences, and lists
PCB-only references. The parts receipt still has no variant identity.
Exact KiCad 10.0.6 sheet bindings support reused child drawings; missing or
ambiguous bindings retain source coordinates without a marker.

**First slice:** From a source-matched parts review, select a unique fitted
reference and navigate to its supported board or schematic location; allow the
reverse navigation where exact identity is available. Keep duplicate,
unplaced, excluded, and unsupported references visible without assigning an
ambiguous location.

**Done when:** Matched and unmatched references, DNP/exclusion, multi-unit or
hierarchical symbols, changed source, and differing variants have focused
tests. A part match is a navigation aid, not approval of the part or footprint.

## P2 — Compare and connect engineering views

### F-05 — BOM, variant, and revision comparison

**First slice:** Compare two explicitly selected, source-bound parts or product
BOM snapshots. Show reference, part identity/revision, population, and quantity
changes, with separate unresolved and excluded rows. Existing variant BOM
generation remains the input rather than a second variant model.

**Done when:** The comparison rejects or clearly labels incompatible project,
variant, or source scopes; tests cover added/removed parts, changed identities,
DNP, duplicate references, and quantity changes. It does not approve substitutes.

**Current slice:** [BOM comparison](BOM_COMPARISON.md) compares two explicit
source-bound parts receipts, with reference and grouped quantity changes and
separate DNP, excluded, and unresolved rows. Parts receipts do not record a
variant identity, so that scope remains labeled unknown. The same guide now
documents a separate comparison of two authored variants in one indexed product
revision. It retains their product visual reviews, compares included, omitted,
and unresolved instance paths, and uses the canonical product BOM rows for
grouped quantity differences. An explicit
[product revision comparison](PRODUCT_REVISION_BOM.md) now reads two saved product
views with retained product and catalog bytes, compares instance paths and
canonical grouped quantities across source revisions, and labels each side
against the live checkout. Legacy views without a retained catalog keep
instance differences but have no quantity projection. An explicit
[native board-variant comparison](BOARD_VARIANT_COMPARISON.md) also compares
two named populations captured from one source-bound design-lint receipt,
including reference state and fitted per-board quantity changes. It keeps
unresolved fitted references separate and does not invent catalog revisions.
F-04 can inspect either selected variant against a parts plan and drawings.

### F-06 — Interactive 3D board review

**Foundation:** The current [3D workflow](3D_VIEWS.md) produces named images,
STEP, GLB, and an offline gallery.

**Current slice:** A retained, structurally valid, self-contained GLB now gets
a hash-bound offline viewer snapshot with rotation, pan, zoom, fit, orientation
buttons, keyboard access, model-coverage notes, source hashes, and links back to
the original exports. Missing or corrupt GLBs are excluded; GLBs with external
resources stay downloadable without an offline viewer. A representative small
board fixture and failure cases are covered by focused tests. An opt-in real
browser check opens that GLB offline and exercises the view, zoom, and keyboard
controls. `KiCAD-Test@ed89536` now passes native CLI/MCP acceptance for all
three registered PCB examples: controller uses pinned KiCad 10.0.0, while
Arduino UNO and Raspberry Pi use 10.0.5. The retained GLBs from the controller
and Arduino receipts open in Chrome with the same controls. The CLI/MCP receipts for
each board agree on source, toolchain, and model inventory. In each pair, the
GLB scene and geometry buffers and timestamp-normalized STEP body match. Each
output retains its own exact hashes because generated
timestamps and some rendered text pixels vary between independent runs. Across
all three boards, eight footprints lack component models, so these are bare-PCB
previews with model coverage `REVIEW`.

**First slice:** Open the retained, hash-checked GLB in a local offline viewer
with rotate, pan, zoom, fit, and orientation controls. Report missing models
and retain links to the original exports and their source identity.

**Done when:** A small representative board, missing/corrupt GLB, and missing
models are exercised; the viewer has keyboard-accessible controls and no
unreviewed runtime network dependency. The view does not establish physical fit.

### F-07 — Mechanical assembly review

**Depends on:** F-06 and a project-owned model/placement contract.

**Current slice:** [Mechanical assembly review](ASSEMBLY_REVIEW.md) joins an
explicit current board 3D receipt with a project-owned, hash-bound enclosure
GLB and named-frame rigid placement. One offline viewer shows both models in
declared millimeters or meters, with visibility and camera controls. Missing,
stale, unsupported, or unplaced enclosure geometry yields an incomplete
board-only review. The view does not calculate interference or clearance;
an opt-in real-browser check exercises a meter-scale enclosure panel alongside
the board and its visibility control. Representative native enclosure fit remains
open.

**First slice:** Display an explicitly selected enclosure or adjacent assembly
with the board using declared units, coordinate frames, placement transforms,
and source hashes. Make unknown placement or absent models visible.

**Done when:** Unit/transform mismatches and stale or incomplete geometry are
rejected or reported; a known interference and a clear control are tested for
any supported interference calculation. The report states which geometry and
clearances were assessed and does not certify mechanical fit.

### F-08 — Power, grounding, and connectivity views

**First slice:** Render a bounded graph or table for one selected net or one
authored power/ground relationship, connecting explicit project intent with
source-bound observed pins and components. Show missing or unreviewed links.

**Done when:** Tests cover ambiguous labels, separate grounds, unconnected pins,
stale native evidence, and incomplete project maps. Do not derive required
power topology or common grounds solely from signal names.

**Current slice:** [Grounding view](GROUNDING_VIEW.md) compares one exact
authored ground domain with retained, hash-bound native netlist membership.
Missing evidence stays unreviewed; ambiguous, different, unconnected, and
undeclared pins are separated. [Power-tree view](POWER_TREE_VIEW.md) now places
one authored source-group → rail → load map beside exact observed pin membership
and optional authored current-budget checks. It marks the saved analysis source
as current, stale, unknown, or unavailable against the selected checkout.
An exact [connectivity view](CONNECTIVITY_VIEW.md) adds one bounded component
hop around a selected net, retaining ambiguous pins, unconnected terminals,
and other observed net labels without inferring a conductive path. The
whole-design [connectivity atlas](CONNECTIVITY_ATLAS.md) makes every connected
and unconnected pin searchable from one current native netlist, while preserving
component membership without implying conduction between its pins. The
[PCB return-path view](PCB_RETURN_PATH_VIEW.md) adds a layer-aware view for one
explicitly authored return domain, with native tracks, via spans, filled-island
contours, and separate open copper groups. [Power-tree view](POWER_TREE_VIEW.md)
now also overlays exact native copper groups for an authored power rail when
the same electrical receipt retains a source-bound PCB snapshot. The power-tree
rail projection still has synthetic CLI/MCP controls only; the current public
template checkout has no authored power-rail endpoint map, so representative
project acceptance is still open. The power-tree and return-path views do not
assess current capacity or manufactured continuity.

### F-09 — Product, assembly, and harness views

**Current slice:** [Product visual review](PRODUCT_VISUAL.md) renders one
selected variant's expanded hierarchy, authored relation cards, interface
endpoints, canonical harness schedule, and optionally selected, source-bound
board pad/net observations. Omitted instances, unresolved references, missing
receipts, stale evidence, and external terminals remain visible. Net names stay
scoped to their own board; a selected-variant trace now follows authored
electrical relations through shared terminal IDs. Observed product-level wiring
remains future work (V-19).

**First slice:** Visualize one product variant's authored assembly hierarchy and
interface or harness connections, using the existing product view and harness
schedule outputs. Include endpoint identities and unresolved references.

**Done when:** Variants, omitted components, broken references, and cross-project
source identities have tests; the view distinguishes authored relationships
from observed wiring and retains links to the underlying records.

### F-10 — Verification and release history

**Depends on:** F-01's explicit receipt and freshness model.

**Current slice:** [Verification history](VERIFICATION_HISTORY.md) compares
two explicitly chosen saved project overviews, retaining source and manifest
hashes, selected receipt integrity, individual native check and verification
stage states, findings fingerprints, and optional declared release artifacts.
It marks each snapshot against the current checkout separately from its
capture-time freshness. A missing findings receipt cannot create a false
resolved finding. New verification receipts carry checkout input and stage-file
hashes for the overview; historical receipts without those hashes remain
unknown. History rechecks a captured verification manifest and its outputs
before showing stage deltas. A new saved
[release readiness view](RELEASE_READINESS_VIEW.md) captures computed policy
issues with manifest, checkout, and declared-file hashes. History can compare
two explicitly selected readiness receipts and mark changed inputs stale.
The offline [verification timeline](VERIFICATION_TIMELINE.md) now displays two
or more explicitly ordered snapshots and adjacent evidence, stage, finding,
artifact, and readiness changes. Git ancestry is labeled only when the selected
checkout proves it for both source commits; dates and approval are never
inferred.

**First slice:** Compare two explicitly chosen revision snapshots and show
changes in checks, findings, source, and available release artifacts. Keep
`NOT_RUN`, missing, stale, failed, and passed states distinct.

**Done when:** Cross-revision and missing-evidence cases are reproducible,
fingerprint changes are explained, and a comparison cannot imply that a
historical check applies to the current revision. Packaging and approval
remain separate operations.

### F-11 — Import and onboarding review

**Current slice:** [Import review](IMPORT_REVIEW.md) turns the existing dry-run
import and diagnostics into an offline file, CAD dependency, toolchain, and
action view. A saved preview can guard a later explicit import; changed source
or repository configuration stops the copy. Native toolchain asset presence and
independent electrical expectations still require their own project-owned
review and checks.

**First slice:** Extend the existing scan/import preview to summarize one
design's source files, library/model dependencies, declared toolchain, missing
inputs, and review actions before an explicit import. Show unsupported formats
and unresolved paths rather than silently repairing them.

**Done when:** A representative supported import, missing dependencies,
conflicting IDs, nonportable paths, and a source change between preview and
apply are tested. Project source and project-owned expectations remain under
the project repository's control.

## P3 — Extend review to additional evidence and handoffs

### F-12 — Thermal, signal, and physical-test review

**Depends on:** F-03 for measured series and project-authored requirements.

**Current slice:** `physical-voltage` compares every retained sample of one
saved voltage channel against an optional project-authored envelope. It plots
the series and applicable bounds, shows capture and requirement conditions,
and distinguishes missing limits, mismatches, unsupported types, and stale
inputs. See [physical voltage review](PHYSICAL_VOLTAGE.md). The source-bound
[thermal review](THERMAL_REVIEW.md) also compares one measured temperature
channel against exact `degC` limits and matching conditions. Generic high-frequency
contracts already bind design and model hashes, frequency, rise time, waveform
voltage checks, and authored threshold-delay checks. High-frequency chart pages
also show the exact contract basis, reference frequency, and rise time from the
requirements file whose hash they retain. Interactive transient charts
also show the retained trigger and target vectors with authored threshold guides
over each search interval, labeled by role, edge direction, and selected
occurrence. Each case chart lists its exact bound design-source and model-input
paths and hashes alongside the requirements and waveform hashes, and reports
their `CURRENT`/`CHANGED`/`MISSING`/`UNAVAILABLE` state at chart export. It does
not recompute saved delay status. Interactive trace controls identify each
exact authored simulator expression. However, no project contract in the current
public template checkout selects a high-frequency case. The similarly named
`passive-signal-reference` is a schematic-only training fixture: its drawing
requires a separate controlled contract for source pinout/voltage limits and
receiver/load details, and its native expectations include `simulation_model_issue`.
It has no physical PCB or bound simulation case, so it is not V-11 evidence. The
only high-frequency model is the explicitly synthetic 50-ohm/10-pF RC template,
with no PCB parasitic extraction; it is not signal-integrity acceptance evidence.
V-11 remains partial until a
project owner supplies a representative signal/model and the decision contract:
signal and observation point, source/load/stimulus and operating conditions,
edge polarity and reference, voltage and timing thresholds/windows, units, and
the intended modeled-versus-measured evidence boundary. Joining exact power
sequence endpoints to those vectors is a separate follow-on (V-18).

**First slice:** Select one concrete measurement or model type and display its
data, units, conditions, source, and explicitly authored limits. Report absent
requirements and unsupported coverage as such.

**Done when:** Unit/condition mismatches, missing limits, stale inputs, and a
failing measurement are tested against a valid control. Expand to additional
domains only when representative inputs and a defined review decision exist.

### F-13 — Source-bound review notes and handoff

**Current slice:** `review-handoff` selects two saved overview revisions and
exact finding fingerprints, then packages hash-verified overview and findings
receipts, available drawings, source identity, and project-owned attributed
notes. It marks missing evidence, outdated note scope, and conflicting
assessments without editing the notes. See [review handoff](REVIEW_HANDOFF.md).

**First slice:** Export a portable review packet containing selected findings,
evidence links, source identity, and clearly attributed reviewer notes. Make a
note's scope and any stale fingerprint visible when reopened.

**Done when:** Two revisions, missing evidence, and conflicting or outdated
notes are tested. Keep writing reviewed decisions to project-owned records an
explicit operation; a note is not an electrical or release approval.

### F-14 — Supplier and cost analysis

**Current slice:** `supplier-analysis` compares two explicit saved sourcing
snapshots for one source-bound parts receipt. It shows offer age, catalog
validation, currency, quantity breaks, packaging-adjusted quantities,
unavailable prices, and unresolved BOM references without currency conversion
or supplier access. See [supplier analysis](SUPPLIER_ANALYSIS.md).

**First slice:** Compare explicitly selected, dated supplier snapshots for a
reviewed BOM with currency, quantity breaks, packaging, and unavailable fields
shown. Reuse existing parts and sourcing records.

**Done when:** Tests cover stale offers, mixed currencies, packaging minimums,
missing prices, and unresolved part identities. No live availability, order,
substitution, or purchasing approval is implied.

## Follow-on visualization backlog

The `Done` rows above cover their documented first slices. These follow-on
increments need their own source contract and tests before their views can
claim coverage. V-01 and V-03 have exact native fixture controls; acceptance
of any user's design remains project-specific.

Fresh parity audit across the V-11, V-12, and V-14 workflows plus adjacent
findings, product, 3D, assembly-clearance, and public-surface regressions passed
86 tests with Chrome enabled and no skips. This validates reusable mechanics;
it does not close the project-input prerequisites below.

| ID   | Priority | Depends on | Next review outcome                                                                                                                                                                                                                                           | Evidence needed to finish                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| ---- | -------- | ---------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| V-01 | P1       | F-04/F-05  | Done: [variant parts review](VARIANT_PARTS_REVIEW.md) links one BOM to design drawings.                                                                                                                                                                       | Native 10.0.5 fitted/DNP controls and synthetic different-variant, identity, stale-evidence, and CLI/MCP controls passed.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| V-02 | P1       | F-07       | Done: [assembly clearance](ASSEMBLY_CLEARANCE.md) reports authored box margins, mesh surface gap, and conservative board containment in closed enclosure material. Physical fit remains uncertified.                                                          | Synthetic intersection, separation, low-gap, unassessed, solid-material, hollow-cavity, open, inconsistent-orientation, self-intersection, and ambiguous-winding controls passed; CLI/MCP report and viewer parity passed. Project-owned fixture `KiCAD-Test-assembly-clearance@714bad9` passed native 10.0.0 end-to-end export with model coverage READY and clear-shell/filled-solid outcomes. `fit_certified=false` remains explicit.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| V-03 | P1       | F-02       | Done: [ERC markers](FINDINGS_VIEW.md) cover verified root sheets on KiCad 10.0.0, 10.0.5, and 10.0.6, plus UUID-bound repeated child sheets on 10.0.6.                                                                                                        | Exact root-sheet native fault/control exports passed for all three versions; repeated-child fault/control exports passed on 10.0.6. Unsupported and ambiguous sheets remain unmapped.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| V-04 | P2       | F-03/F-12  | Done: compare two measured runs against one authored voltage envelope under matching capture conditions.                                                                                                                                                      | Exact source, capture, and requirement hashes; explicit absolute/elapsed alignment; exact-sample limits; mismatch, stale, passing, and failing cases; CLI/MCP HTML parity.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           |
| V-05 | P2       | F-08       | Done: [PCB return-path view](PCB_RETURN_PATH_VIEW.md) draws one explicit return domain over retained native copper.                                                                                                                                           | Source-bound report, requirement, board, probe, command, and snapshot hashes; layer/zone/via identity; synthetic connected/open/stale/unreviewed controls and CLI/MCP parity passed. Rendered native fixture views for all 15 cases on KiCad 10.0.0 and 10.0.5; checked current evidence and saved HTML hashes.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| V-06 | P2       | F-09       | Done: [product visual](PRODUCT_VISUAL.md) maps selected-variant harness endpoints to exact board-local pads.                                                                                                                                                  | Cross-project equal-label, variant, broken-reference, ambiguity, stale, and missing-pad controls plus CLI/MCP parity passed. `KiCAD-Test@ed89536` passed native 10.0.5 acceptance for both boards; CLI/MCP reports and HTML match, UNO J1.1=`/D13_STATUS`, J1.2=`/GND`, and cable terminals remain `EXTERNAL`. `analysis_status=NOT_CONFIGURED`; no electrical approval or product continuity is implied.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| V-07 | P2       | F-10       | Done: [verification timeline](VERIFICATION_TIMELINE.md) shows explicitly ordered saved review points and adjacent evidence/readiness transitions.                                                                                                             | Synthetic two- and three-point cases, Git-proven and unknown ancestry, stale/missing stage handling, readiness deltas, and CLI/MCP HTML and typed-report parity passed.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| V-08 | P3       | F-12       | Done: [thermal review](THERMAL_REVIEW.md) compares one retained temperature channel against matching authored conditions and `degC` limits. Signal-integrity review remains separate.                                                                         | Synthetic pass/fail, inclusive-bound, missing-limit, unsupported-kind, unit/condition mismatch, stale-source, and CLI/MCP HTML and typed-report parity cases passed.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 |
| V-09 | P3       | F-14       | Done: [supplier offer timeline](SUPPLIER_TIMELINE.md) shows ordered currency-scoped histories across three or more saved snapshots.                                                                                                                           | Three-point and gap cases, separate currencies, package-adjusted quantities, stale/future dates, source freshness, retained hashes, and CLI/MCP HTML and typed-report parity passed.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 |
| V-10 | P2       | F-03       | Done: interactive time and AC charts show comparable authored limit guides and exact saved measurement/coverage checks.                                                                                                                                       | Guides clip to the authored window and zoom range; peak-to-peak and derived complex magnitudes omit absolute guides; saved and absent checks are visible; CLI/MCP HTML artifacts match.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| V-11 | P3       | F-12/V-10  | Partial: source-bound high-frequency cases and interactive transient charts show authored basis, reference frequency and rise time, each trace's exact expression, saved waveforms and checks, retained trigger/target vectors, and labeled threshold guides. | Generic checks bind exact design/model inputs and simulator version. Chart export verifies retained waveform and requirements hashes, classifies inputs as current, changed, missing, or unavailable, and shows saved results plus authored high-frequency context. Fresh validation: chart/delay/browser tests 27 passed with Chrome enabled; CLI/MCP chart/suite parity 1 passed, 2 deselected; Ruff, Pyright, Rumdl, and diff checks passed. The chart fixtures label synthetic models `SYNTHETIC EXAMPLE ONLY`, and HTML regressions require that basis to survive CLI/MCP rendering. These exercises are synthetic mechanics only. At `KiCAD-Test@ed89536`, no project contract authors a high-frequency case; the template RC is synthetic and has no PCB parasitics. Project acceptance needs the signal, stimulus/conditions, edge/reference, threshold/window, and evidence-boundary decisions listed under F-12. Eye diagrams, jitter, S-parameters, crosstalk, and compliance claims remain out of scope. |
| V-12 | P2       | F-08/V-05  | Partial: [power-tree view](POWER_TREE_VIEW.md) joins authored rail endpoints to exact native PCB pads and captured copper groups when the same receipt contains a current source-bound snapshot.                                                              | Synthetic connected, open, stale, missing-snapshot, wrong-net, DNP, footprint, and CLI/MCP report/HTML parity controls passed. Chrome also verified desktop three-column and mobile single-column layouts, a scrollable copper table, no page overflow, and no network requests from the synthetic source-bound fixture. `KiCAD-Test@ed89536` contains no authored `power_connectivity` endpoint map, so representative project acceptance remains open until the project supplies one. Exact reference/pad lookup is unique; schematic membership can still be ambiguous. Do not infer topology from names or claim current capacity or manufactured continuity.                                                                                                                                                                                                                                                                                                                                                    |
| V-13 | P2       | F-09/V-06  | Done: [product visual review](PRODUCT_VISUAL.md) traces all reachable authored electrical branches for one selected variant.                                                                                                                                  | Included branches preserve direction and relation IDs, highlight the matching harness row, and link selected board observations with project-scoped nets. Omitted, non-electrical, unresolved, stale, missing, ambiguous, and external cases remain visible without inferred traversal or continuity. Variant omission and native two-board receipt controls plus CLI/MCP typed-report and HTML parity passed.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| V-14 | P3       | F-03/V-04  | Partial: `measured-comparison` adds a linear candidate-minus-baseline layer on the union of both runs' sample times, with an explicit maximum gap, hover cursor, and keyboard stepping through bounded displayed points.                                      | Synthetic mechanics cover irregular grids, exact/interpolated values, maximum-gap exclusions, no extrapolation, a gap-broken difference plot, pointer and keyboard inspection in Chrome, and CLI/MCP report/HTML parity. Fresh focused validation: 17 measured comparison/interpolation/acceptance and CLI/MCP parity tests passed with Chrome enabled. The full precision source grids remain retained; exact-sample voltage acceptance is unchanged. `KiCAD-Test@ed89536` contains no project-owned measured-run pair, so acceptance needs one; interpolated values remain descriptive only.                                                                                                                                                                                                                                                                                                                                                                                                                       |
| V-15 | P2       | F-07/V-02  | Planned: accept assembly clearance against a representative project-owned board/enclosure CAD model and reviewed placement/free-space requirements.                                                                                                           | Generic authored boxes, native model coverage, and board/enclosure mesh comparison already exist. The current native fixture demonstrates the workflow but is not representative hardware acceptance. `KiCAD-Test@ed89536` contains no STEP/STP, GLB/GLTF, 3MF, or WRL assembly model; acceptance needs reviewed board/enclosure CAD and placement/free-space requirements. Require hash-bound placement, clear/interference controls, and CLI/MCP parity; report only modeled geometry assessed and keep `fit_certified=false`.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     |
| V-16 | P3       | F-02/V-03  | Planned: adopt schematic finding placement on an additional exact KiCad release through a project's toolchain policy.                                                                                                                                         | Native root-sheet fault/control coverage exists for 10.0.0, 10.0.5, and 10.0.6; repeated-child coverage exists on 10.0.6. `KiCAD-Test@ed89536` selects toolchains 10.0.0 and 10.0.5 only. Remaining work is project adoption with an approved 10.0.6 image digest and source/sheet identity acceptance. Keep unsupported hierarchy cases unmapped.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   |
| V-17 | P2       | F-08       | Done: [connectivity atlas](CONNECTIVITY_ATLAS.md) searches every exact connected and unconnected pin membership from one current native netlist.                                                                                                              | The focused suite passed 7 tests, including Chrome search and connected/unconnected/DNP filters, malformed reference and size-bound controls, stale-source and changed-netlist rejection, and CLI/MCP report and HTML parity. The `KiCAD-Test@ed89536` controller receipt passed on KiCad 10.0.0 (2 nets, 4 pins) with identical CLI/MCP reports and HTML. A separate `arduino-uno-status-led` native receipt records source commit `7582cfc2`, has source hashes matching the current checkout, and passed the same CLI/MCP check on KiCad 10.0.5 (3 nets, 6 pins). The atlas records membership only and infers no conduction, power topology, external wiring, PCB copper continuity, or approval.                                                                                                                                                                                                                                                                                                                |
| V-18 | P2       | F-12/V-10  | Planned: [power-sequence timing view](ELECTRICAL_TRANSIENT_TIMING.md) aligns mapped stage-output and power-good traces with dependency-delay checks on one authored transient case.                                                                           | `power_sequence_map` currently validates schematic endpoints and topology; transient delay checks independently use authored simulator expressions and thresholds. Before implementation, a project owner must define exact stage-to-vector identity, operating conditions, rail-ready and power-good thresholds/windows, and the modeled-versus-measured boundary. Acceptance needs a representative project map and source/model-bound transient run, plus missing/ambiguous mapping, stale-input, failing, valid-control, and CLI/MCP parity coverage. Never infer simulator vectors from names or claim PCB or physical startup approval.                                                                                                                                                                                                                                                                                                                                                                        |
| V-19 | P3       | F-09/V-13  | Planned: compare authored product/harness branches with explicit project-owned observations of assembled inter-board or cable connections.                                                                                                                    | [Product visual review](PRODUCT_VISUAL.md) traces authored electrical relations and can link board-local native netlist observations; those do not observe wiring across boards or cables. A project owner must define a source-bound physical-continuity capture contract mapping product/variant and harness terminals to an observation, with fixture or instrument, method, conditions, limits, and provenance. Acceptance needs representative product-owned observations, unknown/missing/ambiguous and failing controls, and CLI/MCP parity. Never promote authored harness intent or separate board net names into observed continuity.                                                                                                                                                                                                                                                                                                                                                                      |
| V-20 | P2       | F-06       | Planned: render reviewed component models for the selected populated board variant in the offline project viewer.                                                                                                                                             | Model inventory and assignment workflows already expose missing and unresolved assets. Project acceptance needs owner-approved, source-bound model assets and reference-to-model assignments for a populated variant, with license/source provenance, supported orientations, and missing/stale/ambiguous controls. Exercise the real viewer and CLI/MCP receipts through the pinned native toolchain. Read-only inventory found no assigned models across all three registered PCB examples (controller: 2 footprints; Arduino UNO: 3; Raspberry Pi: 3). The accepted Arduino preview contains board geometry and graphics only. This increment does not certify fit or collision clearance.                                                                                                                                                                                                                                                                                                                        |

## Acceptance sequence for open visualization rows

The generic implementations can use synthetic regression fixtures, but project
acceptance needs the following project-owned inputs. A read-only audit of the
clean `KiCAD-Test@ed89536` checkout found no high-frequency project case, no
`power_connectivity` or `power_sequence_map`, no measured-run CSV/TSV pair, no
board/enclosure exchange model, and no product-level continuity capture. Its
toolchain catalog selects KiCad 10.0.0 and 10.0.5. The system-wiring schematic
is explicitly a communication blockout, not electrical or physical connection
evidence.

1. **V-11 — signal-integrity review:** the generic source/model-bound chart
   slice is implemented, but project acceptance remains open. Supply a representative
   reviewed model or measured capture plus the decision contract in F-12: signal
   and observation point, source/load/stimulus and conditions, edge and reference,
   voltage/timing thresholds and windows, units, and the modeled-versus-measured
   boundary. Keep the synthetic template RC out of acceptance evidence.
2. **V-20 — populated board models:** provide owner-approved model assets and exact source-bound
   assignments for the selected board population, including provenance, orientation, and
   supported-variant decisions. All three registered PCB examples lack model assignments (eight
   footprints total: controller, Arduino UNO, and Raspberry Pi). The accepted viewer preview
   contains only the PCB and authored graphics.
3. **V-12 and V-15 — P2 project inputs:** author the `power_connectivity`
   endpoint map and provide reviewed board/enclosure CAD with placement and
   free-space requirements. Then validate the existing native copper and
   clearance views against those project records.
4. **V-18 — sequence timing contract:** define an exact stage-endpoint-to-vector
   mapping and authored rail-ready/power-good thresholds under one reviewed
   operating condition. Then join it to a source/model-bound transient receipt;
   schematic map topology alone does not describe startup timing.
5. **V-14 and V-16 — P3 project inputs:** provide a measured-run pair with
   channel/time mappings and conditions for V-14; for V-16, adopt the additional
   KiCad release through the project toolchain policy with its image digest and
   source/sheet acceptance evidence.
6. **V-19 — observed product wiring:** define and supply product/variant-scoped
   physical continuity or equivalent reviewed connection observations with
   terminal identity, fixture/instrument, conditions, and provenance. Existing
   board-local netlist snapshots and authored harness relations cannot satisfy
   this prerequisite.

## Shared delivery criteria

Every feature should identify its user decision, owned service, source and
tool identity, supported and missing coverage, and project-owned inputs.
Where both CLI and MCP expose it, they should call the same typed service and
have a parity test or a documented exception. Use separate synthetic fixtures
for fault and valid-control cases; add exact-native tests when correctness
depends on a KiCad export. Keep generated receipts under ignored `build/`
directories and validate representative workflows in a separate project
checkout. Any live editor integration, hosted sharing, supplier submission, or
other external side effect requires its own explicit design and permissions.
