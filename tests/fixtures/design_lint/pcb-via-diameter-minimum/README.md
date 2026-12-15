# Via diameter minimum native DRC fixtures

These five files are tooling-owned synthetic inputs. The two four-layer test boards
contain a buried via changed from 0.4 mm (fault) to the exact 0.5 mm
configured boundary (control). The enforced and underconfigured project settings
explicitly enable `via_diameter`; the default settings omit severity overrides.
The annular-width floor is set to 0.05 mm to avoid an unrelated ring-width
violation. No customer or product project sources are present.

Digest-pinned KiCad 10.0.0 and 10.0.5 DRC should report `via_diameter` for the
fault with `enforced.kicad_pro`, accept the boundary control, and report no
`via_diameter` diagnostic for the fault with the 0.3 mm `underconfigured` floor.
With `default.kicad_pro`, the same fault should report `via_diameter` at Error
without a severity override. Other board-level diagnostics are ignored.

SHA-256:

- `control.kicad_pcb`: `224914545896d02f16726c790b8bc41d1595ffc49924bee527d0f3c61bbe67c3`
- `default.kicad_pro`: `0f3e40c300d18c6139ca427cd70cda8a9da565fb73b63dbc7c4e84247e75a57a`
- `enforced.kicad_pro`: `15b509812328ca0fcfd0cb3498d8b876b780defeac7f3010154422f30e23e738`
- `fault.kicad_pcb`: `33b4a81dc913665c68e24329bd51c19f4fe06594e3b7b9adcc3325c8557d4a64`
- `underconfigured.kicad_pro`: `5bf72ea9425d09f11a50fd3f88933cc9547363c3418d3249f7d7c0a608cc532f`
