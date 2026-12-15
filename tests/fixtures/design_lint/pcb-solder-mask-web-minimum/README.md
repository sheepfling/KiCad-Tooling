# Solder-mask web minimum fixture

These tooling-owned synthetic boards contain two 1 mm SMD pads on different
nets with a 0.3 mm solder-mask web between their openings. The board's
`setup/solder_mask_min_width` is 0.4 mm in the fault, 0.3 mm at the exact
boundary, and 0.2 mm in the underconfigured control. The default board omits
the field. KiCad 10.0.0 and 10.0.5 DRC report `solder_mask_bridge` only for the
0.4 mm case; the exact boundary, weaker explicit setting, and absent-setting
default are quiet.

The project-authored contract fixture uses a separate 0.4 mm minimum. It
surfaces `REVIEW` when KiCad is configured to 0.2 mm or the audited 0 mm
default. The rule compares the board source, where KiCad 10 stores this setting;
it does not select a project requirement, inspect per-pad mask overrides,
resolve custom DRC exceptions, run native DRC, or verify DRC severity. Native
DRC and the separate severity review remain necessary.

| File                        | SHA-256                                                            |
| --------------------------- | ------------------------------------------------------------------ |
| `board.kicad_pro`           | `fb2e7c4d3f563394a0bb588ff34e44f226de440922290ff0b919770b9381828d` |
| `boundary.kicad_pcb`        | `1c09d11d426f039cf509abff13bae71118ce28de17313d05ab29b5d282933866` |
| `default.kicad_pcb`         | `8ba5afc40c761f012088fa32183c27193bacf89227fc43586d95e5ab6c3c407b` |
| `fault.kicad_pcb`           | `a3534b1a15ee9be9feb86d78e0f28a0aa8321c766541e52bf906159f423ec90c` |
| `underconfigured.kicad_pcb` | `3cc16f00dc04d86a364d65f643b05ac5a6532f3b9eb51ff125214daa0d293393` |

No product board, project expectation, or proprietary source is used.
