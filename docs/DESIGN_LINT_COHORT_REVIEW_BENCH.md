# Cohort review: kicad-review-bench

**Reviewed:** 2026-12-07. This is a read-only source review of the public
[README](https://github.com/haiha-ux/kicad-review-bench), its
[fault injector](https://github.com/haiha-ux/kicad-review-bench/blob/main/inject.py),
and the repository's declared
[MIT license](https://github.com/haiha-ux/kicad-review-bench/blob/main/LICENSE). No candidate
package was installed, and no board source was copied into this repository.
These source links use the mutable default branch; an immutable commit was not
resolved during this review, so this is not a pinned runtime trial.

## What the candidate contributes

The project combines KiCad ERC/DRC and schematic-to-board parity with a small
set of PCB-side rules. Its benchmark injects one synthetic mutation into a
copied `.kicad_pcb` using a deterministic `(project, fault, instance)` seed,
then checks whether a new finding identifies the affected part or net or falls
within 3 mm of the mutation.

The README reports 118 injected faults over 14 boards from 11 repositories;
four boards belong to one design family. It reports 91/118 detected by its
custom rules, 101/118 by KiCad, and 114/118 by either. The README explicitly
limits these numbers: mutations are chosen to exercise each target rule, are
applied to the PCB while the schematic is left unchanged, and do not estimate
real-world defect prevalence. The unmodified-board triage was performed by the
tool author without project-owner intent or all datasheets; its 100% precision
figure follows fixes made on those same boards and is not a held-out result.

## Local overlap and disposition

The candidate checks map to existing local coverage:

| Candidate check                               | Existing local coverage                                                                                                                                         | Disposition                                                                                                                                                                                                         |
| --------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Decoupling presence and distance              | LINT-020 placement and LINT-046 presence prompts                                                                                                                | Keep project-authored distance limits; do not adopt a generic 6 mm threshold.                                                                                                                                       |
| Open power inputs and disconnected board nets | Native ERC/DRC, connector/component pin checks, and source-bound PCB connectivity evidence                                                                      | No unique detection established.                                                                                                                                                                                    |
| Narrow power traces                           | LINT-021 project-authored minimum-width requirements                                                                                                            | Do not infer a universal current from a rail name; the candidate's default 1 A is explicitly an assumption.                                                                                                         |
| USB pair skew                                 | LINT-022 pair requirements and native DRC coverage                                                                                                              | Existing checks require an authored pair and bounds.                                                                                                                                                                |
| Crystal load capacitors                       | LINT-035 mapped crystal-network requirements                                                                                                                    | Existing contract is exact and project-authored.                                                                                                                                                                    |
| Reset, enable, and boot bias                  | LINT-017 control-input bias review                                                                                                                              | Existing prompt uses source-bound pins and a project-authored requirement.                                                                                                                                          |
| Mounting holes and fiducials                  | LINT-129 flags unmatched board-only footprint references, including extra mounting-hole references; it does not count required features or detect missing ones. | Consider an authored assembly-feature count/identity requirement only when a project declares applicability and expected features. The candidate's informational warnings do not establish a universal requirement. |

No candidate detector showed a distinct local finding in this source review.
The useful idea is the fault-injection measurement method, not wholesale rule
adoption. A future trial should select one fault class that is not already
covered, retain its unmodified control, and report native-tool findings
separately from heuristic findings. Any external boards must remain in ignored
`build/` receipts or temporary storage; this note does not add a corpus or a
runtime dependency.
