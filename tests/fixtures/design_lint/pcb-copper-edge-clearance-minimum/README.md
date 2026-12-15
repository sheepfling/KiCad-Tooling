# Board-wide copper-to-edge clearance minimum fixtures

These tooling-owned synthetic inputs place a 1 mm SMD pad 0.3 mm from a
rectangular board edge. The settings set the native `min_copper_edge_clearance`
to 0.4 mm (`enforced`), the exact 0.3 mm boundary (`boundary`), 0.2 mm
(`underconfigured`), or omit the explicit floor (`default`). On both supported
versions, the absent setting has an effective 0.5 mm board-level default, so
exact-version KiCad DRC should report `copper_edge_clearance` for the 0.4 mm
and absent-setting cases. The exact 0.3 mm boundary and 0.2 mm floor should be
quiet. Other diagnostics on the deliberately minimal board are ignored by the
regression.

The project-authored map and native settings are independent inputs. A matching
board-wide floor does not prove that every edge rule, exception, or routed hole
is appropriate, and this comparison does not inspect every copper object or
actual fabricated clearance. KiCad's [DRC reference][kicad-drc] describes the
native board-edge check and its configured minimum.

[kicad-drc]: https://docs.kicad.org/10.0/en/pcbnew/pcbnew.html#board-edge-clearance-violation

SHA-256:

- `board.kicad_pcb`: `d53f9258980cd8031cc9fa3c4a84e5a565bcbc30822e8c7eba8971cf09f5f5d2`
- `boundary.kicad_pro`: `b3f1d9b8997c60c19bc59cf0fd129a45cd8e7379e0b63e94142f94dd521a6183`
- `default.kicad_pro`: `289c5d03b70dd3fec39369a06583ed9c43c822b7e6ecacf86704b9ff746707f0`
- `enforced.kicad_pro`: `048bd8b04909e7885c8cbf7680daa849e644064710090ab9a52616291a2d9e7a`
- `underconfigured.kicad_pro`: `36e6341d06b033297886e4a4bc171b65ae163757ed2453f541d260ff5cd38f28`
