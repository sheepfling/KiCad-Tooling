# Fabrication plated drill review

The native release export can optionally compare plated through-drill locations
in KiCad's IPC-D-356 netlist and Excellon drill output. This narrow deterministic
check is intended to surface a missing or unexpected plated drill hit in the
files generated for the same committed board source.

Enable it in the project's `project.json` under `release_exports`:

```json
{
  "release_exports": {
    "gerber_layers": ["F.Cu", "B.Cu", "Edge.Cuts"],
    "fabrication_drill_review": true
  }
}
```

The export adds `fabrication/board.d356` when needed and records a typed
`fabrication_drill_review` result in `exports.json`. The comparison is opt-in,
uses absolute coordinates, and is validated against native KiCad 10.0.0 and
10.0.5 output. It matches plated IPC record `317` locations to hits in Excellon
files with KiCad's `Plated,...,PTH` file-function header. Coordinate matching
uses a 5,000 nm tolerance to account for IPC-D-356's 0.0001 inch coordinate
rounding. Non-plated drill files do not enter this comparison.

`MATCHED` means all supported plated drill locations correspond within that
tolerance. `REVIEW` identifies a missing or unexpected location, unsupported
coordinates, or missing evidence. The result stays review-only and does not
change the export status. KiCad artifact hashes and source identity are retained
with the report, and later release verification reruns the same comparison from
those hashed outputs. Release readiness carries `REVIEW` results as non-blocking
`review_candidates`, so a clean export does not hide them from the release
summary.

Projects selecting an assembly variant remain `REVIEW`: KiCad 10's IPC-D-356
export command does not accept the assembly-variant option used by the Gerber
exporter, so the checker does not compare those potentially different
populations.

This check does not rebuild copper geometry. It cannot identify copper opens,
shorts, missing pad copper, plane-fill problems, mirrors/origin errors shared by
both outputs, or incorrect schematic intent. Plot-origin exports, routed slots,
unrecognized output records, unsupported KiCad versions, and empty comparisons
remain `REVIEW`. A `MATCHED` result is not electrical approval or a fabrication
quality certificate.

The regression suite uses only small tooling-owned synthetic text fixtures. The
native lane regenerates the IPC-D-356 and plated drill outputs from a tooling-
owned synthetic board in the exact pinned KiCad 10.0.0 and 10.0.5 images, then
checks repeatability, intact control behavior, and a drill-hit omission fault.
