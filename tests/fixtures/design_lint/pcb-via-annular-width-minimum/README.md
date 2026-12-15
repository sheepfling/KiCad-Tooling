# Via annular-width minimum DRC fixtures

These tooling-owned synthetic four-layer boards contain one blind via whose
radial copper annulus is 0.05 mm in the fault and exactly 0.2 mm in the
control. Both `.kicad_pro` files set `annular_width` to Error. The enforced
case sets `min_via_annular_width` to 0.2 mm; the underconfigured case sets it
to 0.05 mm.

Read-only DRC runs with digest-pinned KiCad 10.0.0 and 10.0.5 report
`annular_width` for the fault with the 0.2 mm setting, accept the exact
boundary control, and miss the fault with the 0.05 mm setting. Other DRC
diagnostics from the minimal source are ignored by the regression; only
`annular_width` is evidence for this setting check. The values are synthetic
and do not set a universal fabricator limit. These original test inputs are
dedicated to this repository under 0BSD.

| Fixture                     | SHA-256                                                            |
| --------------------------- | ------------------------------------------------------------------ |
| `fault.kicad_pcb`           | `33b4a81dc913665c68e24329bd51c19f4fe06594e3b7b9adcc3325c8557d4a64` |
| `control.kicad_pcb`         | `97a6305f55413caa7d56771c7082d68298f238e992f27eb3b27bfedf685305bf` |
| `enforced.kicad_pro`        | `ef5096508800deeaa5182a57edd3aa23cb7f020c3766cc29b0b3a18c995706e7` |
| `underconfigured.kicad_pro` | `ac07841865cc0e57425752fd55fd9765fea921d2a91b50d6fdbed8a3a1a19d14` |
