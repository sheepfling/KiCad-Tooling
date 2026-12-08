# Synthetic board-only NPTH edge-clearance fixtures

These tooling-owned KiCad boards contain an unconnected synthetic U1 and one
board-only H1 mounting hole. Both boards use a rectangular `Edge.Cuts` outline
from 0 mm to 50 mm and the same 3.2 mm circular NPTH. The fault places H1 so
its measured hole-to-outline gap is about 0.475 mm; the DRC requirement is
1 mm. The control moves the hole inward so the gap exceeds the requirement.

`board.kicad_dru` uses one exact conditional `physical_hole_clearance` rule:
`A.Reference == 'H1' && B.Layer == 'Edge.Cuts'`. The native regression records
that the pinned KiCad 10.0.5 image detects the fault and accepts the control.
The pinned 10.0.0 image does not apply this conditional rule to the NPTH; the
tool therefore treats 10.0.0 as unsupported for this scoped gate.

All coordinates, names, footprints, and rules in these files are synthetic.
No external project or board source was used.
