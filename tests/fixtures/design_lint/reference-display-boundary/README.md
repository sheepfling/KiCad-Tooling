# Reference display identity controls

These tooling-owned synthetic schematics check how native KiCad renders a
placed symbol when its stored `Reference` property differs from its sheet
instance reference. They are not copied from a user or cohort project.

| Fixture                            | Purpose                                                   | SHA-256                                                            |
| ---------------------------------- | --------------------------------------------------------- | ------------------------------------------------------------------ |
| `source-mismatch.kicad_sch`        | Stored property `U2`; instance and netlist reference `U1` | `65944d06ad516126cb9e23f182dcc687921bf2d8cdb0f9b2b40433d5a44789b3` |
| `matching-control.kicad_sch`       | Stored property and instance reference both `U1`          | `3b9b2e45ed147f07d5287b7a542888d10ef725047061c549b3434fcb014b9491` |
| `hidden-source-mismatch.kicad_sch` | Stored property `U2` is hidden; instance reference `U1`   | `9b6f67fbdd08b7be11db3ecd795e428e5d8dd48f0885905a43f3b96a16d01268` |

The native schematic geometry suite exports each source to both KiCad XML
netlist and SVG on digest-pinned KiCad 10.0.5 and 10.0.6 images. The mismatch
case renders `U1`, so the source-property discrepancy does not create a visible
label mismatch.
