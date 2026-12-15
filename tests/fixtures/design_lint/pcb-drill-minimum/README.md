# Plated-hole minimum DRC fixtures

These two small synthetic KiCad boards check whether a source-authored
`rules.min_through_hole_diameter` is enforced by native DRC. The fault has a
0.2 mm plated-hole drill; the control uses the exact 0.3 mm requirement
boundary. The `underconfigured.kicad_pro` file sets the native minimum to
0.1 mm, while `enforced.kicad_pro` sets it to 0.3 mm. KiCad DRC reports the
fault only with the enforced setting; the lint compares that setting with a
separately project-authored fabrication minimum.

The fixture does not state a universal manufacturer limit. The numbers are
synthetic and are only used to prove source and DRC behavior. Supported native
exports are digest-pinned KiCad 10.0.0 and 10.0.5. The board and settings are
original synthetic test inputs, dedicated to this repository under 0BSD.

| Fixture                     | SHA-256                                                            |
| --------------------------- | ------------------------------------------------------------------ |
| `fault.kicad_pcb`           | `4f672a560a4bf68ea5f34eb6511e7b9079fe63e3cf3c7df44a6517bf8221d1cb` |
| `control.kicad_pcb`         | `12ec9b0e9498ebbf96a3d6dc72369081ebb1220cd9a4e2a1207fd0bb10228722` |
| `underconfigured.kicad_pro` | `c3d3dddb59bf27cd9abc72ab1c2cb397e57ef0541eca01d994ce4cc764f480f5` |
| `enforced.kicad_pro`        | `9b30c8d70dd6d486fe148aa2c970dd63d7bbb66dc8b58e7a3ba4adc37ef1ae3d` |
