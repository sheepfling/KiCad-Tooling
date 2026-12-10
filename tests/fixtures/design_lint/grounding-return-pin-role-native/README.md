# Synthetic return-bearing pin-role metadata

This fixture pair checks native KiCad export of one connected pin without
function metadata on a component that has a named `GND` return contact. Both
pins remain assigned to the same explicit synthetic nets in the fault and
control.

| Source              | Pin 1                     | Pin 2                    | Expected grounding role-evidence result             |
| ------------------- | ------------------------- | ------------------------ | --------------------------------------------------- |
| `fault.kicad_sch`   | `~`, assigned to `+3V3`   | `GND`, assigned to `GND` | `FAIL` until the exact unclassified pin is reviewed |
| `control.kicad_sch` | `VDD`, assigned to `+3V3` | `GND`, assigned to `GND` | `PASS`                                              |

The exact-version native test repeats exports with digest-pinned KiCad 10.0.0
and 10.0.5, checks the normalized netlists, and runs the same typed grounding
service on each observation. All values, symbols, and connections are
synthetic. This does not establish a production pinout or imply that the
separate nets should be joined.
