# Exact VREF power-input native fixtures

These tooling-owned synthetic schematics check a narrow source-path review cue.
`fault.kicad_sch` assigns native `power_in` pin U1.2 to the exact net label
`VREF`, with no represented source. `control.kicad_sch` adds a separate
synthetic source component with native `power_out` pin P1.1 on the same net.
Both files are synthetic regression inputs
derived from this repository's generic component fixture; they contain no
project or product source.

The source component is only test metadata. It is not a physical supply or an
assertion that the pin should be powered. The heuristic
must remain a REVIEW cue: a `power_in` pin on `VREF` could represent a reference,
an externally powered domain, or misleading symbol metadata. Signal-only
`VREF`, `VREF_OUT`, DNP pins, connector pins, and authored path coverage are
separate quiet controls in synthetic netlist tests.

| Fixture             | SHA-256                                                            |
| ------------------- | ------------------------------------------------------------------ |
| `fault.kicad_sch`   | `20a04fc6c541ed1ffdb91ae2521734adc1bc6a11d7525070506fdef2277d470b` |
| `control.kicad_sch` | `77796fc1b67d85c9a301b3cb06cc659f8e69bd5e4ca737340b054efa8adef594` |

The exact native lane exports both inputs twice with digest-pinned KiCad 10.0.0
and 10.0.5 images, checks exported pin types and assignments, compares the
normalized typed netlists between runs, and runs the shared design-lint
candidate service. It does not run ERC or establish board copper, external
wiring, physical power, or electrical approval.
