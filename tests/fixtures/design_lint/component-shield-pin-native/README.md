# Component shield pin fixture

These tooling-owned schematics exercise review of one unassigned native shield
function on a fitted non-connector component. The pair uses an exact `SHIELD`
pin function and complete two-pin native inventory; the fault leaves the pin
open, and the control assigns it to a local `SHIELD` net.

The rule asks a reviewer to decide whether the open contact is intentional and
what connection, if any, is required. It does not infer that a shield must join
signal return, chassis, or protective earth. Both files are synthetic source
fixtures, not a manufacturing design.

| Fixture             | Expected result                           |
| ------------------- | ----------------------------------------- |
| `fault.kicad_sch`   | `component.unconnected_shield_pin` review |
| `control.kicad_sch` | No shield-pin finding                     |

Source SHA-256 values are pinned in the tooling fixture-source manifest:

- `fault.kicad_sch`: `b43d02e989d617c386f60f6209b0910d4497a1233a61a9422064d5df500e5ee5`
- `control.kicad_sch`: `7caf17a665a5fa0e8fb208516fcc14e2140404a3289b3f8bb9d930904343fc49`
Native exports are repeated with exact KiCad 10.0.0 and 10.0.5 containers.
