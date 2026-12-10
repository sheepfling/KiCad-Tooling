# Fabrication copper connectivity review

Native release exports can opt in to a deterministic comparison between KiCad's
IPC-D-356 terminal list and the exported copper Gerbers. The check returns a
typed `MATCHED` or `REVIEW` result in the same CLI and MCP release report.
Findings are review candidates and do not fail release export or authorize
manufacturing.

Enable the check in a project's `project.json`:

```json
{
  "release_exports": {
    "gerber_layers": ["F.Cu", "B.Cu"],
    "fabrication_copper_review": true
  }
}
```

The export retains `fabrication/board.d356` when it is not already selected as a
supplier format. The generated report binds the review to the same source state
and hashes the retained Gerber and IPC-D-356 outputs. Source verification
recomputes the review from those files. An unsupported or changed input cannot
be reported as `MATCHED`.

## Supported geometry

The parser profile is deliberately small. It accepts KiCad 10.0.0 and 10.0.5,
absolute coordinates, a contiguous selected copper stack from F.Cu through
B.Cu, positive-polarity X2 Gerbers in metric 4.6 format, circular pad flashes
with `SMDPad`, `ComponentPad`, or `ViaPad` attributes, straight conductor
strokes with circular apertures, and bounded linear copper regions. A region
may be one explicitly closed, simple contour with at most 512 vertices, or one
simple contour containing a single horizontal or vertical cut-in hole. The
hole must be strictly inside the outer contour and the duplicated cut edge
must touch each contour only at its endpoint. The review compares these shapes
with IPC-D-356 `317` and `327` conductive terminal records.

Within this profile, it reports a terminal without its X2 pad flash, disconnected
same-net copper components, copper assigned to a net absent from the D356 list,
and geometry where different net attributes physically touch. Distance checks
use integer doubled-nanometer coordinates; D356's 0.0001-inch coordinate
rounding receives a fixed 1,270 nm terminal-location tolerance.

Regions with arcs, multiple contours, multiple or ambiguous holes, open
contours, self-intersection, clear polarity, non-circular apertures, missing
X2 attributes, assembly variants, non-absolute origins, incomplete layer
stacks, and uncertain blind or buried via spans return `REVIEW`. A plated
terminal is bridged across layers only when a supported pad flash is present
on every selected copper layer. Thermal and otherwise self-touching contours
remain unsupported.

The exporter captures each selected Gerber, Excellon, and IPC-D-356 input once.
Review parses those captured bytes, records their hashes in the release
receipt, and checks that the files and selected input inventory remain
unchanged. Source verification repeats the comparison against the same
receipt-bound artifact hashes.

## What the result means

`MATCHED` means the supported exported copper shapes agree with the listed
IPC-D-356 terminals under this parser profile. It does not prove that the
schematic or D356 list expresses the intended design, validate unsupported
geometry, replace native ERC/DRC, or establish electrical approval. The result
remains non-blocking review evidence.

The exact-version native regression uses the tooling-owned
`pcb-return-isolation-bridged.kicad_pcb`,
`pcb-return-alternate-layer-via.kicad_pcb`, and
`pcb-return-copper-zone-solid.kicad_pcb` synthetic fixtures. It exports twice
on digest-pinned KiCad 10.0.0 and 10.0.5 images, then tests a missing pad flash,
a disconnected same-net route, an output-only bridge between separate nets,
a partial plated-via layer span, a removed solid zone, and a wrong-net zone.
The source boards and D356 references remain unchanged during those mutations.

The retained minimal Gerber and IPC-D-356 controls are described in the
[synthetic fixture README](../tests/fixtures/fabrication-copper-review/README.md).
