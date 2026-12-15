# Fabrication copper review fixtures

These small ASCII outputs come from the tooling-owned
`pcb-return-isolation-bridged.kicad_pcb` synthetic board, exported by KiCad
10.0.5. They contain two copper layers, X2 net and aperture-function
attributes, circular SMD pads, straight circular conductor strokes, and an
IPC-D-356 terminal list. The B.Cu file is intentionally empty.

The `via/` subdirectory contains KiCad 10.0.5 outputs from the
tooling-owned `pcb-return-alternate-layer-via.kicad_pcb` fixture. Its plated
through-via has supported pad flashes on both selected layers and connects two
surface pads through the same D356 net.

The `zone/` subdirectory contains KiCad 10.0.5 outputs from the
tooling-owned `pcb-return-copper-zone-solid.kicad_pcb` fixture. Its two surface
pads use solid zone connections, producing one closed linear region that
connects both D356 terminals. The native lane removes that region and changes
its net attribution in output-only mutations.

The `multiple-contours/` subdirectory retains the same tooling-owned synthetic
board's KiCad 10.0.5 outputs, with only the copied F.Cu zone replaced by two
overlapping, explicitly closed contours inside one `G36/G37` statement. The
two filled shapes form a matching control for both D356 terminals. Removing the
second output contour leaves J2's pad disconnected and reports
`OPEN_NET_COMPONENTS`; the board and D356 remain unchanged. The exact native
lane repeats this output-only fault/control on KiCad 10.0.0 and 10.0.5.

Fixture SHA-256 values:

| File                               | SHA-256                                                            |
| ---------------------------------- | ------------------------------------------------------------------ |
| `multiple-contours/board-F_Cu.gbr` | `d4a058136fd6f8faa04d347eff9e35f678131b7df60ce67658fb065b8535b1ea` |
| `multiple-contours/board-B_Cu.gbr` | `36bf060b8a0fe55373241f5da1d32b7913fda0cb08dd35ec9e2e93d4530af8db` |
| `multiple-contours/board.d356`     | `5087af7e12e88456e5155195cccf0737947df39caefa4bd65f474ae07dd41d61` |

The native lane also exports the tooling-owned
`pcb-return-zone-connected.kicad_pcb` thermal-relief control. Its exported
polygon must match two D356 terminals on both supported KiCad versions. An
output-only removal of its F.Cu region must expose the open same-net path; this
checks copper connectivity, not thermal performance or spoke adequacy.

The `zone-hole/` outputs come from the synthetic `zone-hole.kicad_pcb` board.
It places a SIGNAL terminal within a RETURN zone's clearance, so KiCad emits a
single linear cut-in hole in the copper region. The valid control must match
all three D356 terminals while keeping the foreign-net pad out of RETURN
copper. The native lane replaces only the F.Cu Gerber region with a filled
rectangle; the unchanged D356 then provides the fault control for detected
cross-net copper contact.

The `zone-multiple-holes/` outputs come from the separate synthetic
`zone-multiple-holes.kicad_pcb` source. Its RETURN zone contains two clearances
for distinct foreign-net terminals in one Gerber region. The valid control
matches all four terminals; replacing that output region with a filled
rectangle must localize cross-net contact to both signal nets while retaining
the source board and D356. Exact native exports run for both pinned KiCad 10
versions. Two further output-only faults retain just one of the two holes;
each must report contact to the signal pad whose clearance was removed while
the remaining hole stays clear.

The `rectangular-pad/` outputs come from the synthetic
`pcb-fabrication-gerber-rect-pad.kicad_pcb` board. KiCad 10.0.5 exports its
axis-aligned rectangular SMD flashes as X2 `R` apertures with `SMDPad`
attributes. These minimal Gerber and D356 snapshots exercise the supported
shape parser; exact native lanes regenerate the board on both pinned versions
and remove one copied Gerber flash while retaining the source and D356.

The `rotated-rect-pad/` outputs come from the tooling-owned
`pcb-fabrication-gerber-rotated-rect-pad.kicad_pcb` board. KiCad 10.0.5
encodes its 45-degree rectangular SMD pad with the `RotRect` aperture macro:
one centered rectangle primitive with the angle in the aperture parameters.
The parser accepts this exact macro recipe for pad X2 functions, bounds the
four rotated corners, and carries a one-doubled-nanometer rounding margin.
Exact native lanes regenerate the output on both pinned versions, repeat the
export, and remove one copied flash while retaining the source and D356.

The `obround-pad/` outputs come from the synthetic
`pcb-fabrication-gerber-obround-pad.kicad_pcb` board. KiCad 10.0.5 exports its
unrotated oval SMD flashes as X2 `O` apertures with `SMDPad` attributes. The
parser bounds each rounded cap with deterministic chords under a 250 nm maximum
error and a 512-vertex limit. Exact native lanes regenerate the source on both
pinned versions, repeat the export, and remove one copied Gerber flash while
retaining the unchanged source board and D356 reference.

The `rotated-obround-pad/` outputs come from the tooling-owned
`pcb-fabrication-gerber-rotated-obround-pad.kicad_pcb` board. KiCad 10.0.5
exports its 45-degree SMD pad through the exact `HorizOval` aperture macro: a
connecting vector primitive, two cap circles, symmetric distinct cap centers,
and a zero macro angle. The parser bounds the oriented capsule with deterministic
chords and a bounded rounding margin. Exact native lanes repeat the export on
both pinned versions and remove one copied flash while preserving the source
and D356.

The `roundrect-pad/` outputs come from the synthetic
`pcb-fabrication-gerber-roundrect-pad.kicad_pcb` board. KiCad 10.0.5 exports
its unrotated rounded-rectangle SMD flashes through the exact X2 `RoundRect`
macro recipe. The parser bounds each rounded corner with deterministic chords
under a 250 nm maximum error and a 512-vertex limit. Exact native lanes
regenerate and repeat the output on both pinned versions, then remove one
copied Gerber flash while retaining the source and D356.

The fixtures exercise the first-party parser only. The opt-in Docker lane
regenerates the exports from the source boards on the exact KiCad 10.0.0 and
10.0.5 images before applying output-only faults. No customer or private board
source is included.

## Blind and buried via spans

`blind-buried-vias.kicad_pcb` is a four-layer board with a connected path from
front to back through one front blind via, one buried via, and one back blind
via. `blind-buried-vias.d356` is the IPC-D-356A export from that board using
the exact KiCad `10.0.9` Docker image pinned in
`kicad_tooling/ci_hosted_kicad10_images.py`.

The export declares spans `L01L02`, `L02L03`, and `L03L04`. The two blind vias
have immediately attached `027` continuation records. The buried via has no
`027` record. The native acceptance test regenerates the export twice, checks
it against the retained D356A fixture, then removes via flashes from copied
Gerbers to exercise the blind- and buried-span missing-copper findings.

Fixture hashes:

- `blind-buried-vias.kicad_pcb`:
  `9dd211a6ff3c4e99007100eaa0c2fd21d098295307180c283803b0bfa89709a8`
- `blind-buried-vias.d356`:
  `3d6c664ba34c032d26ade883cef8d803807a71c72f4d663874d1b047fb57f1d5`
