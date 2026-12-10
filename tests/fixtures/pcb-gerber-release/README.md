# Synthetic KiCad release artifacts

These outputs were generated from the tooling-owned
`tests/fixtures/pcb-export-connectivity/nettie-synthetic.kicad_pcb` using
the pinned KiCad 10.0.5 image recorded in `docs/DESIGN_LINT_COHORT_TRIALS.md`.
They contain no project customer or proprietary board data.

- `nettie-synthetic-F_Cu.gbr` and `nettie-synthetic-B_Cu.gbr` are positive
  X2 copper exports with layer functions from the synthetic two-layer board.
- The two `.drl` files are the separate plated and non-plated Excellon outputs.
- `board.d356` is the matching IPC-D-356 export.

These files exercise source identity and release-artifact binding. They are not
manufacturing acceptance evidence.
