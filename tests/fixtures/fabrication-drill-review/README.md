# Fabrication drill review fixtures

These small text fixtures model KiCad 10 IPC-D-356 and Excellon output. The
positive set includes one plated via (`317` with `D...P`) and one mechanical
non-plated hole (`367` with `D...U`); the matching drill files use KiCad's
`Plated,...,PTH` and `NonPlated,...,NPTH` file-function headers.

`board-with-npth.kicad_pcb` is a synthetic native-export source. It contains
two surface pads, one plated via, and one mechanical non-plated hole. It is
used only by the exact KiCad 10.0.0 and 10.0.5 fixture lane. No external board
source or project requirement is represented here.

The native fixture lane removes or adds one hit, changes one tool diameter, and
mirrors the X coordinates in copied Excellon outputs. This covers omitted and
unexpected plated via hits, non-plated mechanical-hole hits, plated/non-plated
size mismatches, and drill outputs mirrored relative to the unchanged IPC-D-356
reference. The synthetic board and reference are never changed by these faults.
