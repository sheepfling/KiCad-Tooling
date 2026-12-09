# Ethernet management peer reference fixtures

These schematics are synthetic tooling inputs and are **not for manufacture**.
They contain two distinct synthetic IC symbols with native MDC and MDIO pins on
the exact same signal nets. The control assigns both explicit GND pins to
`GND`; the fault assigns them to `GND_A` and `GND_B`.

The native fixture lane checks these source hashes, repeats each KiCad netlist
export, verifies exact pin/net assignments, and runs the Ethernet management
peer-reference candidate function on KiCad 10.0.0 and 10.0.5:

- `control.kicad_sch`: `ebd9e50fb36a15b268dfdad773e66f23a81e022849f99f1a7e01ab5129516209`
- `fault.kicad_sch`: `851399cbadfb648b1598ded793fa8d4bfba6b664b72fd5609e90fda29e30079c`

The files are owned by this tooling repository. They do not reproduce any
private board or external project source.
