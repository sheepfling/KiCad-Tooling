# Compound connector power qualifiers

These tooling-owned schematics are synthetic regression fixtures. They are not
based on a product board.

The fault case keeps the `USB_VCC` and `SERIAL_VCC_EN` pins on separate nets,
and keeps `USB_3V3` separate from `SERIAL_3V3_PG`. Those names include the
enable (`EN`) and power-good (`PG`) qualifiers, so the compound supply heuristic
must not group them as repeated supply contacts. A common return and separate
chassis shield exercise the neighboring role boundaries. The control connects
the same pin pairs to common supply nets and keeps return and chassis separate.

The focused native regression exports both cases twice with the digest-pinned
KiCad 10.0.0 and 10.0.5 images. It checks retained native pin functions,
net membership, clean lint results, and repeatable normalized netlists.

Fixture SHA-256 values:

- `fault.kicad_sch`: `04588997fb19c40bc1d7f35b1e2f1c4d4cdf29e1abbb701025ebb1cf373e6875`
- `control.kicad_sch`: `e49a2c92c6b7e5e2203f3c486f505298948da48f30eedc95a0f4008257956fff`
