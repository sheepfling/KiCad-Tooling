# Synthetic series-storage balance fixtures

These tooling-owned schematics test an opt-in review heuristic for a simple
series chain of explicit 1 F capacitors. They contain no product design or
project-derived expectations.

| Case                | Topology                                                          | Expected result                     |
| ------------------- | ----------------------------------------------------------------- | ----------------------------------- |
| `fault.kicad_sch`   | Two 1 F capacitor cells in series with no visible resistor shunts | One REVIEW candidate for both cells |
| `control.kicad_sch` | Same stack with a direct resistor shunting each cell              | No candidate                        |

The native lane exports each source twice and runs the shared power-candidate
service against the normalized native netlist. Exact source hashes:

| File                | SHA-256                                                            |
| ------------------- | ------------------------------------------------------------------ |
| `fault.kicad_sch`   | `1bf729181f3b7129f53e5ff77bc7e06fb6e73e970c629cf997ce4f5876c852c3` |
| `control.kicad_sch` | `4b8ee45153ddf0b991ed65ba0617761e4fe5e39968a857d091cfad0596e1b376` |

The fixtures exercise schematic netlist evidence only. The screen does not
identify capacitor technology or prove that a balancing resistor is correctly
sized. It does not evaluate active or module-integrated balancing, PCB copper,
physical continuity, or manufacturing readiness.
