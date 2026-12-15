# Microvia drill minimum DRC fixtures

These synthetic four-layer boards contain one microvia between adjacent
`F.Cu` and `In1.Cu` layers. The fault uses a 0.1 mm laser-drilled hole and the
control uses the exact 0.2 mm project minimum. The paired project files set
`rules.min_microvia_drill` to 0.2 mm (`enforced`) or 0.1 mm
(`underconfigured`), and keep `microvia_drill_out_of_range` at Error.

Digest-pinned KiCad 10.0.0 and 10.0.5 DRC runs report the fault with the 0.2 mm
setting, accept the boundary control, and miss the fault with the 0.1 mm
setting. Other diagnostics in the board report are deliberately ignored by the
test; only `microvia_drill_out_of_range` is evidence for this fixture. The
numbers are synthetic and do not describe a universal fabricator limit. These
original test inputs are dedicated to this repository under 0BSD.

| Fixture                       | SHA-256                                                            |
| ----------------------------- | ------------------------------------------------------------------ |
| `fault.kicad_pcb`             | `8b600e7b8ecf8c639184518418a615fb6e5b6ed37d0ec5b32733cc134de85b2b` |
| `control.kicad_pcb`           | `baecda06ef00f9da3f8ab53bc07d64e5e83ac9d75b2188bf1341533c028eb143` |
| `underconfigured.kicad_pro`   | `633143d427464e9be51c5a3024e7f107f04cc43ddfd7e5d28961a3aa4fcb175a` |
| `enforced.kicad_pro`          | `af8453f0dc64e8f5810b4b833c795a6764eeff9a3c67315b1088a99c8abdae71` |
