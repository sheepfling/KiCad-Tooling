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

The fixtures exercise the first-party parser only. The opt-in Docker lane
regenerates the exports from the source board on the exact KiCad 10.0.0 and
10.0.5 images before applying output-only faults. No customer or private board
source is included.
