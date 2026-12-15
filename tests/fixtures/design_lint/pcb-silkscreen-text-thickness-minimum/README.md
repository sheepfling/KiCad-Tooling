# Silkscreen text-thickness minimum fixture

The shared tooling-owned board at
`../pcb-silkscreen-text-height-minimum/board.kicad_pcb` contains a 0.3 mm
front-silkscreen text object whose serialized line thickness is 0.1 mm. The
minimum text-thickness project settings below are source inputs for lint tests.
The board is shared with the adjacent text-height fixture to avoid duplicating
the same synthetic geometry.

The rule compares an independently authored integer-nanometer manufacturer or
application requirement with the exact source-hashed
`.kicad_pro` `board.design_settings.rules.min_text_thickness` value. Missing
settings produce a review without assuming a numeric KiCad default.

The exact-version Docker lane checks the native `text_thickness` diagnostic
against this board. KiCad 10.0.0 and 10.0.5 both report the diagnostic for a
0.1 mm minimum, accept the exact 0.075 mm effective text-stroke boundary, stay
quiet at a 0.05 mm floor, and report it when the project setting is absent.
These are native DRC observations for this fixture, not a universal
manufacturer requirement. The independent `text_height` warning is ignored by
the native assertion.

| File                        | SHA-256                                                            |
| --------------------------- | ------------------------------------------------------------------ |
| `fault.kicad_pro`           | `ed4f60009a4ef410a125b82c0d8adb71016c935fdd12d4367aec96b84afb5b39` |
| `boundary.kicad_pro`        | `ed4f60009a4ef410a125b82c0d8adb71016c935fdd12d4367aec96b84afb5b39` |
| `stricter.kicad_pro`        | `c29793a6e2f28b9972a405f469a423c990faf81a4f368365dc7e7162458ca013` |
| `underconfigured.kicad_pro` | `dd739aa233c1c5332a5091d2e52371b1d28d97d4f6c2fb1a3aa09f2853b47ac9` |
| `default.kicad_pro`         | `c512b13f603c8739364b93f9c2141ba59fbfb80e9cb793ff3da43a346c9a0ae3` |
| `native-boundary.kicad_pro` | `6a599e2590b1e97bb6b2a59c3abf7a28b222d66d8b4c964a84127d01655781ac` |
| shared `board.kicad_pcb`    | `3fc65c4c797671051ca318dfd7bcb766660141121b2c41708f0a19025a291e68` |
