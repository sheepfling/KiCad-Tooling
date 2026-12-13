# Rounded-rectangle pad flash fixture

This retained Gerber and IPC-D-356 set was regenerated from the synthetic
tooling board `pcb-fabrication-gerber-roundrect-pad.kicad_pcb` with the pinned
KiCad 10.0.5 container. The source board SHA-256 is
`2932021b6e955dd1143f1a30102048c921806ce3ca7e54c726ac9592ba1a21a8`.

| Output           | SHA-256                                                            |
| ---------------- | ------------------------------------------------------------------ |
| `board-F_Cu.gbr` | `9f7d37b3369c8edab877c97a5b9867e0239be60d40ed0299f3830d2085c388c4` |
| `board-B_Cu.gbr` | `8d7ee9a18d913eade35a455af73315f05e924860464627c8604bcf1f4e93bf24` |
| `board.d356`     | `645c1df1b7f1caced866c222d46fa1395fa94e70acbdd134df6e22552c8fdc9a` |

The fixture has six rounded-rectangle pads and simple synthetic return routes.
It tests only the exact unrotated KiCad `RoundRect` macro definition, positive
X2 copper, and D356 terminal matching. Exact-version native tests regenerate
the output with both supported KiCad 10 images, compare repeat exports, and
remove one copied pad flash while preserving the board and D356 reference.

The geometry approximation bounds quarter-circle chords to 250 nm (252 nm
including integer-coordinate rounding) and stays below the shared 512-vertex
limit. Rotated flashes, different macro recipes, unsupported aperture
functions, and other Gerber profiles remain outside the supported scope.
These files are synthetic tooling fixtures; they do not reproduce a product
board or establish fabrication approval.
