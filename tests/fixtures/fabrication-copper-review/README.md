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

The native lane also exports the tooling-owned
`pcb-return-zone-connected.kicad_pcb` thermal-relief control. Its region stays
outside the simple-contour profile and must return `UNSUPPORTED_EVIDENCE` on
both supported KiCad versions.

The `zone-hole/` outputs come from the synthetic `zone-hole.kicad_pcb` board.
It places a SIGNAL terminal within a RETURN zone's clearance, so KiCad emits a
single linear cut-in hole in the copper region. The valid control must match
all three D356 terminals while keeping the foreign-net pad out of RETURN
copper. The native lane replaces only the F.Cu Gerber region with a filled
rectangle; the unchanged D356 then provides the fault control for detected
cross-net copper contact.

The fixtures exercise the first-party parser only. The opt-in Docker lane
regenerates the exports from the source board on the exact KiCad 10.0.0 and
10.0.5 images before applying output-only faults. No customer or private board
source is included.
