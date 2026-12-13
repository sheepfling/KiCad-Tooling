# Rounded-rectangle pad flash fixture

This retained Gerber and IPC-D-356 set was regenerated from the synthetic
tooling board `pcb-fabrication-gerber-roundrect-pad.kicad_pcb` with the pinned
KiCad 10.0.5 container. J1 pad 1 is rotated 45 degrees to verify that Gerber
macro corner coordinates preserve the pad orientation. The source board
SHA-256 is
`ee6cbcc2f4859784eabe6f9fad751c0192bbd22558d00e326069c70f4791de34`.

| Output           | SHA-256                                                            |
| ---------------- | ------------------------------------------------------------------ |
| `board-F_Cu.gbr` | `753c5b166a07422a995f020bca5f221ba8cadce049eb9f58950ffbd8886e3878` |
| `board-B_Cu.gbr` | `3b3efab5bd07bfba378e953fa183cbfa821626451487ce536f3821221c72c279` |
| `board.d356`     | `d8a8ccc45d0a7c7bbca6208c7841e94a7bbcd0ba12f38c0141afedfa5bae1f00` |

The fixture has six rounded-rectangle pads and simple synthetic return routes.
It tests the exact KiCad `RoundRect` macro definition for both unrotated and
45-degree pad geometry, positive X2 copper, and D356 terminal matching.
Exact-version native tests regenerate the output with both supported KiCad 10
images, compare repeat exports, and remove one copied pad flash while
preserving the board and D356 reference.

The geometry approximation bounds quarter-circle chords to 250 nm (252 nm
including integer-coordinate rounding) and stays below the shared 512-vertex
limit. Nonrectangular corner sets, nonzero macro rotation, different macro
recipes, unsupported aperture functions, and other Gerber profiles remain
outside the supported scope.
These files are synthetic tooling fixtures; they do not reproduce a product
board or establish fabrication approval.
