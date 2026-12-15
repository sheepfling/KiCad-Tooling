# Board-wide copper-clearance minimum fixtures

These are tooling-owned synthetic inputs. Two 1 mm SMD pads on separate nets
have a measured 0.3 mm gap. The settings set `min_clearance` to 0.4 mm
(`enforced`), the exact 0.3 mm boundary (`boundary`), 0.2 mm
(`underconfigured`), or omit the explicit floor (`default`). Exact-version
KiCad DRC should report `clearance` only for the 0.4 mm case. Other diagnostics
on the deliberately minimal board are ignored by the regression.

The project-authored map and native settings are independent inputs. A matching
board-wide floor does not establish that every design rule or exception is
appropriate, and this comparison does not inspect every pair of copper items,
manufacturing capability, or actual fabricated clearance.

SHA-256:

- `board.kicad_pcb`: `8ba5afc40c761f012088fa32183c27193bacf89227fc43586d95e5ab6c3c407b`
- `boundary.kicad_pro`: `73b8130b5814ae6340aa75f7fea8f84dec91efe11e4a9881e7f4e02ccda68776`
- `default.kicad_pro`: `289c5d03b70dd3fec39369a06583ed9c43c822b7e6ecacf86704b9ff746707f0`
- `enforced.kicad_pro`: `5aab09e16503d21d31a8c3e78ecaedfc13cc053831549cd9304a398d7bd8fae1`
- `underconfigured.kicad_pro`: `370b099723780a86eaf7046902e1829feb1748b754051c38c77ff180ebd7966b`
