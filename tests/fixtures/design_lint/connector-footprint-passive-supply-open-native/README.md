# Passive supply contact open on one connector peer

This tooling-owned KiCad 10 fixture pair tests
`connector.footprint_passive_supply_open_outlier`. Both schematics contain
matching fitted two-pin connector peers with complete passive pin metadata. In
the fault, J1.1 is assigned to `VCC` while J2.1 is open; pin 2 supplies a shared
anchor. The control assigns pin 1 on both peers to `VCC`.

The finding is review context only. A passive pin named `VCC` and similar
connector metadata do not establish that an open contact must connect. No
project or customer source is represented here.

SHA-256:

- `fault.kicad_sch`: `7bc739f0570fb08f62bea9ccf351152cec70b230e9e385b2c9233e64c532c064`
- `control.kicad_sch`: `15b76be649bde94554f9bce85fadb790b10323b7a6d49c8f017e2c4ef915d3b4`
