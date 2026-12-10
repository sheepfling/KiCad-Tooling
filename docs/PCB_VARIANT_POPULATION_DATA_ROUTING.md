# Named PCB variant population data route

This route follows project-declared schematic variants through exact native
KiCad exports into PCB inventory review. It distinguishes a completed
no-variants inspection from a variant check that policy did not request.

## Route and owners

| Stage                  | Owner                                                                                                                                | Data and meaning                                                                                                                                                                            |
| ---------------------- | ------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Policy selection       | `design_lint_pcb_component_inventory_scan.scan_pcb_component_inventory`                                                              | Named-variant capture runs only when population, value, or required-fitted-reference review is enabled. Inventory and board-only checks do not request it by themselves.                    |
| Source admission       | `pcb_variant_population_capture.capture_variant_population`                                                                          | Rechecks the declared source hash inventory and binds the project, schematic, board, project-authored variant names, pinned image, and selected KiCad version.                              |
| Native command adapter | `pcb_variant_native_command.run_variant_native_command`                                                                              | Runs the probe and KiCad CLI exports in the pinned image, with read-only project sources and a contained output mount.                                                                      |
| Native presence probe  | `pcb_variant_presence_probe.capture_variant_presence_probe` via `pcb_variant_probe.py.in`                                            | The copied probe and request record exact board/project hashes. The response is parsed from stable bytes. Native presence must match all variants; a default-board fallback is rejected.    |
| Variant exports        | `capture_variant_population`, `capture_native_netlist_observation`, `read_pcb_variant_position_export`, and `position_exports_match` | For each variant, parse the netlist from captured bytes and retain identities for the netlist, all/fitted position exports, and command reports.                                            |
| Output freshness       | `pcb_variant_capture_freshness.verify_variant_capture_outputs`                                                                       | Rechecks probe, request, presence snapshot, command reports, netlists, and position exports before coverage can become `COMPLETE`.                                                          |
| Coverage assembly      | `PcbVariantPopulationCoverage`, `PcbVariantNetlistReceipt`, `PcbVariantPositionArtifact`, and `PcbVariantPopulationCapture`          | `COMPLETE` exposes parsed source rows only when netlist, position, and command-report identities match their evidence and remain current. Incomplete capture exposes no comparison sources. |
| Evaluation             | `pcb_component_inventory.evaluate_component_inventory_coverage`                                                                      | Named-variant comparisons consume sources only for `COMPLETE` coverage. A blocked capture produces an unavailable-evidence finding; partial exports cannot support a positive comparison.   |
| Candidate projection   | `design_lint_pcb_component_inventory_candidates.pcb_component_inventory_candidates`                                                  | Review candidates retain coverage provenance and distinguish unavailable named-variant evidence from an observed population mismatch.                                                       |

## Status contract

| Status           | Exact meaning                                                                                                                                              | Evidence use                                                                                            |
| ---------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| `DISABLED`       | Policy did not request named-variant capture, or the report has no capture result.                                                                         | No named-variant evidence is consumed.                                                                  |
| `NOT_APPLICABLE` | Capture ran, source hashes were stable, and the project declared no named variants.                                                                        | No variant exports exist or are expected.                                                               |
| `COMPLETE`       | Every declared variant was present on the board and every required native export was parsed and source-bound.                                              | Complete variant sources may feed population, value, and authored fitted-reference comparisons.         |
| `BLOCKED`        | A source, native command, declared variant, export, or identity check failed. The report includes an issue and may retain completed per-variant artifacts. | Partial artifacts are diagnostic evidence only; the evaluator does not treat them as complete coverage. |

The `PcbVariantPopulationCoverage` default is `DISABLED`. The capture owner
sets `NOT_APPLICABLE` only after inspecting the authored project and finding no
variants. A blocked result may include evidence rows for variants completed
before a later failure, but `PcbVariantPopulationCapture` has no parsed source
rows unless coverage is `COMPLETE`.

## Freshness and authority

The capture compares the full project source hash inventory before and after
native work. Its coverage binds the `.kicad_pro`, `.kicad_sch`, and
`.kicad_pcb` hashes, selected image, KiCad version, probe, request, and probe
command. `pcb_variant_presence_probe` owns that probe stage and returns the
parsed snapshot with a partial receipt when the command or response is blocked.
The snapshot is parsed from the same stable bytes used to compute its digest.
Schema v15 serializes the presence snapshot path and digest; a complete v15
variant receipt binds its project, schematic, and selected-board hashes to the
report's source inventory. Schema v13/v14 reports remain readable without the
v15 snapshot requirement. Each variant's `NativeNetlistObservation` parses the
exact captured netlist bytes. Its `PcbVariantNetlistReceipt` and serialized evidence row share
that capture's path and digest. The all/fitted position exports expose typed
`PcbVariantPositionArtifact` identities and are reread against their captured
digests before `COMPLETE`. A changed export yields `BLOCKED` and no parsed
comparison sources. Value comparison is supported only for the exact KiCad
version recognized by `supports_named_variant_pcb_values`; other versions
leave value evidence explicitly unavailable. Before constructing `COMPLETE`,
the freshness owner checks the probe source, request, presence snapshot, probe
command report, and all per-variant netlist/all-position/fitted-position
command reports against their captured digests. A missing, symlinked, or
changed artifact blocks capture and exposes no parsed comparison sources.

Capture artifacts are written under ignored `build/` output as native work
proceeds. A blocked capture can leave diagnostic artifacts there. The
coverage report names only artifacts whose identities were captured; an
incomplete output directory is not a complete receipt or a claim of coverage.
The comparison remains CAD evidence about authored variant data, not observed
physical assembly, manufacturing readiness, or approval.

## Verification boundary

Synthetic component-inventory regressions cover the disabled/no-variant state
distinction, netlist and position-export mutation after parsing, probe source,
request and presence-snapshot mutation before completion, command-report
mutation after capture, receipt-to-evidence identity, and blocked-versus-
complete candidate behavior. The native fixture lane is
required to establish behavior against the exact KiCad image; this route
document alone does not certify a physical board.
