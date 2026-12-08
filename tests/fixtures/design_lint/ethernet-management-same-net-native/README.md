# Ethernet management same-net fixtures

These source-hashed schematics are synthetic tooling fixtures derived from the
repository's synthetic Ethernet management-label control. They contain no
product or customer design source. The fixture uses the public MDC/MDIO role
names described in the [TI DP83826E/DP83826I datasheet](https://www.ti.com/lit/gpn/DP83826I).

- `control.kicad_sch` assigns U1.5/MDC to `ETH_MDC` and U1.6/MDIO to
  `ETH_MDIO`; this is the valid control.
- `fault.kicad_sch` assigns both native functions to `ETH_MGMT`; this is
  the synthetic fault. KiCad's native XML export must retain both exact pin
  functions and the shared net assignment.
- The synthetic symbol models MDC as bidirectional so the fixture stays free
  of an unrelated undriven-input ERC error. Its electrical type is not a
  claim about a particular PHY; the lint uses the native function names and
  net assignments only.

SHA-256:

- `control.kicad_sch`: `bff20907078332ff4462fc66f2e260546ce607dca073805b9126a478fcb07235`
- `fault.kicad_sch`: `3bec3638dd67da89494d189273f4ecc33e6de875a1f21192b23184275bab73a9`

The native gate exports each source twice using digest-pinned KiCad 10.0.0 and
10.0.5 images, verifies normalized netlist repeatability, and checks that the
same-net fault is localized while the separate-net control stays quiet. It
runs offline with the two synthetic schematics mounted read-only.
