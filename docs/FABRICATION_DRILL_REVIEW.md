# Fabrication drill review

The native release export can optionally compare plated and non-plated drill
locations in KiCad's IPC-D-356 netlist and Excellon drill output. This narrow
deterministic check is intended to surface missing or unexpected drill hits and
tool-size differences in files generated for the same committed board source.

Enable it in the project's `project.json` under `release_exports`:

```json
{
  "release_exports": {
    "gerber_layers": ["F.Cu", "B.Cu", "Edge.Cuts"],
    "fabrication_drill_review": true
  }
}
```

The export adds `fabrication/board.d356` when needed and records a typed `fabrication_drill_review`
result in `exports.json`. The comparison is opt-in, uses absolute coordinates, and is validated
against native KiCad 10.0.0 and 10.0.5 output. It matches drilled IPC record `317` locations with a
`D...P` hole field to Excellon files declaring `Plated,...,PTH`. It also matches drilled mechanical
record `367` locations with a `D...U` hole field to files declaring `NonPlated,...,NPTH`. KiCad's
[10.0.5 IPC-D-356 exporter](https://gitlab.com/kicad/code/kicad/-/blob/10.0.5/pcbnew/exporters/export_d356.cpp)
emits these record kinds and distinguishes the P/U hole field. Coordinate matching uses a 5,000 nm
tolerance to account for IPC-D-356's 0.0001 inch coordinate rounding. A mechanical record without a
drill field is not treated as a hole. Unrecognized file-function records, inconsistent plating
fields, and drilled surface records remain `REVIEW` evidence gaps.

For location matches, the check also compares the IPC-D-356 hole diameter with the selected
Excellon tool diameter. KiCad writes the D356 drill size in 0.0001-inch increments (2,540 nm), so
the comparison allows half of that increment (1,270 nm) plus half of the last printed Excellon
metric decimal place. KiCad's metric Excellon output uses three decimal places, giving a 1,770 nm
tolerance for the validated images. Findings retain both diameters and the applied tolerance in
nanometers. The [KiCad D356 exporter source][kicad-d356-export] and
[Excellon writer source][kicad-excellon-writer] show those size encodings and output precision.

`MATCHED` means all supported plated and unplated drill locations and diameters
correspond within their respective quantization tolerances. `REVIEW` identifies a missing or
unexpected location, a drill-size mismatch, unsupported coordinates, or missing evidence. The
result stays review-only and does not change the export status. KiCad artifact hashes and source
identity are retained with the report, and later release verification reruns the same
comparison from those hashed outputs. Release readiness carries `REVIEW`
results as non-blocking `review_candidates`, so a clean export does not hide
them from the release summary. The report's `matched_location_count` totals
matched locations across both drill types; the separate netlist and hit counts
show the plated and unplated breakdown.

Projects selecting an assembly variant remain `REVIEW`: KiCad 10's IPC-D-356
export command does not accept the assembly-variant option used by the Gerber
exporter, so the checker does not compare those potentially different
populations.

This check does not rebuild copper geometry. It cannot identify copper opens,
shorts, missing pad copper, plane-fill problems, mirrors/origin errors shared by
both outputs, or incorrect schematic intent. It does not compare blind/buried
drills, routed slots, or drilled surface records. Plot-origin exports,
unrecognized output records, unsupported KiCad versions, and empty comparisons
remain `REVIEW`. A `MATCHED` result is not electrical approval or a fabrication
quality certificate.

The regression suite uses only small tooling-owned synthetic text fixtures (see
the [fixture notes](../tests/fixtures/fabrication-drill-review/README.md)). The
native lane regenerates the IPC-D-356, plated drill, and non-plated drill outputs
from a tooling-owned synthetic board in the exact pinned KiCad 10.0.0 and 10.0.5
images, then checks repeatability, an intact control, omitted and unexpected hits, and plated and
non-plated tool-size mismatch faults, plus mirrored PTH/NPTH drill outputs. Faults change only
copied Excellon outputs; the source board and IPC-D-356 reference remain unchanged.
A mirrored drill pair must produce both missing and unexpected findings against the unchanged
reference. Mirroring the D356 and drill outputs together is outside this check's detection boundary.

See the [fabrication copper connectivity review](FABRICATION_COPPER_REVIEW.md)
for the separate, bounded Gerber geometry comparison.

[kicad-d356-export]: https://gitlab.com/kicad/code/kicad/-/blob/10.0.5/pcbnew/exporters/export_d356.cpp
[kicad-excellon-writer]: https://gitlab.com/kicad/code/kicad/-/blob/c90d9b7ebe889a18b8142d89fb4a0b2ea3da6973/pcbnew/exporters/gendrill_Excellon_writer.cpp
