# Copper-to-hole minimum fixture

This tooling-owned synthetic PCB places an unplated 1 mm mounting hole 0.2 mm
from a separate-net 0.6 mm copper pad. The board is used only to confirm how
the exact KiCad DRC `hole_clearance` check responds to board-level
`min_hole_clearance`; unrelated library and silkscreen diagnostics are ignored.

KiCad 10.0.5 reports the 0.2 mm gap with an enforced 0.4 mm minimum, accepts
the exact 0.2 mm boundary, and accepts the gap with a 0.1 mm minimum. When the
setting is absent, it reports an effective 0.25 mm minimum. KiCad 10.0.0 did
not report this synthetic `hole_clearance` case and remains outside the rule's
support boundary. These observations validate the settings adapter and exact
native boundary; they do not select a project requirement.

The project-authored contract fixture uses a separate 0.3 mm minimum. It
surfaces `REVIEW` when the native setting is 0.1 mm or the audited absent-key
default of 0.25 mm. The rule does not infer a universal copper-to-hole
clearance, inspect custom-rule exceptions, run DRC, or establish a board's
fabricated clearance. Native DRC severity review remains separate.

| File                        | SHA-256                                                            |
| --------------------------- | ------------------------------------------------------------------ |
| `board.kicad_pcb`           | `da5b61b68d4d35094c726adb7f79feeff2853e26b03169500ea084e11aa547dc` |
| `boundary.kicad_pro`        | `c83accb6ac89a8058559a389882d5aae013878b3a201f285eed8c2238ce88e4b` |
| `default.kicad_pro`         | `c512b13f603c8739364b93f9c2141ba59fbfb80e9cb793ff3da43a346c9a0ae3` |
| `enforced.kicad_pro`        | `88d58e0796564acc5a8f356805dbd9859c086099b9b82522624fc66bd0372b52` |
| `underconfigured.kicad_pro` | `b6c03acbd17e7d5df8aea00776008061d83290bcad8bfacf4afec5a7d9353f1b` |

No product board, project expectation, or proprietary source is used.
