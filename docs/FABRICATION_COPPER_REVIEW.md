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
B.Cu, positive-polarity X2 Gerbers in metric 4.6 format, circular, rectangular
(including KiCad's exact rotated `RotRect` macro), unrotated obround pad
flashes, rotated obround pad flashes through KiCad's exact `HorizOval` macro,
and `RoundRect` macro pad flashes with `SMDPad`, `ComponentPad`, or `ViaPad`
attributes, straight and
circular conductor strokes with circular apertures, and bounded linear or
curved copper regions. The `RoundRect` macro must match the exact KiCad recipe
with a four-corner polygon, four circle primitives, and four connecting
rectangle primitives. Its corner centers must describe a bounded rectangle;
the macro parameter angle must be zero. Rotated rectangles are accepted only
when KiCad's `RotRect` macro exactly declares one centered rectangle primitive;
non-pad apertures and angles outside -360 to +360 degrees remain unsupported.
Rotated obrounds are accepted only through the exact KiCad `HorizOval` recipe:
one connecting vector, two cap circles, distinct symmetric cap centers, and a
zero final macro angle. Other macro recipes, nonsymmetric or coincident cap
centers, and non-pad aperture functions remain unsupported.
Obround caps and rounded-rectangle corners use deterministic chords bounded to
250 nm maximum error (252 nm including coordinate rounding) and the same
512-vertex region limit. This looser bound than the conductor-arc profile keeps
ordinary pad flashes compact while staying below the fixed 1,270 nm D356
terminal-location tolerance.
Circular strokes require explicit G75 multi-quadrant mode and G02/G03 direction;
their I/J center offsets must describe radii agreeing within 2 nm. The checker
uses deterministic chords with a 10 nm maximum chord error and a 12 nm contact
uncertainty margin. Arcs shorter than 2 µm or exceeding the geometry-operation
bounds return `REVIEW`. The review also returns `REVIEW` when an arc's chord-error
band may touch a region but the actual contact cannot be resolved within the
stated tolerance or operation budget. Full-circle bounds only select possible
geometry pairs; they do not by themselves produce `REVIEW`. A `G36/G37` region
may contain one or more explicitly closed, simple contours, each with at most
512 vertices. Each contour is validated independently and treated as filled;
the region is the union of those shapes, as defined by the
[Ucamco Gerber Layer Format Specification, revision 2026.05](https://www.ucamco.com/files/downloads/file_en/554/gerber-layer-format-specification-revision-2026-05_en.pdf).
Touching or overlapping contours connect through the existing deterministic
shape-contact checks; separated contours remain separate copper components. A
single contour may also contain multiple horizontal or vertical cut-in holes.
Hole contours must be strictly inside the outer contour and pairwise disjoint. Their
duplicated cut edges must touch each contour only at an endpoint and form a
tree connecting the outer and every hole contour. Curved contours use
deterministic chords. Each curved chord must remain more than 24 nm from every
nonadjacent contour edge and cut-in seam; arcs that touch a seam or approach an
unrelated boundary within that margin remain `REVIEW`. The review compares
these shapes with IPC-D-356 `317` and `327` conductive terminal records. A
curved region's 12 nm contour uncertainty is carried into contact checks;
contacts near that band remain `REVIEW`.

Within this profile, it reports a terminal without its X2 pad flash, disconnected
same-net copper components, copper assigned to a net absent from the D356 list,
and geometry where different net attributes physically touch. Distance checks
use integer doubled-nanometer coordinates; D356's 0.0001-inch coordinate
rounding receives a fixed 1,270 nm terminal-location tolerance.

Nonzero `RoundRect` macro parameter angles, nonrectangular corner sets,
non-pad rectangular, obround, or rounded-rectangle flashes, different
rounded-rectangle macro recipes, rectangular conductor strokes, and other
unsupported aperture shapes return `REVIEW`. Touching, nested or ambiguously
joined holes, curved edges within the topology
uncertainty margin, open contours, self-intersection, clear polarity, missing
X2 attributes, assembly variants, non-absolute origins, incomplete layer
stacks, and uncertain blind or buried via spans return `REVIEW`. A plated
terminal is bridged across layers only when a supported pad flash is present
on every selected copper layer. Polygonal thermal-relief copper is supported
when its exported region meets the same bounded contour and cut-in profile;
this establishes copper connectivity only, not thermal performance, spoke
width, or electrical adequacy. Thermal contours outside that profile and other
self-touching contours return `REVIEW`.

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

Run the focused multiple-contour regressions with:

```sh
python -I -m pytest tests/test_release_fabrication_copper_multiple_contours.py \
  -m 'release_lint and evidence_lint and pcb_lint'
KICAD_RUN_NATIVE_FABRICATION_COPPER_REVIEW=1 python -I -m pytest \
  tests/test_release_fabrication_copper_native_review.py \
  -m 'release_lint and native_kicad and slow' -k multiple_contours
```

The exact-version native regression uses the tooling-owned
`pcb-return-isolation-bridged.kicad_pcb`,
`pcb-return-alternate-layer-via.kicad_pcb`, and
`pcb-return-copper-zone-solid.kicad_pcb` synthetic fixtures. It exports twice
on digest-pinned KiCad 10.0.0 and 10.0.5 images, then tests a missing pad flash,
a disconnected same-net route, an output-only bridge between separate nets,
a partial plated-via layer span, a removed solid zone, a wrong-net zone, filled
one- and two-hole zones, a curved hole boundary, and an output-only removal of
the thermal-relief region. The solid-zone export also receives an output-only
mutation that replaces its single native contour with two overlapping closed
contours inside one region; the control must match and removing the second
contour must report `OPEN_NET_COMPONENTS` against the unchanged D356. The
tooling-owned
`pcb-fabrication-gerber-rect-pad.kicad_pcb` fixture exports rectangular SMD pad
flashes on both supported KiCad versions. Its intact control matches; removing
only its J1 flash from a copied Gerber reports a localized missing terminal.
The companion `pcb-fabrication-gerber-rotated-rect-pad.kicad_pcb` fixture
rotates J1 by 45 degrees and exercises the `RotRect` macro on both versions
with the same control, repeatability, and output-only fault requirements. A
separate `pcb-fabrication-gerber-arc.kicad_pcb` fixture exports a circular
copper stroke on both versions; removing only its native arc draw command from
a copied Gerber reports an open net. The tooling-owned
`pcb-fabrication-gerber-obround-pad.kicad_pcb` fixture exports unrotated oval
SMD flashes as X2 `O` apertures with `SMDPad` attributes. Both exact versions
must match six D356 terminals, repeat their native exports deterministically,
and report one output-only missing pad against the unchanged D356. Its rotated
companion `pcb-fabrication-gerber-rotated-obround-pad.kicad_pcb` turns J1 by 45
degrees and exercises the exact `HorizOval` macro under the same controls. The
source boards and D356 references remain unchanged during those mutations. The
tooling-owned `pcb-fabrication-gerber-roundrect-pad.kicad_pcb` fixture exports
rounded-rectangle SMD flashes through KiCad's `RoundRect` aperture macro,
including a 45-degree pad whose orientation is encoded by its four macro corner
centers. Both exact versions must match six D356 terminals, repeat their native
exports deterministically, and report one output-only missing pad while
preserving the source and D356. Altered macro recipes and non-pad aperture
functions remain unsupported.

The retained minimal Gerber and IPC-D-356 controls are described in the
[synthetic fixture README](../tests/fixtures/fabrication-copper-review/README.md).
The cross-process regression also replays the retained zone-hole controls and
output-only mutations in three isolated Python processes with distinct hash
secrets, then compares the complete typed reports and source-artifact hashes.
Those stored exports were generated with KiCad 10.0.5; the exact-version native
regression above separately regenerates and checks both supported KiCad 10
versions.
